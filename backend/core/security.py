import os 
import jwt 


from datetime import datetime,timedelta,timezone
from pwdlib import PasswordHash

SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    raise ValueError("JWT key is missing from env.")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

password_hash = PasswordHash.recommended()

def hash_password(password:str) -> str:
    return password_hash.hash(password)

def verify_password(password:str,hashed_password:str) ->bool:
    return password_hash.verify(password,hashed_password)

def create_access_token(data:dict) -> str:
    payload = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload.update({"exp":expire})

    return jwt.encode(payload,SECRET_KEY,algorithm=ALGORITHM)

def decode_access_token(token:str) ->dict:
    return jwt.decode(
        token,
        SECRET_KEY,
        algorithms=ALGORITHM
    )