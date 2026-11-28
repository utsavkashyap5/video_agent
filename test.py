import os 
from datetime import datetime
from utils.audio_processor import process_input
from utils.whisper_transcriber import detect_language , transcribe_with_whisper
from utils.sarvam_transcriber import transcribe_with_sarvam

chunks = process_input("https://www.youtube.com/watch?v=2OMtkqsw034")
lang = detect_language(chunks[0])

if lang == "en":
    text = transcribe_with_whisper(chunks)
else:
    text = transcribe_with_sarvam(chunks,language_code="hi-IN",mode="translate")

os.makedirs("transcripts", exist_ok=True)
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output_file = os.path.join("transcripts", f"transcript_{lang}_{timestamp}.txt")

with open(output_file, "w", encoding="utf-8") as f:
    f.write(text)

print(f"Saved transcript successfully to: {output_file}")