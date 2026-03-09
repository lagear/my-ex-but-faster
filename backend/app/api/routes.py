"""
API Routes — FastAPI
Endpoints:
  POST /api/upload                       — Upload WhatsApp .txt or iMessage .csv
  POST /api/conversations/{id}/merge     — Merge a second file into existing conversation
  POST /api/chat                         — Chat with the simulated persona
  GET  /api/conversations                — List loaded conversations
  GET  /api/conversations/{id}/messages  — Full-text message search
  GET  /api/models                       — List available Ollama models
  GET  /api/ollama/health                — Test Ollama connection
  DELETE /api/conversations/{id}         — Delete a conversation
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
import uuid
import os
import httpx

from app.db.database import get_db
from app.db.models import Conversation, Message
from app.services.parser import parse_any, detect_participants, merge_and_sort, filter_persona_messages
from app.services.embeddings import add_messages_to_vectordb, search_similar, delete_conversation_index
from app.services.llm import generate_response, list_ollama_models, RAG_TOP_K

router = APIRouter()


class ChatRequest(BaseModel):
    conversation_id: str
    message: str
    persona_name: str

class ChatResponse(BaseModel):
    response: str
    sources: int
    similarity_avg: float


def _decode_content(content: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail="Could not decode file — unsupported encoding.")


@router.post("/upload")
async def upload_chat(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    fname = file.filename or ""
    if not (fname.endswith(".txt") or fname.endswith(".csv")):
        raise HTTPException(status_code=400, detail="Only .txt (WhatsApp) or .csv (iMessage) files are accepted.")

    content = await file.read()
    text = _decode_content(content)

    all_messages = parse_any(text, fname)
    if not all_messages:
        raise HTTPException(status_code=422, detail="No messages found in the file.")

    messages = filter_persona_messages(all_messages)
    if not messages:
        raise HTTPException(status_code=422, detail="No messages from a +591 sender were found.")

    participants = detect_participants(messages)

    conv_id = str(uuid.uuid4())
    conversation = Conversation(
        id=conv_id,
        filename=fname,
        participants=",".join(participants),
        message_count=len(messages),
    )
    db.add(conversation)

    db_messages = [
        Message(
            conversation_id=conv_id,
            sender=msg["sender"],
            content=msg["content"],
            timestamp=msg["timestamp"],
        )
        for msg in messages
    ]
    db.bulk_save_objects(db_messages)
    db.commit()

    indexed = add_messages_to_vectordb(conv_id, messages)

    return {
        "conversation_id": conv_id,
        "filename": fname,
        "participants": participants,
        "message_count": len(messages),
        "indexed_in_vectordb": indexed,
    }


@router.post("/conversations/{conv_id}/merge")
async def merge_conversation(
    conv_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    conv = db.query(Conversation).filter(Conversation.id == conv_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    fname = file.filename or ""
    if not (fname.endswith(".txt") or fname.endswith(".csv")):
        raise HTTPException(status_code=400, detail="Only .txt (WhatsApp) or .csv (iMessage) files are accepted.")

    content = await file.read()
    text = _decode_content(content)

    new_messages = filter_persona_messages(parse_any(text, fname))
    if not new_messages:
        raise HTTPException(status_code=422, detail="No messages from a +591 sender were found in the uploaded file.")

    existing_db_msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv_id)
        .order_by(Message.timestamp)
        .all()
    )
    existing_messages = [
        {"sender": m.sender, "content": m.content, "timestamp": m.timestamp}
        for m in existing_db_msgs
    ]

    merged = merge_and_sort(existing_messages, new_messages)
    added_count = len(merged) - len(existing_messages)

    new_only = [
        m for m in merged
        if not any(
            e["sender"] == m["sender"]
            and e["content"] == m["content"]
            and str(e["timestamp"]) == str(m["timestamp"])
            for e in existing_messages
        )
    ]
    if new_only:
        db_new = [
            Message(
                conversation_id=conv_id,
                sender=m["sender"],
                content=m["content"],
                timestamp=m["timestamp"],
            )
            for m in new_only
        ]
        db.bulk_save_objects(db_new)

    all_participants = detect_participants(merged)
    conv.participants = ",".join(all_participants)
    conv.message_count = len(merged)
    db.commit()

    delete_conversation_index(conv_id)
    indexed = add_messages_to_vectordb(conv_id, merged)

    return {
        "conversation_id": conv_id,
        "merged_file": fname,
        "total_messages": len(merged),
        "new_messages_added": added_count,
        "participants": all_participants,
        "indexed_in_vectordb": indexed,
    }


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == request.conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if request.persona_name not in conv.participants.split(","):
        raise HTTPException(status_code=400, detail=f"'{request.persona_name}' is not a participant.")

    relevant_chunks = search_similar(
        query=request.message,
        conversation_id=request.conversation_id,
        persona_name=request.persona_name,
        n_results=RAG_TOP_K,
    )

    similarity_avg = (
        sum(c["similarity"] for c in relevant_chunks) / len(relevant_chunks)
        if relevant_chunks else 0.0
    )

    try:
        response_text = await generate_response(
            user_message=request.message,
            persona_name=request.persona_name,
            relevant_chunks=relevant_chunks,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

    return ChatResponse(
        response=response_text,
        sources=len(relevant_chunks),
        similarity_avg=round(similarity_avg, 3),
    )


@router.get("/conversations")
async def list_conversations(db: Session = Depends(get_db)):
    convs = db.query(Conversation).order_by(Conversation.created_at.desc()).all()
    return [
        {
            "id": c.id,
            "filename": c.filename,
            "participants": c.participants.split(","),
            "message_count": c.message_count,
            "created_at": str(c.created_at),
        }
        for c in convs
    ]


@router.get("/conversations/{conv_id}/messages")
async def get_messages(
    conv_id: str,
    search: Optional[str] = Query(None),
    sender: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Message).filter(Message.conversation_id == conv_id)
    if search:
        query = query.filter(Message.content.ilike(f"%{search}%"))
    if sender:
        query = query.filter(Message.sender == sender)
    total = query.count()
    messages = query.order_by(Message.timestamp).offset(offset).limit(limit).all()
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "messages": [
            {"id": m.id, "sender": m.sender, "content": m.content, "timestamp": str(m.timestamp)}
            for m in messages
        ],
    }


@router.delete("/conversations/{conv_id}")
async def delete_conversation(conv_id: str, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conv_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conv)
    db.commit()
    delete_conversation_index(conv_id)
    return {"message": f"Conversation '{conv.filename}' deleted"}


@router.get("/models")
async def get_models():
    models = await list_ollama_models()
    return {"models": models, "current": os.getenv("OLLAMA_MODEL", "llama3.1")}


@router.get("/ollama/health")
async def ollama_health():
    base_url       = os.getenv("OLLAMA_BASE_URL")
    expected_model = os.getenv("OLLAMA_MODEL")
    config = {"ollama_url": base_url, "expected_model": expected_model}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            res = await client.get(f"{base_url}/api/tags")
            res.raise_for_status()
            data = res.json()
        available_models = [m["name"] for m in data.get("models", [])]
        model_ready      = any(expected_model in m for m in available_models)
        return {**config, "status": "connected", "model_ready": model_ready, "available_models": available_models}
    except httpx.ConnectError:
        return {**config, "status": "unreachable", "model_ready": False, "available_models": [], "tip": "Run: ollama serve"}
    except Exception as e:
        return {**config, "status": "error", "model_ready": False, "available_models": [], "tip": str(e)}
