from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate 
from langchain_core.output_parsers import StrOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.runnables import RunnablePassthrough,RunnableLambda
from dotenv import load_dotenv
load_dotenv()

def get_llm():
    return ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0.0,
    max_retries=2,
    # other params...
)

def split_transcript(transcript:str)-> list[str]:
     splitter = RecursiveCharacterTextSplitter(
          chunk_size=4000,
          chunk_overlap=200,
     )
     return splitter.split_text(transcript)

def summarize(transcript:str) -> str:
     llm = get_llm()
     map_prompt = ChatPromptTemplate.from_messages([
         (
               "system",
                        "Summarize this portion of a video or meeting transcript concisely, "
                          "capturing the main ideas, key takeaways, and action items.",
                          
         ),
         ("human","{text}"),
     ])

     map_chain = map_prompt | llm | StrOutputParser()
     chunks = split_transcript(transcript)

     if not chunks:
          return "No transcript content available to summarize."

     chunk_summaries = map_chain.batch([{"text":chunk} for chunk in chunks])

     if len(chunk_summaries) == 1:
          return chunk_summaries[0]

     combined = "\n\n".join(chunk_summaries)

     combine__prompt  =ChatPromptTemplate.from_messages([
          (
               "system",
               "You are an expert content and meeting summarizer. Combine these partial summaries into one clean, well-structured summary using clear bullet points.",
          ),
          ("human","{text}"),
     ])

     combine_chain = combine__prompt | llm | StrOutputParser()
     return combine_chain.invoke({"text":combined})


def generate_title(transcript: str) -> str:
    llm = get_llm()

    title_prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "Based on the transcript, generate a short, clear, professional title "
            "(maximum 8 words). Return ONLY the title, nothing else.",
        ),
        ("human", "{text}"),
    ])

    title_chain = title_prompt | llm | StrOutputParser()
    return title_chain.invoke({"text": transcript[:2500]}).strip()
if __name__ == "__main__":
    # Replace with the exact filename inside your transcripts/ folder
    transcript_file = "transcripts/transcript_en_20261129_012044.txt"

    with open(transcript_file, "r", encoding="utf-8") as f:
        video_transcript = f.read()

    print("Generating title...")
    title = generate_title(video_transcript)
    print(f"\nTITLE: {title}\n")

    print("Generating summary...")
    summary = summarize(video_transcript)
    print(f"SUMMARY:\n{summary}")
