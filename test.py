import os 
from datetime import datetime

# from backend.ai import audio_processor
# from backend.ai.whisper_transcription import detect_language,transcribe_with_whisper
# from backend.ai.sarvam_transcription import transcribe_with_sarvam
from backend.ai import summarization
from backend.ai.insights import extract_all_insights
from backend.ai.embeddings import add_transcript_to_user_store,ask_user_question
from backend.ai.rag import build_rag_chain, load_rag_chain, ask_question

# test_url = audio_processor.process_input("https://www.youtube.com/watch?v=VStT-EDoYpU")

# lang = detect_language(test_url[0])

# if lang == "en":
#     text = transcribe_with_whisper(test_url)
# else:
#     text = transcribe_with_sarvam(test_url,language_code="hi-IN",mode="translate")


# os.makedirs("transcripts", exist_ok=True)
# timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
# output_file = os.path.join("transcripts", f"transcript_{lang}_{timestamp}.txt")

# with open(output_file, "w", encoding="utf-8") as f:
#     f.write(text)

# print(f"Saved transcript successfully to: {output_file}")

transcript_file = "transcripts/transcript_hi_20261207_152119.txt"

with open(transcript_file, "r", encoding="utf-8") as f:
        video_transcript = f.read()

# print("Generating title...")
# title = summarization.generate_title(video_transcript)
# print(f"\nTITLE: {title}\n")

# print("Generating summary...")
# summary = summarization.summarize(video_transcript)
# print(f"SUMMARY:\n{summary}")

# print("Extracting chunked insights...\n")
# insights = extract_all_insights(video_transcript)


# print("=== ACTION ITEMS ===")
# print(insights["action_items"], "\n")

# print("=== KEY DECISIONS ===")
# print(insights["key_decisions"], "\n")
# print("=== OPEN QUESTIONS ===")
# print(insights["open_questions"])

user_id = 1
video_id = os.path.basename(transcript_file)

# add_transcript_to_user_store(
#         transcript=video_transcript,
#         user_id=user_id,
#         video_id=video_id,
# )
# answer = ask_user_question(
#     question="What are the main points discussed in this video?",
#     user_id=user_id,
#     video_id=video_id,
# )

# print("=== RAG ANSWER ===\n", answer)

chain = build_rag_chain(video_transcript, user_id=1, video_id="vid_101")
ask_question(chain, "What are the main takeaways?")
ask_question(chain, "Were any action items mentioned?")