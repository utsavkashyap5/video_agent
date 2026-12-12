import os 
import re 
from pathlib import Path
from backend.ai import audio_processor
from backend.ai.whisper_transcription import (
    detect_language,
    transcribe_with_whisper,
)
from backend.ai.sarvam_transcription import(
    transcribe_with_sarvam
)

from backend.ai import summarization
from backend.ai.insights import extract_all_insights
from backend.ai.embeddings import add_transcript_to_user_store

TRANSCRIPT_DIR = "transcripts"

def save_transcript(transcript, language ,meeting_id):
    os.makedirs(TRANSCRIPT_DIR,exist_ok=True)

    safe_meeting_id = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        str(meeting_id),
    )

    filename = f"transcript_{safe_meeting_id}_{language}.txt"

    file_path = os.path.join(
        TRANSCRIPT_DIR,
        filename,
    )

    with open(file_path, "w", encoding="utf-8") as file:
        file.write(transcript)

    return file_path

def process_meeting(source,user_id, meeting_id):
    if not source:
        raise ValueError("Meeting source cannot be empty.")

    if user_id is None:
        raise ValueError("User ID is required.")

    if not meeting_id:
        raise ValueError("Meeting ID is required.")

    print("\n========== MEETMIND AI ==========")
    print("Starting meeting processing...")

    print("\n[1/7] Processing media...")

    processed_files = audio_processor.process_input(source)

    if not processed_files:
        raise ValueError ("No audio file were generated.")

    print("\n[2/7] Detecting language...")

    language = detect_language(processed_files[0])

    print(f"Detected language:{language}")



    print("\n[3/7] Transcribing media...")

    if language == "en":
        transcript = transcribe_with_whisper(
            processed_files
        )
    else:
        transcript = transcribe_with_sarvam(
            processed_files,
            language_code="hi-IN",
            mode="translate",
        )

    print("\n[4/7] Saving Transcript....")

    transcript_path = save_transcript(
        transcript=transcript,
        language=language,
        meeting_id=meeting_id
    )

    print("\n[5/7] Generating title and summary...")

    title = summarization.generate_title(transcript)
    summary = summarization.summarize(transcript)

    print("\n[6/7] Extracting meeting insights...")

    insights = extract_all_insights(transcript)

    print("\n[7/7] Saving transcript embeddings...")

    add_transcript_to_user_store(
        transcript=transcript,
        user_id=user_id,
        video_id=meeting_id
    )

    print("\nMeeting processing completed successfully!")

    return {
        "meeting_id": str(meeting_id),
        "user_id": str(user_id),
        "title": title,
        "language": language,
        "transcript": transcript,
        "transcript_path": transcript_path,
        "summary": summary,
        "insights": {
            "action_items": insights["action_items"],
            "key_decisions": insights["key_decisions"],
            "open_questions": insights["open_questions"],
        },
        "status": "completed",
    }