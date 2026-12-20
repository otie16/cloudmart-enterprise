import os
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, String, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from jose import jwt
from passlib.context import CryptContext
from prometheus_fastapi_instrumentator import Instrumentator

DATABASE_URL = os.environ["DATABASE_URL"]
JWT_SECRET = os.environ["JWT_SECRET"]
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(bind=engine)
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class Credentials(BaseModel):
    email: EmailStr
    password: str

app = FastAPI(title="CloudMart Auth Service", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS","http://localhost:5173").split(","), allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
Instrumentator().instrument(app).expose(app)

@app.on_event("startup")
def startup(): Base.metadata.create_all(engine)

@app.get("/health/live")
def live(): return {"status":"alive","service":"auth-service"}

@app.get("/health/ready")
def ready():
    try:
        with engine.connect() as c: c.exec_driver_sql("SELECT 1")
        return {"status":"ready"}
    except Exception as e: raise HTTPException(503, "database unavailable")

@app.post("/auth/register", status_code=201)
def register(data: Credentials):
    if len(data.password) < 10: raise HTTPException(400, "Password must be at least 10 characters")
    with Session() as db:
        if db.scalar(select(User).where(User.email == data.email)): raise HTTPException(409, "Email already registered")
        user = User(email=data.email, password_hash=pwd.hash(data.password))
        db.add(user); db.commit(); db.refresh(user)
        return {"id":user.id,"email":user.email}

@app.post("/auth/login")
def login(data: Credentials):
    with Session() as db:
        user = db.scalar(select(User).where(User.email == data.email))
        if not user or not pwd.verify(data.password, user.password_hash): raise HTTPException(401, "Invalid credentials")
        now = datetime.now(timezone.utc)
        token = jwt.encode({"sub":str(user.id),"email":user.email,"iat":now,"exp":now+timedelta(minutes=int(os.getenv("JWT_EXPIRE_MINUTES","60")))}, JWT_SECRET, algorithm=ALGORITHM)
        return {"access_token":token,"token_type":"bearer","expires_in":int(os.getenv("JWT_EXPIRE_MINUTES","60"))*60,"user":{"id":user.id,"email":user.email}}
