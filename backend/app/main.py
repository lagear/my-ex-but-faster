from dotenv import load_dotenv
load_dotenv()  # Load .env before any os.getenv() calls

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router
from app.db.database import init_db
import os

app = FastAPI(
    title="WhatsApp Persona API",
    description="Simula conversaciones basadas en historial de WhatsApp usando RAG + Ollama",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    os.makedirs("data/chroma_db", exist_ok=True)
    init_db()
    print("✅ Base de datos inicializada")


app.include_router(router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok", "message": "WhatsApp Persona API corriendo"}
