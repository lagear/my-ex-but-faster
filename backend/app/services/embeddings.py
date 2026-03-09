"""
Embeddings module using ChromaDB for semantic search.
Model: paraphrase-multilingual-MiniLM-L12-v2 (supports Spanish and other languages).
"""
import chromadb
from chromadb.utils import embedding_functions
from typing import List, Dict
import os

CHROMA_PATH = os.getenv("CHROMA_PATH", "./data/chroma_db")

_embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="paraphrase-multilingual-MiniLM-L12-v2"
)

_client: chromadb.ClientAPI | None = None


def get_client() -> chromadb.ClientAPI:
    global _client
    if _client is None:
        os.makedirs(CHROMA_PATH, exist_ok=True)
        _client = chromadb.PersistentClient(path=CHROMA_PATH)
    return _client


def _collection_name(conversation_id: str) -> str:
    return f"conv_{conversation_id.replace('-', '_')}"


def get_or_create_collection(conversation_id: str):
    client = get_client()
    return client.get_or_create_collection(
        name=_collection_name(conversation_id),
        embedding_function=_embedding_fn,
        metadata={"hnsw:space": "cosine"},
    )


def add_messages_to_vectordb(conversation_id: str, messages: List[Dict]) -> int:
    collection = get_or_create_collection(conversation_id)
    total = len(messages)

    documents, ids, metadatas = [], [], []
    for i, msg in enumerate(messages):
        documents.append(msg["content"])
        ids.append(f"msg_{i}")
        metadatas.append({
            "sender": msg["sender"],
            "timestamp": str(msg["timestamp"]),
            "index": i,
            "prev_msg": messages[i - 1]["content"][:200] if i > 0 else "",
            "prev_sender": messages[i - 1]["sender"] if i > 0 else "",
            "next_msg": messages[i + 1]["content"][:200] if i < total - 1 else "",
        })

    BATCH_SIZE = 100
    for start in range(0, len(documents), BATCH_SIZE):
        end = min(start + BATCH_SIZE, len(documents))
        collection.add(
            documents=documents[start:end],
            ids=ids[start:end],
            metadatas=metadatas[start:end],
        )

    return len(documents)


def search_similar(query: str, conversation_id: str, persona_name: str, n_results: int = 8) -> List[Dict]:
    collection = get_or_create_collection(conversation_id)
    try:
        results = collection.query(
            query_texts=[query],
            n_results=min(n_results * 3, 30),
            where={"sender": persona_name},
            include=["documents", "metadatas", "distances"],
        )
    except Exception as e:
        print(f"[ChromaDB] Search error: {e}")
        return []

    chunks = []
    if not results["documents"] or not results["documents"][0]:
        return chunks

    for doc, meta, dist in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
        context_parts = []
        if meta.get("prev_msg"):
            context_parts.append(f"{meta['prev_sender']}: {meta['prev_msg']}")
        context_parts.append(f"{persona_name}: {doc}")
        chunks.append({"context": "\n".join(context_parts), "response": doc, "similarity": round(1 - dist, 4)})

    chunks.sort(key=lambda x: x["similarity"], reverse=True)
    return chunks[:n_results]


def delete_conversation_index(conversation_id: str) -> bool:
    client = get_client()
    try:
        client.delete_collection(_collection_name(conversation_id))
        return True
    except Exception:
        return False
