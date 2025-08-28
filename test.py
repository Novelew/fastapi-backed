# app.py
import os
import ssl
import smtplib
from email.message import EmailMessage

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import sessionmaker, declarative_base, Session

# ==============================
# SMTP — ЗАПОВНИ СВОЇ ДАНІ ТУТ
# ==============================
SMTP_HOST   = "smtp.gmail.com"
SMTP_PORT   = 465
SMTP_USER   = "frank01zeroy@gmail.com"
SMTP_PASS   = "rvayfzximqjxpdt"  # <-- app password, 16 символів без пробілів
FROM_EMAIL  = "frank01zeroy@gmail.com"
TO_EMAIL    = "popkarushwars@gmail.com"

# ==============================
# БД (SQLite)
# ==============================
SQLALCHEMY_DB_URL = "sqlite:///./data.db"
engine = create_engine(SQLALCHEMY_DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class ContactMessage(Base):
    __tablename__ = "contact_us"
    id       = Column(Integer, primary_key=True, index=True)
    fullname = Column(String, index=True)
    email    = Column(String, index=True)
    message  = Column(String, index=True)

Base.metadata.create_all(bind=engine)

# ==============================
# Pydantic (без alias/версій)
# ==============================
class ContactCreate(BaseModel):
    name: str
    email: EmailStr
    message: str

class ContactOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    message: str
    class Config:
        orm_mode = True

# ==============================
# FastAPI + CORS
# ==============================
app = FastAPI()

ALLOWED_ORIGINS = [
    "http://127.0.0.1:5500",
    "http://127.0.0.1:3000",
    "http://localhost:5500",
    "http://localhost:3000",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ==============================
# Найпростіша відправка листа
# ==============================
def send_mail(fullname: str, reply_email: str, body: str) -> None:
    from email.message import EmailMessage
    import ssl, smtplib, certifi

    msg = EmailMessage()
    msg["Subject"] = f"Contact form: {fullname}"
    msg["From"] = FROM_EMAIL
    msg["To"] = TO_EMAIL
    if reply_email:
        msg["Reply-To"] = reply_email
    msg.set_content(f"Name: {fullname}\nEmail: {reply_email}\n\nMessage:\n{body}\n")

    # Варіант A: SMTPS 465
    context = ssl.create_default_context(cafile=certifi.where())
    with smtplib.SMTP_SSL(SMTP_HOST, 465, context=context) as smtp:
        smtp.login(SMTP_USER, SMTP_PASS)
        smtp.send_message(msg)

    # АБО Варіант B: STARTTLS 587 (якщо 465 блокує антивірус/проксі)
    # with smtplib.SMTP(SMTP_HOST, 587) as smtp:
    #     smtp.ehlo()
    #     smtp.starttls(context=context)
    #     smtp.login(SMTP_USER, SMTP_PASS)
    #     smtp.send_message(msg)


# ==============================
# Ендпойнт
# ==============================
@app.post("/contact/", response_model=ContactOut)
def create_contact_message(payload: ContactCreate, db: Session = Depends(get_db)):
    # 1) зберегли в БД
    db_contact = ContactMessage(
        fullname=payload.name,
        email=payload.email,
        message=payload.message,
    )
    db.add(db_contact)
    db.commit()
    db.refresh(db_contact)

    # 2) відправили лист (просто і синхронно)
    try:
        send_mail(payload.name, payload.email, payload.message)
    except Exception as e:
        # якщо пошта впала — API все одно відповість 200, а ти побачиш помилку в логах
        print(f"[MAIL ERROR] {e}")

    # 3) віддаємо просту відповідь (name береться з fullname)
    return {
        "id": db_contact.id,
        "name": db_contact.fullname,
        "email": db_contact.email,
        "message": db_contact.message,
    }
