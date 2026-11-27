from sqlalchemy import Column,Integer,String,DateTime,ForeignKey,UniqueConstraint
from database import Base
from datetime import datetime
from sqlalchemy.orm import relationship
class Document(Base):
    __tablename__="documents"
    __table_args__=(
        UniqueConstraint(
            "user_id",
            "file_hash",
            name="uq_documents_user_file_hash"
        ),
    )
    id=Column(Integer,primary_key=True,index=True)
    user_id=Column(Integer,ForeignKey("users.id"),nullable=False)
    file_name=Column(String,nullable=False)
    file_path=Column(String,nullable=False)
    file_hash=Column(String(64),nullable=False)
    uploaded_at=Column(DateTime,default=datetime.utcnow)
    processing_status = Column(String,default="uploaded",nullable=False)
    user=relationship("User",back_populates="documents")
