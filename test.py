
import os
from datetime import datetime

from backend.ai import audio_processor
from backend.ai.whisper_transcription import (
    detect_language,
    transcribe_with_whisper,
)
from backend.ai.sarvam_transcription import transcribe_with_sarvam
from backend.ai import summarization
from backend.ai.insights import extract_all_insights

from backend.ai.embeddings import add_transcript_to_user_store
from backend.ai.rag import answer_question


def main():

    # ----------------------------------
    # 1. Process YouTube URL
    # ----------------------------------

    youtube_url = "https://www.youtube.com/watch?v=VStT-EDoYpU"

    print("Processing video...")

    processed_files = audio_processor.process_input(youtube_url)

    if not processed_files:
        raise ValueError("No audio/video files were generated.")

    # ----------------------------------
    # 2. Detect Language
    # ----------------------------------

    lang = detect_language(processed_files[0])

    print(f"Detected language: {lang}")

    # ----------------------------------
    # 3. Transcription
    # ----------------------------------

    print("Transcribing video...")

    if lang == "en":

        transcript = transcribe_with_whisper(processed_files)

    else:

        transcript = transcribe_with_sarvam(
            processed_files,
            language_code="hi-IN",
            mode="translate",
        )

    if not transcript or not transcript.strip():
        raise ValueError("Transcription returned empty text.")

    # ----------------------------------
    # 4. Save Transcript
    # ----------------------------------

    os.makedirs("transcripts", exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_file = os.path.join(
        "transcripts",
        f"transcript_{lang}_{timestamp}.txt",
    )

    with open(output_file, "w", encoding="utf-8") as file:
        file.write(transcript)

    print(f"Transcript saved: {output_file}")

    # IMPORTANT:
    # Use the newly generated transcript.
    # Do not read an old hardcoded file.

    with open(output_file, "r", encoding="utf-8") as file:
        video_transcript = file.read()

    # ----------------------------------
    # 5. Generate Title
    # ----------------------------------

    print("\nGenerating title...")

    title = summarization.generate_title(video_transcript)

    print(f"\nTITLE: {title}")

    # ----------------------------------
    # 6. Generate Summary
    # ----------------------------------

    print("\nGenerating summary...")

    summary = summarization.summarize(video_transcript)

    print(f"\nSUMMARY:\n{summary}")

    # ----------------------------------
    # 7. Extract Insights
    # ----------------------------------

    print("\nExtracting insights...")

    insights = extract_all_insights(video_transcript)

    print("\n=== ACTION ITEMS ===")
    print(insights["action_items"])

    print("\n=== KEY DECISIONS ===")
    print(insights["key_decisions"])

    print("\n=== OPEN QUESTIONS ===")
    print(insights["open_questions"])

    # ----------------------------------
    # 8. Store Transcript in ChromaDB
    # ----------------------------------

    user_id = 1

    video_id = os.path.splitext(
        os.path.basename(output_file)
    )[0]

    print("\nSaving transcript to ChromaDB...")

    add_transcript_to_user_store(
        transcript=video_transcript,
        user_id=user_id,
        video_id=video_id,
    )

    print("Transcript successfully indexed!")

    # ----------------------------------
    # 9. Test RAG
    # ----------------------------------

    print("\nTesting RAG...")

    result = answer_question(
        question="What are the main points discussed in this video?",
        user_id=user_id,
        video_id=video_id,
    )

    print("\n=== RAG ANSWER ===")
    print(result["answer"])

    print("\n=== SOURCES ===")

    for source in result["sources"]:

        print(f"Video ID: {source['video_id']}")
        print(f"Chunk: {source['chunk_index']}")
        print(f"Content: {source['content']}")
        print("----------------------")

    print("\nPipeline completed successfully!")


if __name__ == "__main__":
    main()
