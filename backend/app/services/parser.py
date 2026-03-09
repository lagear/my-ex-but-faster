"""
Parser for WhatsApp .txt exports and iMessage .csv exports.
Both produce the same normalized message format:
  { timestamp: datetime, sender: str, content: str, source: str }
"""
import re
import csv
import io
from datetime import datetime
from typing import List, Dict, Optional

PATTERNS = [
    r'^\[(\d{1,2}/\d{1,2}/\d{2,4}),\s*(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\]\s*([^:]+):\s*(.*)',
    r'^(\d{1,2}/\d{1,2}/\d{2,4}),\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\s*[-–]\s*([^:]+):\s*(.*)',
    r'^(\d{1,2}/\d{1,2}/\d{2,4})\s+(\d{1,2}:\d{2}(?:\s*[APap][Mm])?)\s*[-–]\s*([^:]+):\s*(.*)',
]

SYSTEM_MESSAGES = [
    "Messages and calls are end-to-end encrypted",
    "end-to-end encrypted",
    "<Media omitted>",
    "<Multimedia omitido>",
    "image omitted", "audio omitted", "video omitted",
    "sticker omitted", "document omitted",
    "This message was deleted",
    "Este mensaje fue eliminado",
    "You deleted this message",
    "null", "GIF omitted", "Contact card omitted",
    "Your security code with",
    "attached:"
]


def _is_system_message(content: str) -> bool:
    content_lower = content.lower().strip()
    return any(sys_msg.lower() in content_lower for sys_msg in SYSTEM_MESSAGES)


def _parse_timestamp(date_str: str, time_str: str) -> Optional[datetime]:
    date_str, time_str = date_str.strip(), time_str.strip()
    date_formats = ["%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y", "%m/%d/%y"]
    time_formats = ["%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p", "%I:%M:%S%p", "%I:%M%p"]
    for d_fmt in date_formats:
        for t_fmt in time_formats:
            try:
                return datetime.strptime(f"{date_str} {time_str}", f"{d_fmt} {t_fmt}")
            except ValueError:
                continue
    return None


def _parse_csv_date(date_str: str) -> Optional[datetime]:
    formats = [
        "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S%z",
        "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %I:%M:%S %p", "%m/%d/%y %H:%M:%S",
        "%Y-%m-%d", "%m/%d/%Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
    return None


def parse_imessage_csv(text: str) -> List[Dict]:
    messages = []
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        normalized = {k.strip().lower(): v.strip() for k, v in row.items()}
        date_str = normalized.get("date", "")
        sender   = normalized.get("sender", "").strip()
        content  = normalized.get("message", "").strip()
        if not sender or not content or _is_system_message(content):
            continue
        messages.append({
            "timestamp": _parse_csv_date(date_str) or datetime.now(),
            "sender":    sender,
            "content":   content,
            "source":    "imessage",
        })
    return messages


def parse_whatsapp_chat(text: str) -> List[Dict]:
    messages = []
    lines = text.split('\n')
    current_message: Optional[Dict] = None

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        matched = False
        for pattern in PATTERNS:
            match = re.match(pattern, line)
            if match:
                if current_message and not _is_system_message(current_message["content"]):
                    messages.append(current_message)
                date_str, time_str, sender, content = match.groups()
                sender, content = sender.strip(), content.strip()
                if _is_system_message(content):
                    current_message = None
                    matched = True
                    break
                current_message = {
                    "timestamp": _parse_timestamp(date_str, time_str) or datetime.now(),
                    "sender": sender,
                    "content": content,
                }
                matched = True
                break
        if not matched and current_message:
            current_message["content"] += "\n" + line

    if current_message and not _is_system_message(current_message["content"]):
        messages.append(current_message)

    for m in messages:
        m.setdefault("source", "whatsapp")
    return messages


def parse_any(text: str, filename: str) -> List[Dict]:
    if filename.lower().endswith(".csv"):
        return parse_imessage_csv(text)
    return parse_whatsapp_chat(text)


def merge_and_sort(messages_a: List[Dict], messages_b: List[Dict]) -> List[Dict]:
    seen = set()
    merged = []
    for m in messages_a + messages_b:
        key = (m["sender"], m["content"], str(m["timestamp"]))
        if key not in seen:
            seen.add(key)
            merged.append(m)
    merged.sort(key=lambda m: m["timestamp"])
    return merged


def filter_persona_messages(messages: List[Dict], prefix: str = "+591") -> List[Dict]:
    return [m for m in messages if m["sender"].startswith(prefix)]


def detect_participants(messages: List[Dict]) -> List[str]:
    seen: List[str] = []
    for m in messages:
        if m["sender"] not in seen:
            seen.append(m["sender"])
    for i, name in enumerate(seen):
        if name.startswith("+591"):
            seen.insert(0, seen.pop(i))
            break
    return seen
