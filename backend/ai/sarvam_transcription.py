import glob
import json 
import os
import shutil
import uuid
from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()

client = SarvamAI(api_subscription_key=os.getenv("SARVAM_API_KEY"))

SARVAM_OUTPUT_DIR = "sarvam_outputs"

def transcribe_with_sarvam(
        chunk_paths:list[str],
        language_code:str,
        mode:str = "translate",
) ->str:

    job_folder = os.path.join(SARVAM_OUTPUT_DIR, str(uuid.uuid4())[:8])
    os.makedirs(job_folder, exist_ok=True)

    try:
        
        job = client.speech_to_text_job.create_job(
            model="saaras:v4",
            mode=mode,
            language_code=language_code,
            with_diarization=False
        )

        print(f"[Sarvam AI] Uploading {len(chunk_paths)} chunk(s)...")
        job.upload_files(file_paths=chunk_paths)
        job.start()
        job.wait_until_complete()

        file_result = job.get_file_results()
        if not file_result["successful"]:
            raise RuntimeError(f"Sarvam transcription failed: {file_result['failed']}")

        job.download_outputs(output_dir=job_folder)

        full_transcript =[]

        for json_file in sorted(glob.glob(os.path.join(job_folder, "*.json"))):
            with open(json_file, "r" ,encoding="utf-8") as f:
                data = json.load(f)
                full_transcript.append(data.get("transcript",""))
        return " ".join(full_transcript).strip()

    finally:
        shutil.rmtree(job_folder , ignore_errors=True)