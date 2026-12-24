import time
import random

from dotenv import load_dotenv
from groq import RateLimitError

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()


def get_llm():
    return ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0,
        max_retries=0,
        max_tokens=1200,
    )


def split_transcript(transcript: str) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=2500,
        chunk_overlap=150,
    )

    return splitter.split_text(transcript)


def invoke_with_retry(chain, text: str, max_attempts: int = 4) -> str:
    for attempt in range(max_attempts):
        try:
            return chain.invoke({"text": text})

        except RateLimitError:
            if attempt == max_attempts - 1:
                raise

            wait_time = (2 ** attempt) * 5 + random.uniform(0, 2)

            print(f"Rate limit reached. Retrying in {wait_time:.1f}s...")
            time.sleep(wait_time)

    raise RuntimeError("Summarization failed after retries.")


def summarize(transcript: str) -> str:
    if not transcript or not transcript.strip():
        return "No transcript content available to summarize."

    llm = get_llm()

    map_prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are an expert meeting summarizer. Summarize the provided "
            "transcript segment concisely. Preserve important discussions, "
            "key takeaways, decisions, and action items. Do not invent information.",
        ),
        ("human", "{text}"),
    ])

    map_chain = map_prompt | llm | StrOutputParser()

    chunks = split_transcript(transcript)
    chunk_summaries = []

    # Sequential processing to avoid concurrent API requests
    for index, chunk in enumerate(chunks, start=1):
        print(f"Summarizing chunk {index}/{len(chunks)}...")

        summary = invoke_with_retry(map_chain, chunk)
        chunk_summaries.append(summary)

        # Small delay between successful requests
        if index < len(chunks):
            time.sleep(2)

    if len(chunk_summaries) == 1:
        return chunk_summaries[0]

    combined_text = "\n\n".join(chunk_summaries)

    combine_prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "Combine the following partial meeting summaries into one "
            "coherent, structured summary. Remove repetition while preserving "
            "important information. Use clear headings and bullet points. "
            "Do not invent information.",
        ),
        ("human", "{text}"),
    ])

    combine_chain = combine_prompt | llm | StrOutputParser()

    print("Combining summaries...")

    return invoke_with_retry(combine_chain, combined_text)


if __name__ == "__main__":
    transcript_file = "transcripts/transcript_944e84a0-6ceb-4a49-90a2-192dcef4a51a_en.txt"

    with open(transcript_file, "r", encoding="utf-8") as file:
        transcript = file.read()

    print("Generating meeting summary...")

    summary = summarize(transcript)

    print("\nSUMMARY:\n")
    print(summary)
