from faster_whisper import WhisperModel

model = WhisperModel(
    "base",
    device="cpu",
    compute_type="int8",
    cpu_threads=8,
)

def detect_language(first_chunk_path:str) ->str:
    _, info = model.transcribe(first_chunk_path, beam_size=1)
    print(f"Detected language: {info.language} (confidence:{info.language_probability:.2f})")
    return info.language

def transcribe_with_whisper(chunk_paths:list[str]) ->str:
    full_transcript=[]

    for index, path in enumerate(chunk_paths):
        print(f"[Whisper] Transcribing chunk {index+1}/{len(chunk_paths)}...")
        segments, _ =model.transcribe(path,beam_size=5,language="en")

        for segment in segments:
            full_transcript.append(segment.text.strip())

    return " ".join(full_transcript).strip()

