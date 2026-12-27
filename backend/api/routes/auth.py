from fastapi import APIRouter,Depends,HTTPException,status,Response
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.database import get_db
from backend.models import User
from backend.schemas.auth import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse
)

from backend.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)

router = APIRouter()

@router.post("/register", response_model=UserResponse)
def register_user(
    request:UserRegister,
    db :Session = Depends(get_db)
):

    existing_user = db.scalar(
        select(User).where(User.email == request.email)
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user = User(
        name=request.name,
        email=request.email,
        password_hash=hash_password(request.password)
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return UserResponse(
        id = str(user.id),
        name=user.name,
        email=user.email
    )


@router.post("/login")
def login_user(
    request:UserLogin,
    response:Response,
    db:Session = Depends(get_db)
    
):
    user = db.scalar(
        select(User).where(User.email == request.email)
    )

    if not user or not verify_password(
        request.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code= status.HTTP_401_UNAUTHORIZED,
            detail="Invaild email or password"
        )

    access_token = create_access_token({
        "sub": str(user.id)
    })

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=30 * 60,
        path="/",
    )

    return {
        "success":True,
        "message":"Login successful",
        "user":{
            "id":str(user.id),
            "name":user.name,
            "email":user.email,
        }
    }

@router.post("/logout")
def logout_user(response:Response):
    response.delete_cookie(
        key="access_token",
        httponly=True,
        secure=False,
        samesite="lax",
        path="/",
    )

    return {
        "success":True,
        "message":"Logged out successfully"
    }


