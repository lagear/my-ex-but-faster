"""
LLM service: Ollama integration for generating persona-simulated responses.
RAG architecture: ChromaDB chunks → prompt → Ollama → response.
"""
import httpx
import os
from pathlib import Path
from typing import List, Dict

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "llama3.1")
RAG_TOP_K       = int(os.getenv("RAG_TOP_K", "20"))

_PROMPT_FILE = Path(__file__).resolve().parents[3] / "prompt.txt"

def _load_prompt_template() -> str:
    try:
        return _PROMPT_FILE.read_text(encoding="utf-8")
    except FileNotFoundError:
        return (
            "You are {persona_name}. Reply using their exact style.\n\n"
            "SAMPLE MESSAGES:\n{examples_text}\n\nReply to:"
        )


def _build_system_prompt(persona_name: str, relevant_chunks: List[Dict]) -> str:
    if relevant_chunks:
        examples = [f"[{i}]\n{chunk['context']}" for i, chunk in enumerate(relevant_chunks[:RAG_TOP_K], 1)]
        examples_text = "\n\n".join(examples)
    else:
        examples_text = "(No examples found)"
    template = _load_prompt_template()
    return template.replace("{persona_name}", persona_name).replace("{examples_text}", examples_text)


async def generate_response(user_message: str, persona_name: str, relevant_chunks: List[Dict]) -> str:
    system_prompt = _build_system_prompt(persona_name, relevant_chunks)
    payload = {
        "model": OLLAMA_MODEL,
        "system": system_prompt,
        "prompt": user_message,
        "stream": False,
        "options": {
            "temperature": 0.85,
            "top_p": 0.92,
            "top_k": 40,
            "num_predict": 256,
            "repeat_penalty": 1.1,
        },
    }
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload)
            response.raise_for_status()
            raw = response.json().get("response", "").strip()
            return _clean_response(raw, persona_name)
    except httpx.ConnectError:
        raise RuntimeError(f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. Run: ollama serve")
    except httpx.TimeoutException:
        raise RuntimeError("Ollama timed out. Try a lighter model.")
    except Exception as e:
        raise RuntimeError(f"Error generating response: {str(e)}")


def _clean_response(text: str, persona_name: str) -> str:
    for prefix in [f"{persona_name}:", "AI:", "Assistant:", "Respuesta:"]:
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
    return text


async def list_ollama_models() -> List[str]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            res.raise_for_status()
            return [m["name"] for m in res.json().get("models", [])]
    except Exception:
        return []
