import json
import threading
import webbrowser
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from nlp_engine import HybridNLPEngine
from web_fallback import HAS_DDGS

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="FAQ Chatbot — 4-Tier Hybrid NLP & RAG Studio", version="3.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

engine = HybridNLPEngine()


class ChatRequest(BaseModel):
    query: str
    category: str = "All"
    history: list[dict] = []
    allow_general: bool = True
    use_llm: bool = True


class AnalyzeRequest(BaseModel):
    query: str
    category: str = "All"


class AddFaqRequest(BaseModel):
    question: str
    answer: str
    category: str = "Custom"
    tags: list[str] = []


@app.get("/")
def serve_home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status")
def api_status():
    brain = engine.brain.detect(force=True)
    return {
        "total_entries": len(engine.faqs),
        "total_docs": len(engine.docs_meta),
        "nlp_backend": engine.backend_summary(),
        "semantic_enabled": engine.semantic_enabled,
        "web_enabled": HAS_DDGS,
        "llm_available": brain["available"],
        "llm_provider": brain["provider"],
        "llm_model": brain["model"],
    }


@app.get("/api/faqs")
def api_list_faqs():
    brain = engine.brain.detect()
    return {
        "faqs": engine.faqs,
        "docs": engine.docs_meta,
        "total": len(engine.faqs),
        "nlp_backend": engine.backend_summary(),
        "semantic_enabled": engine.semantic_enabled,
        "web_enabled": HAS_DDGS,
        "llm_available": brain["available"],
        "llm_provider": brain["provider"],
        "llm_model": brain["model"],
    }


@app.post("/api/faqs")
def api_add_faq(req: AddFaqRequest):
    if not req.question.strip() or not req.answer.strip():
        raise HTTPException(status_code=400, detail="Both question and answer are required.")
    created = engine.add_faq(req.question, req.answer, req.category, req.tags)
    return {"faq": created, "total": len(engine.faqs)}


@app.delete("/api/faqs/{faq_id}")
def api_delete_faq(faq_id: str):
    if not engine.delete_faq(faq_id):
        raise HTTPException(status_code=404, detail="FAQ not found.")
    return {"deleted": faq_id, "total": len(engine.faqs)}


@app.post("/api/faqs/import")
async def api_import_faqs(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, list):
            raise ValueError("JSON root must be an array of {question, answer, category} objects.")
    except Exception as err:
        raise HTTPException(status_code=400, detail=f"Invalid JSON file: {err}")

    count = engine.import_faqs(parsed)
    return {"imported": count, "total": len(engine.faqs)}


@app.post("/api/docs/upload")
async def api_upload_doc(file: UploadFile = File(...)):
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        doc = engine.ingest_document(file.filename or "notes.txt", raw)
        return {"ok": True, "doc": doc, "total": len(engine.faqs)}
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.delete("/api/docs/{doc_id}")
def api_delete_doc(doc_id: str):
    if not engine.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": doc_id, "total": len(engine.faqs)}


@app.post("/api/chat")
def api_chat(req: ChatRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Please enter a question.")
    return engine.answer_query(
        query=req.query,
        category=req.category,
        history=req.history,
        allow_general=req.allow_general,
        use_llm=req.use_llm,
    )


@app.post("/api/analyze")
def api_analyze(req: AnalyzeRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Enter a sentence to inspect.")
    return engine.analyze_query(req.query, category=req.category)


if __name__ == "__main__":
    print("\n  FAQ Chatbot Studio running at -> http://127.0.0.1:8000\n")
    threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:8000")).start()
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)