import os 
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

CHROMA_DIR = "vector_store"
DEFAULT_COLLECTION = "meeting_transcripts"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

def get_embeddings() -> HuggingFaceEmbeddings:

    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"}, 
    )

def build_vector_store(
        transcript:str,
        collection_name: str = DEFAULT_COLLECTION,
) -> Chroma:
    """
    Splits transcript into 500-char chunks, embeds them locally,
    and stores them in ChromaDB (replacing any old data in that collection).
    """
    print("Building vector store...")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
    )
    chunks = splitter.split_text(transcript)

    docs = [
        Document(page_content=chunk,metadata={"chunk_index":i})
        for i, chunk in enumerate(chunks)
    ]


    embeddings = get_embeddings()

    existing_store = Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR,
    )

    existing_store.delete_collection()

    vector_store = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        collection_name=collection_name,
        persist_directory=CHROMA_DIR,
    )
    print(f"Vector store ready with {len(docs)} chunks.")
    return vector_store

def load_vector_store(collection_name: str = DEFAULT_COLLECTION) -> Chroma:
    embeddings = get_embeddings()
    return Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR,
    )

def get_retriever(vector_store: Chroma, k: int = 4):
    return vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": k},
    )

def ask_question(question: str, collection_name: str = DEFAULT_COLLECTION) -> str:
    """Retrieves the top 4 relevant transcript chunks and answers the user's question via Groq."""
    vector_store = load_vector_store(collection_name)
    retriever = get_retriever(vector_store, k=4)

    relevant_docs = retriever.invoke(question)
    if not relevant_docs:
        return "No relevant context found in the transcript."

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
    transcript_file = "transcripts/transcript_en_20261129_012044.txt"

    with open(transcript_file, "r", encoding="utf-8") as f:
        sample_text = f.read()

    # 1. Build the vector DB from your saved transcript
    build_vector_store(sample_text)

    # 2. Ask a question about the video!
    answer = ask_question("How many hours does the speaker say it takes to learn a new skill?")
    print("\nANSWER:\n", answer)