from fastapi import FastAPI
from backend.api.routes import meetings

app = FastAPI(
    title="MeetMind AI",
    description="AI-powered Meeting Intelligence Platform",
    version="1.0.0"
)

app.include_router(
    meetings.router,
    prefix="/api/v1/meetings",
    tags=["Meetings"]
)


@app.get("/")
def root():
    return {"message": "Welcome to MeetMind AI API"}