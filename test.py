from utils.audio_processor import process_input
from utils.transcriber import transcribe_chunks

my_chunks = process_input("https://www.youtube.com/watch?v=YGgNBcIgI4s")

transcript = transcribe_chunks(my_chunks)

print("\n--- FINAL TRANSCRIPT ---\n")
print(transcript)