# Klara — Advanced NLP FAQ Studio

**CodeAlpha Artificial Intelligence Internship — Task 2**

Klara is a local, zero-API-key NLP FAQ chatbot built with **Python**, **FastAPI**, **NLTK**, and **scikit-learn**. It combines text preprocessing, automatic spell correction, WordNet synonym expansion, and a hybrid **TF-IDF Cosine + BM25Okapi** retrieval engine inside a responsive web workspace.

## Features

- **NLTK Preprocessing & Spell Correction:** Cleans text, tokenizes with `word_tokenize`, filters stopwords, lemmatizes via `WordNetLemmatizer`, and auto-corrects typos against the indexed FAQ vocabulary.
- **WordNet & Domain Synonym Expansion:** Expands query lemmas so natural phrasing (e.g., *"money back"* → *"refund"*) matches accurately.
- **Hybrid Ensemble Retrieval:** Combines Word TF-IDF Cosine Similarity, BM25Okapi probabilistic ranking, and typo-resilient Character N-Gram Cosine Similarity—with live algorithm switching (`Ensemble`, `TF-IDF`, `BM25`) and a configurable confidence threshold slider.
- **Live Match Inspector:** Displays real-time confidence scores, 3-signal breakdowns (`Cosine`, `BM25`, `Fuzzy`), matched tokens/synonyms, clickable runner-up questions, and recent query history.
- **Dynamic Knowledge Base:** Add Q&As manually, import `.json`, `.csv`, `.txt`, or `.md` files, or export the knowledge base—re-indexing the NLP matrices live without restarting.
- **NLP Pipeline Lab & Analytics:** Visually inspect every preprocessing stage and Top-5 rankings, track match rate and user satisfaction, and convert unanswered or flagged **Knowledge Gaps** into new FAQs in one click.
- **Voice, Read-Aloud & Productivity:** Includes browser voice input, text-to-speech playback, saved answers, Markdown chat transcript export, `Ctrl+K` quick search, and Light/Dark themes.

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, NLTK, scikit-learn
- **Frontend:** HTML5, CSS3, ES6 JavaScript, Web Speech API

## Run Locally

```bash
git clone [https://github.com/k-m-rahaman/CodeAlpha_FAQChatbot.git](https://github.com/k-m-rahaman/CodeAlpha_FAQChatbot.git)
cd CodeAlpha_FAQChatbot
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:8000` in your browser.