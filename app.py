import json
import threading
import webbrowser
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from nlp_engine import FAQNLPEngine

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Klara — Advanced NLP FAQ Studio")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

engine = FAQNLPEngine()


class ChatRequest(BaseModel):
    query: str
    category: str = "All"
    algorithm: str = "ensemble"
    threshold: float = 0.18
    last_category: str = ""
    last_tags: list[str] = []


class FeedbackRequest(BaseModel):
    faq_id: str | None = None
    query: str = ""
    helpful: bool = True


class NewFAQRequest(BaseModel):
    question: str
    answer: str
    category: str = "SaaS"
    tags: list[str] = []


@app.get("/")
def serve_home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/faqs")
def list_faqs():
    categories = sorted({f["category"] for f in engine.faqs})
    return {
        "faqs": engine.faqs,
        "categories": categories,
        "total": len(engine.faqs),
        "vocab_size": len(engine.vocab),
        "nlp_backend": engine.preprocess("hello")["backend"],
    }


@app.get("/api/faqs/export")
def export_faqs():
    payload = json.dumps(engine.faqs, ensure_ascii=False, indent=2)
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=klara_knowledge_base.json"},
    )


@app.post("/api/chat")
def api_chat(req: ChatRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    try:
        return engine.analyze_and_match(
            query=req.query,
            category=req.category,
            algorithm=req.algorithm,
            threshold=req.threshold,
            top_k=5,
            last_category=req.last_category,
            last_tags=req.last_tags,
            record_analytics=True,
        )
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/api/analyze")
def api_analyze(req: ChatRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Enter text to inspect.")
    return engine.analyze_and_match(
        query=req.query,
        category=req.category,
        algorithm=req.algorithm,
        threshold=req.threshold,
        top_k=5,
        record_analytics=False,
    )


@app.post("/api/feedback")
def api_feedback(req: FeedbackRequest):
    return engine.record_feedback(req.faq_id, req.query, req.helpful)


@app.get("/api/analytics")
def api_analytics():
    return engine.get_analytics()


@app.post("/api/faqs")
def api_add_faq(req: NewFAQRequest):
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
        count = engine.import_from_file(file.filename or "upload.json", raw)
        if count == 0:
            raise ValueError("No valid Q&A pairs found in file.")
        return {"imported": count, "total": len(engine.faqs)}
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))


if __name__ == "__main__":
    print("\n  Klara Advanced NLP Studio running at -> http://127.0.0.1:8000\n")
    threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:8000")).start()
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)