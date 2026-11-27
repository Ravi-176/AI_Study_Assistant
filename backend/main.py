from fastapi import FastAPI,Depends,HTTPException,UploadFile,File
from pydantic import BaseModel
from database import engine,Base,SessionLocal
from models.user import User
from models.document import Document
from schemas.user import UserCreate,UserResponse,UserUpdate,MessageResponse
from sqlalchemy.orm import Session
from schemas.document import DocumentCreate,DocumentResponse
from services.pdf_service import extract_text_from_pdf
from services.user_service import get_or_create_user
from firebase_auth import get_current_user
import os
import uuid
from pathlib import Path
import logging
import hashlib
from sqlalchemy.exc import IntegrityError

app=FastAPI()

Base.metadata.create_all(bind=engine)
def get_db():
    db=SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/auth/me")
def read_current_user(
    current_user:dict=Depends(get_current_user),
    db:Session=Depends(get_db),
):
    user=get_or_create_user(db,current_user)
    return {
        "id":user.id,
        "uid":user.firebase_uid,
        "name":user.name,
        "email":user.email,
    }
@app.post("/users",response_model=UserResponse)
def create_user(
                user:UserCreate,
                db:Session=Depends(get_db)
             ):
    new_user=User(
        firebase_uid=user.firebase_uid,
        name=user.name,
        email=user.email
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@app.get("/users",response_model=list[UserResponse])
def get_users(db:Session=Depends(get_db)):
    users=db.query(User).all()
    return users
@app.get("/users/{user_id}",response_model=UserResponse)
def get_user(user_id:int,db:Session=Depends(get_db)):
    user=db.query(User).filter(User.id==user_id).first()
    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return user
@app.put("/users/{user_id}",response_model=UserResponse)
def update_user(user_id:int,
                user_data:UserUpdate,
                db:Session=Depends(get_db)):
    user=db.query(User).filter(User.id==user_id).first()
    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )
    user.name=user_data.name
    user.email=user_data.email
    db.commit()
    db.refresh(user)
    return user
@app.delete("/users/{user_id}",response_model=MessageResponse)
def delete_user(user_id:int,db:Session=Depends(get_db)):
    user=db.query(User).filter(User.id==user_id).first()
    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )
    db.delete(user)
    db.commit()
    return {
        "message":"User deleted successfully"
    }
@app.post("/documents",response_model=DocumentResponse)
def create_document(document:DocumentCreate,
                    current_user:dict=Depends(get_current_user),
                    db:Session=Depends(get_db)):
    user=get_or_create_user(db,current_user)
    new_document=Document(
        user_id=user.id,
        file_name=document.file_name,
        file_path=document.file_path
    )
    db.add(new_document)
    db.commit()
    db.refresh(new_document)
    return new_document
@app.post("/documents/upload",response_model=DocumentResponse)
def upload_document(
                    file:UploadFile=File(...),
                    current_user:dict=Depends(get_current_user),
                    db:Session=Depends(get_db)
                    ):
    #we only accept pdf files for this endpoint
    if not file.filename or Path(file.filename).suffix.lower()!=".pdf":
        raise HTTPException(
            status_code=400,
            detail="Please upload a file in PDF format"
        )
    #get the owner from the verified firebase identity
    user=get_or_create_user(db,current_user)
    #read the uploaded pdf contents
    file_contents = file.file.read()

    #calculate sha-256 hash
    file_hash = hashlib.sha256(file_contents).hexdigest()
    #Check whether the user already uploaded the pdf
    existing_document = db.query(Document).filter(
        Document.user_id==user.id,
        Document.file_hash==file_hash
    ).first()
    if existing_document:
        raise HTTPException(
            status_code=409,
            detail="The PDF file is already uploaded"
        )
    #Give each upload a unique filename to avoid over writing on other files
    os.makedirs("uploads",exist_ok=True)
    safe_filename=Path(file.filename).name
    stored_filename=f"{uuid.uuid4().hex}_{safe_filename}"
    file_path=os.path.join("uploads",stored_filename)
    try:
        with open(file_path,"wb") as buffer:
            buffer.write(file_contents)
        extracted_text=extract_text_from_pdf(file_path)
        print(extracted_text[:2000])
        new_document=Document(
            user_id=user.id,
            file_name=file.filename,
            file_path=file_path,
            file_hash=file_hash,
            processing_status="processed"
        )
        db.add(new_document)
        db.commit()
        db.refresh(new_document)
        return new_document
    except IntegrityError:
        db.rollback()
        if(os.path.exists(file_path)):
            os.remove(file_path)
        raise HTTPException(
            status_code=409,
            detail="The PDF is already uploaded"
        )
    except Exception:
        db.rollback()
        if(os.path.exists(file_path)):
            os.remove(file_path)
        logging.exception("PDF upload failed!")
        raise HTTPException(
            status_code=500,
            detail="PDF could not be processed"
        )
@app.get("/documents",response_model=list[DocumentResponse])
def get_documents(current_user:dict=Depends(get_current_user),
                  db:Session=Depends(get_db)):
    user=get_or_create_user(db,current_user)
    documents=db.query(Document).filter(Document.user_id==user.id).order_by(Document.uploaded_at.desc()).all()
    return documents
@app.delete("/documents/{document_id}")
def delete_document(document_id:int,
                    current_user:dict=Depends(get_current_user),
                    db:Session=Depends(get_db)):
    #Identify the authenticated user
    user = get_or_create_user(db,current_user)
    #Document belonging to the user
    document=db.query(Document).filter(Document.id==document_id,
                                       Document.user_id==user.id).first()

    #If the document doesn't exist or isn't owned by user
    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )
    file_path = document.file_path
    #delete the database record
    db.delete(document)
    try:
        db.commit()
    except Exception:
        db.rollback()
        logging.exception("Document deletion failed!")
        raise HTTPException(
            status_code=500,
            detail="Could not delete document!"
        )
    #Delete the physical pdf
    if os.path.isfile(file_path):
        try:
            os.remove(file_path)
        except OSError:
            logging.exception("Could not remove uploaded pdf")

    return {
        "message":"Document deleted successfully!"
    }
