import os 
from dotenv import load_dotenv
from pydantic import SecretStr
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda 
from core.vector_store import build_vector_store, load_vector_store, get_retriever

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
    return "\n\n".join([doc.page_content for doc in docs])

def _create_chain_from_store(vector_store):
    retriever = get_retriever(vector_store , k=4)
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

def build_rag_chain(transcript:str):
    vector_store = build_vector_store(transcript)
    return _create_chain_from_store(vector_store)

def load_rag_chain():
    vector_store = load_vector_store()
    return _create_chain_from_store(vector_store)

def ask_question(rag_chain, question:str) -> str:
    print(f"Question: {question}")
    answer = rag_chain.invoke(question)
    print(f"Answer:{answer}")
    return answer.strip()



if __name__ == "__main__":
    transcript_file = "transcripts/transcript_en_20261129_012044.txt"

    with open(transcript_file, "r", encoding="utf-8") as f:
        sample_text = f.read()

    # 1. Build the RAG chain from your saved transcript
    chain = build_rag_chain(sample_text)

    # 2. Test asking questions
    ask_question(chain, "How many hours does it take to learn a new skill?")
    ask_question(chain, "What instrument did the speaker learn to play?")