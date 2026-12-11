import os
from typing import Optional
from dotenv import load_dotenv
from pydantic import SecretStr
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_groq import ChatGroq

load_dotenv(override=True)

# Single shared ChromaDB directory on disk for all users
CHROMA_DIR = "vector_store"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def get_embeddings() -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
    )


def get_user_collection_name(user_id: int | str) -> str:
    """Maps a PostgreSQL user ID to a dedicated Chroma collection name."""
    # Chroma collection names must be 3-63 chars and alphanumeric/underscores
    return f"user_{user_id}"


def add_transcript_to_user_store(
    transcript: str,
    user_id: int | str,
    video_id: str,
) -> Chroma:
    """
    Appends a new transcript into the user's dedicated collection
    without deleting their previously uploaded transcripts.
    """
    collection_name = get_user_collection_name(user_id)
    print(f"Adding transcript '{video_id}' to collection '{collection_name}'...")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100,
    )
    chunks = splitter.split_text(transcript)

    # Tag every chunk with video_id and create deterministic IDs to prevent duplicates
    docs = [
        Document(
            page_content=chunk,
            metadata={
                "user_id": str(user_id),
                "video_id": str(video_id),
                "chunk_index": i,
            },
        )
        for i, chunk in enumerate(chunks)
    ]
    doc_ids = [f"{video_id}_chunk_{i}" for i in range(len(chunks))]

    vector_store = Chroma(
        collection_name=collection_name,
        embedding_function=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )

    # Adds or updates chunks safely without wiping other videos in the collection
    vector_store.add_documents(documents=docs, ids=doc_ids)

    print(f"Stored {len(docs)} chunks for user '{user_id}' (video: '{video_id}').")
    return vector_store


def ask_user_question(
    question: str,
    user_id: int | str,
    video_id: Optional[str] = None,
) -> str:
    """
    Retrieves chunks strictly from the user's collection.
    If video_id is provided, filters to that specific video; otherwise searches all of the user's transcripts.
    """
    collection_name = get_user_collection_name(user_id)

    vector_store = Chroma(
        collection_name=collection_name,
        embedding_function=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )

    search_kwargs: dict = {"k": 4}
    if video_id:
        search_kwargs["filter"] = {"video_id": str(video_id)}

    retriever = vector_store.as_retriever(
        search_type="similarity",
        search_kwargs=search_kwargs,
    )

    relevant_docs = retriever.invoke(question)
    if not relevant_docs:
        return "No relevant context found in your transcripts."

    context = "\n\n".join([doc.page_content for doc in relevant_docs])

    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    llm = ChatGroq(
        model="openai/gpt-oss-20b",
        api_key=SecretStr(api_key),
        temperature=0.2,
    )

    qa_prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are a helpful assistant answering questions strictly based on the provided "
            "video/meeting transcript context. If the answer is not in the context, say "
            "'I cannot find that information in the transcript.'\n\nContext:\n{context}",
        ),
        ("human", "{question}"),
    ])

    qa_chain = qa_prompt | llm | StrOutputParser()
    return qa_chain.invoke({"context": context, "question": question}).strip()


if __name__ == "__main__":
    transcript_file = "transcripts/transcript_hi_20261207_152119.txt"
    with open(transcript_file, "r", encoding="utf-8") as f:
        sample_text = f.read()

    # User 1 uploads a video (stored in collection 'user_1')
    add_transcript_to_user_store(sample_text, user_id=1, video_id="vid_101")

    # Query only User 1's collection (optionally filtered to vid_101)
    answer = ask_user_question(
        question="How many hours does the speaker say it takes to learn a new skill?",
        user_id=1,
        video_id="vid_101",  # Omit video_id to search across ALL of User 1's videos
    )
    print("\nANSWER:\n", answer)
