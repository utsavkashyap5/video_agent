from faster_whisper import WhisperModel

model = WhisperModel("base" , device="cpu",compute_type="int8")

def transcribe_chunks(chunk_path:list[str]) -> str:
    full_transcript =[]
    for index, path in enumerate(chunk_path):
        print(f"Transcribing chunk {index + 1}/{len(chunk_path)}: {path}")
        segments, info = model.transcribe(path, beam_size=5)

        for segment in segments:
            full_transcript.append(segment.text.strip())

    return " ".join(full_transcript)