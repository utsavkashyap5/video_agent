import os 
from pydantic import SecretStr
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.runnables import RunnableParallel, RunnableLambda

load_dotenv(override=True)

def get_llm():
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    return ChatGroq(
        model="openai/gpt-oss-20b",
        api_key=SecretStr(api_key),
        temperature=0.2,
        max_retries=3,
    )

def split_transcript(transcript:str) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=8000,
        chunk_overlap=200,
    )
    return splitter.split_text(transcript)

def extract_from_long_transcript(
        transcript:str,
        map_instructions:str,
        reduce_instructions:str,
        empty_fallback:str,
    ) -> str:
        """
        Splits long transcripts into chunks, extracts items from each chunk in parallel,
        and merges/deduplicates them into one clean final list.
        """
        chunks = split_transcript(transcript)

        if not chunks:
             return empty_fallback

        llm = get_llm()

        map_prompt = ChatPromptTemplate.from_messages([
             ("system", map_instructions),
             ("human","{text}"),
        ])
        map_chain = map_prompt |llm |StrOutputParser()
        partial_results = map_chain.batch([{"text":chunk} for chunk in chunks],config={"max_concurrency": 2},)

        valid_results = [
             res.strip() for res in partial_results 
             if res.strip() and empty_fallback.lower() not in res.lower()
        ]
        if not valid_results:
             return empty_fallback

        if len(valid_results)==1:
             return valid_results[0]

        combined_text = "\n\n".join(valid_results)
        reduce_prompt = ChatPromptTemplate.from_messages([
             ("system", reduce_instructions),
             ("human","{text}"),
        ])

        reduce_chain = reduce_prompt |llm |StrOutputParser()
        return reduce_chain.invoke({"text":combined_text}).strip()

def extract_action_items(transcript:str) ->str:
     return extract_from_long_transcript(
            transcript=transcript,
            map_instructions=(
            "You are an expert meeting and video analyst. From this transcript portion, "
            "extract all action items or recommended next steps. For each provide:\n"
            "- Task description\n"
            "- Owner (who is responsible, or 'Not specified')\n"
            "- Deadline (if mentioned, else write 'Not specified')\n\n"
            "Format as a numbered list. If none found say 'No action items found.'"
            ),
            reduce_instructions=(
            "Combine these partial lists of action items from different parts of a transcript "
            "into one clean, deduplicated numbered list. Keep Task description, Owner, and Deadline "
            "for each item. Do not invent new items."
            ),
            empty_fallback="No action items found.",
     )

def extract_key_decisions(transcript: str) -> str:
    return extract_from_long_transcript(
        transcript=transcript,
        map_instructions=(
            "You are an expert meeting and video analyst. From this transcript portion, "
            "extract all key decisions made or core conclusions reached. Format as a numbered list. "
            "If none found say 'No key decisions found.'"
        ),
        reduce_instructions=(
            "Combine these partial lists of key decisions/conclusions into one clean, "
            "deduplicated numbered list. Keep only genuine decisions and conclusions."
        ),
        empty_fallback="No key decisions found.",
    )

def extract_questions(transcript: str) -> str:
    return extract_from_long_transcript(
        transcript=transcript,
        map_instructions=(
            "From this transcript portion, extract all unresolved questions, doubts, "
            "or topics needing follow-up. Format as a numbered list. "
            "If none found say 'No open questions found.'"
        ),
        reduce_instructions=(
            "Combine these partial lists of unresolved questions into one clean, "
            "deduplicated numbered list. Remove duplicate or already-answered questions."
        ),
        empty_fallback="No open questions found.",
    )
def extract_all_insights(transcript: str) -> dict[str, str]:
    return {
        "action_items": extract_action_items(transcript),
        "key_decisions": extract_key_decisions(transcript),
        "open_questions": extract_questions(transcript),
    }

if __name__ == "__main__":
    transcript_file = "transcripts/transcript_en_20261129_012044.txt"

    with open(transcript_file, "r", encoding="utf-8") as f:
        sample_text = f.read()

    print("Extracting chunked insights...\n")
    insights = extract_all_insights(sample_text)

    print("=== ACTION ITEMS ===")
    print(insights["action_items"], "\n")

    print("=== KEY DECISIONS ===")
    print(insights["key_decisions"], "\n")

    print("=== OPEN QUESTIONS ===")
    print(insights["open_questions"])
    