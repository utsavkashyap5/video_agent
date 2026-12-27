from fastapi import Depends, HTTPException,Request,status
from sqlalchemy.orm import Session
import jwt

from backend.database import get_db
from backend.mode