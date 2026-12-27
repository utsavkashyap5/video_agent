from fastapi import FastAPI
from backend.api.routes import meetings
from backend.api.routes import db_test
from backend.api.routes import auth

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

app.include_router(
    db_test.router,
    prefix="/api/v1",
    tags=["Database"]
)

app.include_router(
    auth.router,
    prefix="/api/v1/auth",
    tags=["Authentication"]
)

@app.get("/")
def root():
    return {"message": "Welcome to MeetMind AI API"}
 