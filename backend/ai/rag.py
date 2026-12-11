import os 
from dotenv import load_dotenv
from typing import Optional 
from pydantic import SecretStr
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from langchain_chroma import Chroma
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda 
from backend.ai.embeddings import (
    add_transcript_to_user_store,
    get_embeddings,
    get_user_collection_name,
    CHROMA_DIR,
)

load_dotenv(override=True)



RAG_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
           
        """You are an expert meeting and video assistant. Answer the user's question 
based ONLY on the transcript context provided below.

If the answer is not found in the context, say: 
"I could not find this information in the transcript."

Always be concise and precise. If quoting someone, mention it clearly.

Context from transcript:
{context}""",
    ),
    (
        "human",
        "{question}",
    )
])

def get_llm():
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    return ChatGroq(
        model="openai/gpt-oss-20b",
        api_key=SecretStr(api_key),
        temperature=0.3,
        max_retries=2,
    )

def format_docs(docs) ->str:
    if not docs:
        return "NO_CONTEXT_FOUND"
    return "\n\n".join([doc.page_content for doc in docs])

def _create_chain_from_store(vector_store:Chroma, video_id:Optional[str] =  None):
    search_kwargs:dict = {"k":4}
    if video_id:
        search_kwargs["filter"] = {"video" :str(video_id)}

    retriever = vector_store.as_retriever(
        search_type="similarity",
        search_kwargs = search_kwargs
    )
    llm = get_llm()
    return (
        {
            "context": retriever | RunnableLambda(format_docs),
            "question": RunnablePassthrough(),
        }
        | RAG_PROMPT
        | llm
        | StrOutputParser()
    )

def build_rag_chain(transcript:str,user_id:int | str, video_id : str ):
    vector_store = add_transcript_to_user_store(
        transcript=transcript,
        user_id=user_id,
        video_id=video_id
    )
    return _create_chain_from_store(vector_store , video_id=video_id)

def load_rag_chain(user_id:int | str, video_id:Optional[str] = None):
    vector_store = Chroma(
        collection_name=get_user_collection_name(user_id),
        embedding_function=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )
    return _create_chain_from_store(vector_store,video_id=video_id)

def ask_question(rag_chain, question:str) -> str:
    print(f"Question: {question}")
    answer = rag_chain.invoke(question)
    print(f"Answer:{answer}")
    return answer.strip()



if __name__ == "__main__":
    transcript_file = "transcripts/transcript_hi_20261207_152119.txt"
    with open(transcript_file, "r", encoding="utf-8") as f:
        sample_text = f.read()

    # 1. Build the RAG chain from your saved transcript
    chain = build_rag_chain(sample_text, user_id=1, video_id="vid_101")

    # 2. Test asking questions
    ask_question(chain, "How many hours does it take to learn a new skill?")
    ask_question(chain,"Who is the leader of this speech")