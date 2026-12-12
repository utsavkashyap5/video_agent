from backend.services.meeting_service import process_meeting
from backend.ai.rag import answer_question


# -----------------------------------------
# Test Configuration
# -----------------------------------------

SOURCE = "https://www.youtube.com/watch?v=4MAupwjl3pc"

USER_ID = 1

MEETING_ID = "meeting_test_001"


# -----------------------------------------
# Run Meeting Pipeline
# -----------------------------------------

result = process_meeting(
    source=SOURCE,
    user_id=USER_ID,
    meeting_id=MEETING_ID,
)


# -----------------------------------------
# Display Results
# -----------------------------------------

print("\n========== MEETING RESULTS ==========")

print("\nTITLE:")
print(result["title"])

print("\nLANGUAGE:")
print(result["language"])

print("\nSUMMARY:")
print(result["summary"])

print("\nACTION ITEMS:")
print(result["insights"]["action_items"])

print("\nKEY DECISIONS:")
print(result["insights"]["key_decisions"])

print("\nOPEN QUESTIONS:")
print(result["insights"]["open_questions"])

print("\nTRANSCRIPT PATH:")
print(result["transcript_path"])


# -----------------------------------------
# Test RAG
# -----------------------------------------

print("\n========== TESTING RAG ==========")

answer = answer_question(
    question="What are the main points discussed?",
    user_id=USER_ID,
    video_id=MEETING_ID,
)

print("\nANSWER:")
print(answer["answer"])

print("\nSOURCES:")
print(answer["sources"])


print("\n========== PIPELINE FINISHED ==========")