from utils.audio_processor import process_input
from utils.transcriber import transcribe_chunks
from utils.sarvam_transcriber import transcribe_with_sarvam

my_chunks = process_input("https://www.youtube.com/watch?v=kI069Dz_xqM")

# transcript = transcribe_chunks(my_chunks)

# print("\n--- FINAL TRANSCRIPT ---\n")
# print(transcript)

# 2. Send chunks to Sarvam AI
hindi_text = transcribe_with_sarvam(my_chunks, language_code="hi-IN", mode="translate")

print("\n--- SARVAM TRANSCRIPT ---\n")
print(hindi_text)