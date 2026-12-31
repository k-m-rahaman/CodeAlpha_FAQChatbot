# FAQ Chatbot — 4-Tier Hybrid NLP & Local RAG Assistant

> **Instant answers, explained clearly.**  
> 4-tier Hybrid NLP + RAG assistant combining deterministic rule logic, FastEmbed semantic search, PDF ingestion, live web knowledge, and local LLM reasoning — built as **Task 2** of the **CodeAlpha Artificial Intelligence Internship**.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)
![NLP](https://img.shields.io/badge/NLP-NLTK%20%7C%20BM25%20%7C%20FastEmbed-0F766E?style=flat-square)
![Local LLM](https://img.shields.io/badge/Ollama-Llama%203.2-111827?style=flat-square)

---

## Overview

Instead of relying on brittle keyword matching, this **FAQ Chatbot** implements a transparent **4-tier reasoning cascade** running 100% locally with zero paid API keys. Every response exposes live retrieval scores, matched tokens, and pipeline telemetry so users can verify *how* and *why* an answer was generated.

---

## 4-Tier Reasoning Architecture

| Tier | Engine | What It Handles |
| :--- | :--- | :--- |
| **Tier 1** | **Deterministic Rule & Logic Solver** | Solves policy math accurately (e.g., attendance eligibility like `20/30 = 66.7%` vs. 75% exam policy & 65% medical floor, calculating exact classes needed, plus return-policy checks). |
| **Tier 2** | **Hybrid Retrieval + Document RAG** | Searches built-in FAQs and uploaded `.PDF` / `.TXT` / `.MD` files (split into overlapping chunks) by fusing **NLTK** preprocessing (tokenization, stopword removal, lemmatization, WordNet synonyms) with **FastEmbed ONNX** semantic vectors (`bge-small-en-v1.5`), **Okapi BM25**, word **TF-IDF**, and character **TF-IDF** (for typo tolerance). |
| **Tier 3** | **Zero-Key Live Web & Wikipedia Fallback** | Automatically retrieves live external context when a question falls outside the local knowledge base. |
| **Tier 4** | **Local LLM Synthesis (Ollama)** | Pipes retrieved context and multi-turn conversation memory into local **Llama 3.2** via Ollama for grounded, natural-language RAG answers. |

---

## Key Features

- **Live Match Inspector:** Displays real-time **Semantic**, **BM25**, and **TF-IDF** confidence scores, primary source attribution, matched NLP tokens, and related questions beside every reply.
- **Interactive NLP Lab:** Dedicated tab to inspect tokenization, lemmatization, synonym expansion, and ranked candidate scores step by step.
- **One-Click `+ Teach KB`:** Permanently saves newly generated answers back into the Knowledge Base and dynamically re-indexes the retrieval engine on the fly.
- **Category Filtering & Document Upload:** Filter across **All**, **SaaS**, **Campus**, **Billing**, and **Docs**, or upload custom documents to query immediately.
- **Unified Minimalist UI:** Built with custom HTML, CSS, and JavaScript featuring starter prompt chips, voice input, `Ctrl + K` command search, recent question history, and Light/Dark themes.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python, FastAPI, Uvicorn |
| **NLP & Retrieval** | NLTK (WordNet), FastEmbed ONNX (`bge-small-en-v1.5`), Okapi BM25, Scikit-learn TF-IDF (Word & Char), `pypdf` |
| **Local LLM & Web** | Ollama (`llama3.2`), Zero-key Wikipedia & Live Web Search |
| **Frontend** | Vanilla HTML5, CSS3, JavaScript |

---

## Getting Started

### 1. Prerequisites
Install [Ollama](https://ollama.com/) and pull the local model:
```bash
ollama pull llama3.2
```

### 2. Clone the repository
```bash
git clone [https://github.com/k-m-rahaman/CodeAlpha_FAQChatbot.git](https://github.com/k-m-rahaman/CodeAlpha_FAQChatbot.git)
cd CodeAlpha_FAQChatbot
```

### 3. Set up a virtual environment & install dependencies
```bash
python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 4. Run the application
```bash
python app.py
```
*(Or run on a dedicated port: `python -m uvicorn app:app --host 127.0.0.1 --port 8002`)*

Open **`http://127.0.0.1:8002`** (or `:8000` if using default `app.py` settings) in your browser.

---

## Author

**Kazi Mustafijur Rahaman**  
GitHub: [@k-m-rahaman](https://github.com/k-m-rahaman)  
Built for the **CodeAlpha Artificial Intelligence Internship** (Task 2).