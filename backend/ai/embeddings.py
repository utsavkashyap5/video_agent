
import os
import hashlib
import re
from functools import lru_cache

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document


load_dotenv()

# Configuration
CHROMA_DIR = "vector_store"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 100


# Load embedding model only once
@lru_cache(maxsize=1)
def get_embeddings():

    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
    )


# Each user gets a separate ChromaDB collection
def get_user_collection_name(user_id):

    if user_id is None or not str(user_id).strip():
        raise ValueError("user_id cannot be empty")

    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", str(user_id))

    if len(safe_id) > 50:
        safe_id = hashlib.sha256(
            str(user_id).encode()
        ).hexdigest()[:16]

    return f"user_{safe_id}"


# Connect to a user's collection
def get_user_vector_store(user_id):

    os.makedirs(CHROMA_DIR, exist_ok=True)

    return Chroma(
        collection_name=get_user_collection_name(user_id),
        embedding_function=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )


# Split transcript into smaller chunks
def split_transcript(transcript):

    if not transcript or not transcript.strip():
        raise ValueError("Transcript cannot be empty")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )

    return splitter.split_text(transcript)


# Delete all chunks belonging to one meeting
def delete_meeting_chunks(user_id, video_id):

    if not video_id:
        raise ValueError("video_id cannot be empty")

    vector_store = get_user_vector_store(user_id)

    vector_store.delete(
        where={"video_id": str(video_id)}
    )


# Save transcript chunks into ChromaDB
def add_transcript_to_user_store(
    transcript,
    user_id,
    video_id,
):

    if not video_id:
        raise ValueError("video_id cannot be empty")

    video_id = str(video_id)

    print(f"Processing transcript: {video_id}")

    # 1. Split transcript
    chunks = split_transcript(transcript)

    if not chunks:
        raise ValueError("No chunks generated from transcript")

    # 2. Prepare documents
    documents = []

    for index, chunk in enumerate(chunks):

        documents.append(
            Document(
                page_content=chunk,
                metadata={
                    "user_id": str(user_id),
                    "video_id": video_id,
                    "chunk_index": index,
                },
            )
        )

    # 3. Generate unique IDs for chunks
    video_hash = hashlib.sha256(
        video_id.encode()
    ).hexdigest()[:16]

    document_ids = [
        f"{video_hash}_chunk_{index}"
        for index in range(len(documents))
    ]

    # 4. Connect to ChromaDB
    vector_store = get_user_vector_store(user_id)

    # 5. Remove previous chunks of this meeting
    vector_store.delete(
        where={"video_id": video_id}
    )

    # 6. Save updated chunks
    vector_store.add_documents(
        documents=documents,
        ids=document_ids,
    )

    print(
        f"Successfully saved {len(documents)} chunks "
        f"for meeting {video_id}"
    )

    return vector_store
