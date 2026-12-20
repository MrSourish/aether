import io
import json

import pytest
from docx import Document as DocxDocument
from httpx import AsyncClient


async def _auth_headers(client: AsyncClient) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "imp@aether.dev", "password": "strong-password-123", "full_name": "Import Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "imp@aether.dev", "password": "strong-password-123"},
    )
    return {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}


def _make_docx_bytes(text: str) -> bytes:
    doc = DocxDocument()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_import_txt_csv_chatgpt_and_docx(client: AsyncClient) -> None:
    headers = await _auth_headers(client)

    # 1. TXT
    txt_res = await client.post(
        "/api/v1/imports/upload",
        headers=headers,
        files={"file": ("notes.txt", b"I prefer quiet mornings for writing code.", "text/plain")},
    )
    assert txt_res.status_code == 201
    assert txt_res.json()["data"]["status"] == "completed"
    assert txt_res.json()["data"]["source_type"] == "txt"

    # 2. CSV
    csv_bytes = b"topic,note\nwork,I enjoy building modular systems.\n"
    csv_res = await client.post(
        "/api/v1/imports/upload",
        headers=headers,
        files={"file": ("prefs.csv", csv_bytes, "text/csv")},
    )
    assert csv_res.status_code == 201
    assert csv_res.json()["data"]["source_type"] == "csv"

    # 3. ChatGPT Export JSON
    chatgpt_payload = [
        {
            "title": "Architecture Chat",
            "create_time": 1700000000,
            "mapping": {
                "n1": {
                    "message": {
                        "author": {"role": "user"},
                        "content": {"parts": ["I plan to build AETHER with PostgreSQL."]},
                    }
                }
            },
        }
    ]
    cgpt_res = await client.post(
        "/api/v1/imports/upload",
        headers=headers,
        files={"file": ("conversations.json", json.dumps(chatgpt_payload).encode(), "application/json")},
    )
    assert cgpt_res.status_code == 201
    assert cgpt_res.json()["data"]["source_type"] == "chatgpt_export"

    # 4. DOCX
    docx_bytes = _make_docx_bytes("My goal is to export portable personal intelligence.")
    docx_res = await client.post(
        "/api/v1/imports/upload",
        headers=headers,
        files={"file": ("goals.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert docx_res.status_code == 201
    assert docx_res.json()["data"]["source_type"] == "docx"

    # 5. Jobs list
    jobs_res = await client.get("/api/v1/imports/jobs", headers=headers)
    assert jobs_res.status_code == 200
    assert len(jobs_res.json()["data"]) == 4
