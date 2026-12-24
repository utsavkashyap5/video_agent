
import uuid
from pathlib import Path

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

from backend.database import get_db
from backend.models import User
from backend.services.meeting_service import process_meeting


router = APIRouter()

UPLOAD_DIR = Path("temp_uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

DEV_USER_EMAIL = "dev@meetmind.local"

ALLOWED_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".mp4",
    ".mpeg", ".mpga", ".webm", ".ogg", ".flac"
}


def get_dev_user(db: Session) -> User:

    user = db.scalar(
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
