# FAQ Chatbot — 4-Tier Hybrid NLP, Live Web & Local RAG Studio

**CodeAlpha Artificial Intelligence Internship — Task 2**

A locally-runnable AI knowledge assistant built with **Python**, **FastAPI**, **NLTK**, **scikit-learn**, **FastEmbed (ONNX)**, **pypdf**, **DDGS**, and optional **Ollama** reasoning. It combines rule-based reasoning, semantic + lexical retrieval, live web/Wikipedia fallback, and local RAG synthesis so every question receives a clear, grounded answer.

## 4-Tier Answer Cascade
1. **Deterministic Logic & Rule Solver:** Evaluates attendance eligibility (75% rule + 65% medical floor + exact classes needed), 10-day return-window checks, arithmetic, percentages, unit conversions, and live time/date.
2. **4-Signal Hybrid Knowledge Base:** Fuses **FastEmbed (`BAAI/bge-small-en-v1.5`)** semantic vectors with **BM25**, **word/character TF-IDF**, and **NLTK + WordNet** synonyms across built-in FAQs and uploaded `.pdf`/`.txt`/`.md` files.
3. **Live Wikipedia + Web Fallback (`ddgs`):** Automatically retrieves factual summaries and web citations for topics outside the local Knowledge Base with zero API keys.
4. **Local LLM Reasoning (Ollama / Optional Cloud):** Auto-detects Ollama on `localhost:11434` (or optional `GROQ_API_KEY` / `GEMINI_API_KEY`) for multi-turn RAG synthesis and open-ended reasoning, with one-click **"+ Teach KB"** learning.

## Run Locally
```bash
git clone [https://github.com/k-m-rahaman/CodeAlpha_FAQChatbot.git](https://github.com/k-m-rahaman/CodeAlpha_FAQChatbot.git)
cd CodeAlpha_FAQChatbot
python -m venv .venv
.venv\Scripts\activate
python -m pip install -U -r requirements.txt
python app.py