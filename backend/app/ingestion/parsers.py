import csv
import io
import json
from dataclasses import dataclass, field
from typing import Any

from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass
class ParsedChunk:
    text: str
    source_location: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ParsedDocument:
    file_type: str
    chunks: list[ParsedChunk]
    metadata: dict[str, Any] = field(default_factory=dict)


def _parse_chatgpt_export(data: list[dict[str, Any]]) -> ParsedDocument:
    chunks: list[ParsedChunk] = []
    for conv in data:
        title = conv.get("title") or "Untitled Conversation"
        create_time = conv.get("create_time")
        mapping = conv.get("mapping", {})
        messages: list[str] = []
        for node in mapping.values():
            msg = node.get("message")
            if not msg:
                continue
            role = msg.get("author", {}).get("role", "unknown")
            parts = msg.get("content", {}).get("parts", [])
            text_parts = [str(p) for p in parts if isinstance(p, str) and p.strip()]
            if text_parts:
                messages.append(f"[{role}] " + " ".join(text_parts))
        if messages:
            chunks.append(
                ParsedChunk(
                    text="\n".join(messages),
                    source_location=f"conversation:{title}",
                    metadata={"title": title, "create_time": create_time, "message_count": len(messages)},
                )
            )
    return ParsedDocument(file_type="chatgpt_export", chunks=chunks, metadata={"conversation_count": len(chunks)})


def parse_file_bytes(filename: str, content: bytes) -> ParsedDocument:
    """Identify file type by extension/structure and extract normalized text chunks."""
    lower = filename.lower()

    if lower.endswith(".txt") or lower.endswith(".md"):
        text = content.decode("utf-8", errors="replace")
        return ParsedDocument(
            file_type="markdown" if lower.endswith(".md") else "txt",
            chunks=[ParsedChunk(text=text, source_location="document:full")] if text.strip() else [],
        )

    if lower.endswith(".csv"):
        text = content.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        chunks = [
            ParsedChunk(
                text="; ".join(f"{k}: {v}" for k, v in row.items() if v),
                source_location=f"row:{idx + 1}",
                metadata={"row": idx + 1},
            )
            for idx, row in enumerate(reader)
        ]
        return ParsedDocument(file_type="csv", chunks=chunks, metadata={"row_count": len(chunks)})

    if lower.endswith(".jsonl"):
        text = content.decode("utf-8", errors="replace")
        chunks = []
        for idx, line in enumerate(text.splitlines()):
            if line.strip():
                obj = json.loads(line)
                chunks.append(ParsedChunk(text=json.dumps(obj), source_location=f"line:{idx + 1}"))
        return ParsedDocument(file_type="jsonl", chunks=chunks)

    if lower.endswith(".json"):
        data = json.loads(content.decode("utf-8", errors="replace"))
        if isinstance(data, list) and data and isinstance(data[0], dict) and "mapping" in data[0]:
            return _parse_chatgpt_export(data)
        return ParsedDocument(
            file_type="json",
            chunks=[ParsedChunk(text=json.dumps(data), source_location="json:root")],
        )

    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        chunks = []
        for idx, page in enumerate(reader.pages):
            page_text = (page.extract_text() or "").strip()
            if page_text:
                chunks.append(ParsedChunk(text=page_text, source_location=f"page:{idx + 1}"))
        return ParsedDocument(file_type="pdf", chunks=chunks, metadata={"page_count": len(reader.pages)})

    if lower.endswith(".docx"):
        doc = DocxDocument(io.BytesIO(content))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        chunks = [
            ParsedChunk(text=p, source_location=f"paragraph:{idx + 1}")
            for idx, p in enumerate(paragraphs)
        ]
        return ParsedDocument(file_type="docx", chunks=chunks, metadata={"paragraph_count": len(paragraphs)})

    raise ValueError(f"Unsupported file format: {filename}")
