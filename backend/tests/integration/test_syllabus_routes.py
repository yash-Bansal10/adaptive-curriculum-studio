from io import BytesIO

from httpx import AsyncClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


def _build_sample_pdf(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
    )
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


async def _register_and_get_headers(client: AsyncClient, email: str) -> dict[str, str]:
    res = await client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Tester",
            "password": "StrongPassword123",
            "role": "student",
        },
    )
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_ingest_topic_json_and_search_chunks(client: AsyncClient) -> None:
    headers = await _register_and_get_headers(client, "rag1@kiet.edu")
    ingest = await client.post(
        "/api/syllabus/ingest",
        headers=headers,
        json={
            "title": "Operating Systems",
            "topic_text": (
                "Process scheduling algorithms include FCFS, Round Robin, and SJF. "
                "Virtual memory uses paging, page tables, and TLB caching."
            ),
        },
    )
    assert ingest.status_code == 201
    syl = ingest.json()
    assert syl["chunk_count"] >= 1

    hits_res = await client.get(
        f"/api/syllabus/{syl['id']}/chunks",
        params={"q": "paging TLB virtual memory", "top_k": 2},
        headers=headers,
    )
    assert hits_res.status_code == 200
    hits = hits_res.json()
    assert len(hits) >= 1
    assert "TLB" in hits[0]["text"]


async def test_ingest_pdf_and_learner_crud(client: AsyncClient) -> None:
    headers = await _register_and_get_headers(client, "rag2@kiet.edu")
    pdf_bytes = _build_sample_pdf("Recursion solves problems via base cases and recursive calls.")
    ingest = await client.post(
        "/api/syllabus/ingest",
        headers=headers,
        files={"file": ("dsa.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Data Structures"},
    )
    assert ingest.status_code == 201
    syl_id = ingest.json()["id"]

    learner_res = await client.post(
        "/api/learners",
        headers=headers,
        json={"syllabus_id": syl_id, "diagnostic_score": 0.67, "learning_pace": "moderate"},
    )
    assert learner_res.status_code == 201
    learner_id = learner_res.json()["id"]

    fetched = await client.get(f"/api/learners/{learner_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["diagnostic_score"] == 0.67


async def test_syllabus_rejects_unauthenticated_and_empty_pdf(client: AsyncClient) -> None:
    unauth = await client.post(
        "/api/syllabus/ingest",
        json={"title": "No Auth", "topic_text": "Some topic text here"},
    )
    assert unauth.status_code == 401

    headers = await _register_and_get_headers(client, "rag3@kiet.edu")
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = BytesIO()
    writer.write(buf)

    blank_res = await client.post(
        "/api/syllabus/ingest",
        headers=headers,
        files={"file": ("blank.pdf", buf.getvalue(), "application/pdf")},
    )
    assert blank_res.status_code == 422
    assert blank_res.json()["error"]["code"] == "PDF_EXTRACTION_EMPTY"


async def test_rechunk_syllabus_updates_chunk_count_and_adds_contextual_headers(
    client: AsyncClient,
) -> None:
    headers = await _register_and_get_headers(client, "rechunk@kiet.edu")
    long_topic = (
        "UNIT I NETWORK BASICS: TCP and UDP protocols handle reliable transport and framing. "
        * 12
    )
    ingest = await client.post(
        "/api/syllabus/ingest",
        headers=headers,
        json={"title": "Computer Networks", "topic_text": long_topic},
    )
    assert ingest.status_code == 201
    syl_id = ingest.json()["id"]
    initial_count = ingest.json()["chunk_count"]

    bad_rechunk = await client.post(
        f"/api/syllabus/{syl_id}/rechunk",
        headers=headers,
        json={"chunk_size": 300, "overlap": 350},
    )
    assert bad_rechunk.status_code == 422

    rechunk = await client.post(
        f"/api/syllabus/{syl_id}/rechunk",
        headers=headers,
        json={"chunk_size": 300, "overlap": 60},
    )
    assert rechunk.status_code == 200
    rechunk_body = rechunk.json()
    assert rechunk_body["id"] == syl_id
    assert rechunk_body["chunk_count"] > initial_count

    chunks_res = await client.get(
        f"/api/syllabus/{syl_id}/chunks",
        headers=headers,
        params={"q": "TCP reliable transport", "top_k": 3, "strategy": "contextual_bm25"},
    )
    assert chunks_res.status_code == 200
    hits = chunks_res.json()
    assert len(hits) >= 1
    assert hits[0]["text"].startswith("[Course: Computer Networks |")

    # Querying course/unit metadata works under contextual_bm25 & hybrid, not raw_bm25
    ctx_only = await client.get(
        f"/api/syllabus/{syl_id}/chunks",
        headers=headers,
        params={"q": "Computer Networks", "top_k": 3, "strategy": "contextual_bm25"},
    )
    raw_only = await client.get(
        f"/api/syllabus/{syl_id}/chunks",
        headers=headers,
        params={"q": "Computer Networks", "top_k": 3, "strategy": "raw_bm25"},
    )
    hybrid_res = await client.get(
        f"/api/syllabus/{syl_id}/chunks",
        headers=headers,
        params={"q": "TCP reliable transport", "top_k": 3, "strategy": "hybrid"},
    )
    all_chunks = await client.get(
        f"/api/syllabus/{syl_id}/chunks/all",
        headers=headers,
    )
    assert ctx_only.status_code == 200 and len(ctx_only.json()) >= 1
    assert raw_only.status_code == 200 and raw_only.json() == []
    assert hybrid_res.status_code == 200 and len(hybrid_res.json()) >= 1
    assert all_chunks.status_code == 200
    assert len(all_chunks.json()) == rechunk_body["chunk_count"]
