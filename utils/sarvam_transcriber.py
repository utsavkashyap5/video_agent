import os
import json
import glob
from dotenv import load_dotenv
from sarvamai import SarvamAI

# Load SARVAM_API_KEY from the .env file
load_dotenv()

client = SarvamAI(api_subscription_key=os.getenv("SARVAM_API_KEY"))


def transcribe_with_sarvam(
    audio_paths: list[str],
    language_code: str = "hi-IN",
    mode: str = "codemix",
    output_dir: str = "sarvam_outputs",
) -> str:
    """
    Transcribes audio file(s) using Sarvam AI's Saaras v4 Batch API.
    - language_code: "hi-IN" (Hindi), "en-IN" (Indian English), or "unknown" (auto-detect)
    - mode: "transcribe" (Devanagari), "codemix" (Hindi + English mix), "translit" (Roman script), "translate" (English)
    """
    os.makedirs(output_dir, exist_ok=True)

    # 1. Create the batch job with your settings
    job = client.speech_to_text_job.create_job(
        model="saaras:v4",
        mode=mode,
        language_code=language_code,
        with_diarization=False,  # Set True if you want SPEAKER_00, SPEAKER_01 labels
    )

    # 2. Upload your audio file(s) (accepts up to 20 files, max 2 hours each)
    print(f"Uploading {len(audio_paths)} file(s) to Sarvam AI...")
    job.upload_files(file_paths=audio_paths)

    # 3. Start processing and wait until finished
    print("Transcription started. Waiting for completion...")
    job.start()
    job.wait_until_complete()

    # 4. Check results and download the output JSON files
    file_results = job.get_file_results()
    if not file_results["successful"]:
        raise RuntimeError(f"Sarvam transcription failed: {file_results['failed']}")

    job.download_outputs(output_dir=output_dir)

    # 5. Read and combine the transcript text from the downloaded JSON file(s)
    full_transcript = []
    json_files = sorted(glob.glob(os.path.join(output_dir, "*.json")))

    for json_file in json_files:
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            full_transcript.append(data.get("transcript", ""))

    return " ".join(full_transcript).strip()
