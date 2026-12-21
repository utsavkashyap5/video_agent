import logging
import uuid 
from pathlib import Path
from urllib.parse  import urlparse

from fastapi import APIRouter,UploadFile,File,Form,HTTPException
from starlette.concurrency import run_in_threadpool

from backend.services.meeting_service import process_meeting

router = APIRouter()
logger = logging.getLogger(__name__)

DEV_USER_ID = 1
UPLOAD_DIR = Path("temp_uploads")
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB

ALLOWED_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".mp4",
    ".mpeg", ".mpga", ".webm", ".ogg", ".flac"
}

def validate_youtube_url(url:str):
    parsed_url = urlparse(url)
    hostname = (parsed_url.hostname or "").lower()

    valid_domains = {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtu.be",
        "www.youtu.be"
    }

    if parsed_url.scheme != "https" or hostname not in valid_domains:
        raise HTTPException(
            status_code=400,
            detail="Invalid Youtube URL."
        )


@router.post("/")
async def create_meeting(
        file:UploadFile | None = File(None),
        youtube_url:str | None = Form(None)
):
    #Validate Input
    if file is None and youtube_url is None:
        raise HTTPException(400,"Provide a file or Youtube URL.")

    if file is not None and youtube_url is not None:
        raise HTTPException(400,"Provide only one input.")

    meeting_id = str(uuid.uuid4())
    temp_file = None

    try:
        #Handle file upload
        if file is not None:
            extension = Path(file.filename or "").suffix.lower()

            if extension not in ALLOWED_EXTENSIONS:
                raise HTTPException(400,"Unsupported file format.")

            UPLOAD_DIR.mkdir(parents=True,exist_ok=True)
            temp_file = UPLOAD_DIR / f"{meeting_id}{extension}"
            file_size = 0 

            with open(temp_file,"wb") as buffer:
                while chunk := await file.read(1024 * 1024):
                    file_size += len(chunk)

                    if file_size > MAX_FILE_SIZE:
                        raise HTTPException(413,"File exceeds 100 MB.")

                    buffer.write(chunk)

            source = str(temp_file)
        elif youtube_url is not None:
            validate_youtube_url(youtube_url)
            source = youtube_url

        else:
            raise HTTPException(400,"No valid input provided.")

        #run the meeting processing pipeline 

        result = await run_in_threadpool(
            process_meeting,
            source,
            DEV_USER_ID,
            meeting_id
        )

        result.pop("transcript_path",None)

        return {
            "success" :True,
            "data" :result
        }
    except HTTPException:
        raise

    except Exception:
        logger.exception("Meeting procesing failed")

        raise HTTPException(
            status_code=500,
            detail="Failed to process meeting."
        )

    finally:
        if file is not None:
            await file.close()

        if temp_file  is not None and temp_file.exists():
            temp_file.unlink()
