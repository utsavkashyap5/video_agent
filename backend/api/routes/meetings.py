
import uuid
from pathlib import Path
import logging 


logger = logging.getLogger(__name__)
from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    HTTPException,
    Depends
)

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel,Field
from backend.database import get_db
from backend.models import User
from backend.services.meeting_service import process_meeting
from backend.ai.insights import extract_all_insights 
from backend.models import Meeting
from backend.ai.summarization import summarize
from backend.ai.rag import answer_question


class AskQuestionRequest(BaseModel):
    question:str = Field(
        min_length=1,
        max_length=2000
    )


router = APIRouter()

UPLOAD_DIR = Path("temp_uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

DEV_USER_EMAIL = "dev@meetmind.local"

ALLOWED_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".mp4",
    ".mpeg", ".mpga", ".webm", ".ogg", ".flac"
}


def get_dev_user(db: Session) -> User:

    user: User | None = db.scalar(
        select(User).where(User.email == DEV_USER_EMAIL)
    )

    if user is None:
        user = User(
            name="MeetMind Developer",
            email=DEV_USER_EMAIL,
            password_hash="development-only-placeholder"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

    return user


@router.post("/process")
def create_meeting(
    youtube_url: str | None = Form(None),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db)
):

    has_url = bool(youtube_url and youtube_url.strip())

    if file is None and not has_url:
        raise HTTPException(
            status_code=400,
            detail="Provide a YouTube URL or upload a file."
        )

    if file is not None and has_url:
        raise HTTPException(
            status_code=400,
            detail="Provide either a URL or a file, not both."
        )

    file_path: Path | None = None

    try:

        if file is not None:

            extension = Path(file.filename or "").suffix.lower()

            if extension not in ALLOWED_EXTENSIONS:
                raise HTTPException(
                    status_code=400,
                    detail="Unsupported file format."
                )

            file_path = UPLOAD_DIR / f"{uuid.uuid4()}{extension}"

            with file_path.open("wb") as buffer:
                while chunk := file.file.read(1024 * 1024):
                    buffer.write(chunk)

            source: str = str(file_path)

        else:
            source = youtube_url.strip()

        user = get_dev_user(db)

        result = process_meeting(
            source=source,
            user_id=user.id,
            db=db
        )

        return {
            "success": True,
            "data": result
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:

        if file is not None:
            file.file.close()

        if file_path is not None:
            file_path.unlink(missing_ok=True)


@router.post("{meeting_id}/insights")
async def generate_meeting_insights(
    meeting_id:uuid.UUID,
    db:Session = Depends(get_db)
):
    user = get_dev_user(db)

    meeting = db.scalar(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.user_id == user.id
        )
    )

    if meeting is None:
        raise HTTPException(
            status_code=404,
            detail="Meeting not found"
        )

    
    transcript = meeting.transcript 

    if not transcript or not transcript.strip():
        raise HTTPException(
            status_code=400,
            detail="Transcript is not available."
        )

    if meeting.insights is not None:
        return {
            "success":True,
            "meeting_id":str(meeting.id),
            "insights":meeting.insights
        }

    try:
        insights = await run_in_threadpool(
            extract_all_insights,
            transcript
        )

        meeting.insights = insights 
        db.commit()

        return {
            "success":True,
            "meeting_id":str(meeting.id),
            "insights":insights
        }

    except  Exception as e:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


@router.post("/{meeting_id}/summary")
async def generate_meeting_summary(
    meeting_id = uuid.UUID,
    db: Session = Depends(get_db)
):

    user = get_dev_user(db)

    meeting = db.scalar(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.user_id ==user.id
        )
    )

    if meeting is None:
        raise HTTPException(
            status_code=404,
            detail="Meeting not found."
        )

    transcript = meeting.transcript

    if not transcript or not transcript.strip():
        raise HTTPException(
            status_code=400,
            detail="Transcript is not available."
        )

    if meeting.summary:
        return {
            "success":True,
            "meeting_id":str(meeting.id),
            "summary":meeting.summary
        }


    try:
        summary = await run_in_threadpool(
            summarize,
            transcript
        )

        meeting.summary = summary
        db.commit()

        return {
            "success":True,
            "meeting_id":str(meeting.id),
            "summary":summary
        }

    except Exception as e:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


@router.post("/{meeting_id}/ask")
async def ask_meeting_question(
    meeting_id:uuid.UUID,
    request:AskQuestionRequest,
    db: Session = Depends(get_db)
):

    user = get_dev_user(db)

    meeting = db.scalar(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.user_id == user.id
        )
    )

    if meeting is None:
        raise HTTPException(
            status_code=404,
            detail="Meeting not found."
        )

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    if not meeting.transcript:
        raise HTTPException(
            status_code=400,
            detail="Transcript is not available"
        )

    try:

        result = await run_in_threadpool(
            answer_question,
            question,
            str(user.id),
            str(meeting.id)
        )

        return {
            "success":True,
            "meeting_id":str(meeting.id),
            "question":question,
            "answer":result["answer"],
            "sources":result["sources"]
        }

    except Exception as e:

        logger.exception("Q/A endpoint failed")
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )