import uuid 
from datetime import datetime,timezone

from sqlalchemy import String,Text,DateTime,ForeignKey
from sqlalchemy.orm import Mapped,mapped_column,relationship
from sqlalchemy import Uuid

from backend.database import Base

class User(Base):
    __tablename__ = "user"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    name:Mapped[str] = mapped_column(String(100))
    email:Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True
    )
    password_hash:Mapped[str] = mapped_column(String(225))
    created_at:Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda:datetime.now(timezone.utc)
    )

    meetings:Mapped[list["Meeting"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan"
    )


class Meeting(Base):
    __tablename__ = "meetings"
    id:Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    user_id:Mapped[uuid.UUID] = mapped_column(
        ForeignKey("user.id" ,ondelete="CASCADE"),
        index=True
    )

    title:Mapped[str] = mapped_column(String(225))

    source_url:Mapped[str |None] = mapped_column(
        Text,
        nullable=True
    )

    language:Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    status:Mapped[str] = mapped_column(
        String(30),
        default="completed"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda:datetime.now(timezone.utc)
    )

    user:Mapped["User"] = relationship(
        back_populates="meetings"
    )
