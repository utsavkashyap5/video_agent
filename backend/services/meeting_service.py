
import uuid

from sqlalchemy.orm import Session
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from backend.ai.audio_processor import process_input
from backend.ai.whisper_transcription import (
    detect_language,
    transcribe_with_whisper
)
from backend.ai.sarvam_transcription import transcribe_with_sarvam
from backend.ai.summarization import get_llm
from backend.ai.embeddings import add_transcript_to_user_store
from backend.models import Meeting


def generate_meeting_title(transcript: str) -> str:

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "Generate a professional meeting title based on the transcript. "
            "Maximum 8 words. Return only the title."
        ),
        ("human", "{text}")
    ])

    chain = prompt | get_llm() | StrOutputParser()

    title = chain.invoke({
        "text": transcript[:2500]
    }).strip().strip('"')

    return title or "Untitled Meeting"


def process_meeting(
    source: str,
    user_id: uuid.UUID,
    db: Session
):

    meeting_id = uuid.uuid4()

    source_url = (
        source if source.startswith(("http://", "https://"))
        else None
    )

    meeting = Meeting(
        id=meeting_id,
        user_id=user_id,
        title="Processing meeting",
        source_url=source_url,
        status="processing"
    )

    db.add(meeting)
    db.commit()

    try:

        # 1. Process audio/video
        processed_files = process_input(source)

        if not processed_files:
            raise ValueError("Audio processing failed.")

        # 2. Detect language
        language = detect_language(processed_files[0])

        # 3. Transcribe
        if language == "en":
            transcript = transcribe_with_whisper(processed_files)
        else:
            transcript = transcribe_with_sarvam(
                processed_files,
                language_code="hi-IN",
                mode="translate"
            )

        if not transcript or not transcript.strip():
            raise ValueError("Transcription failed.")

        # 4. Generate title
        title = generate_meeting_title(transcript)

        # 5. Save transcript and meeting details in PostgreSQL
        meeting.title = title
        meeting.transcript = transcript
        meeting.language = language

        db.commit()

        # 6. Index transcript in ChromaDB
        add_transcript_to_user_store(
            transcript=transcript,
            user_id=str(user_id),
            video_id=str(meeting_id)
        )

        # 7. Mark processing complete
        meeting.status = "completed"
        db.commit()

        return {
            "meeting_id": str(meeting_id),
            "title": title,
            "language": language,
            "status": meeting.status
        }

    except Exception:
        db.rollback()

        # Preserve the failed meeting record
        failed_meeting = db.get(Meeting, meeting_id)

        if failed_meeting:
            failed_meeting.status = "failed"
            db.commit()

        raise
