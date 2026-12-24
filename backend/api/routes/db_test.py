from fastapi import APIRouter,Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from backend.database import get_db

router = APIRouter()

@router.get("/db-check")
def database_check(db: Session = Depends(get_db)):
    results = db.execute(text("SELECT version()"))

    return {
        "status" :"connected",
        "database" : results.scalar()
    }