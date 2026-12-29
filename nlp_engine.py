import csv
import difflib
import io
import json
import math
import re
import time
import uuid
from collections import Counter
from pathlib import Path

import nltk
from nltk.corpus import stopwords, wordnet
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DATA_PATH = Path(__file__).resolve().parent / "faqs_data.json"

FALLBACK_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "shall",
    "should", "can", "could", "may", "might", "must", "i", "me", "my",
    "we", "our", "you", "your", "he", "she", "it", "they", "them", "this",
    "that", "these", "those", "am", "to", "of", "in", "for", "on", "with",
    "at", "by", "from", "up", "about", "into", "over", "after", "and",
    "or", "but", "if", "so", "as", "how", "what", "where", "when", "why",
    "which", "who", "please", "tell", "know", "get", "want", "need",
}

DOMAIN_SYNONYMS = {
    "password": ["passcode", "login", "signin", "credentials", "forgot"],
    "refund": ["money", "return", "reimburse", "cashback", "credit"],
    "fees": ["tuition", "cost", "scholarship", "waiver", "payment"],
    "exam": ["test", "semester", "marks", "grade", "marksheet", "result"],
    "attendance": ["present", "absent", "percentage", "classes", "medical"],
    "wifi": ["internet", "network", "ssid", "connect", "hotspot"],
    "invoice": ["bill", "receipt", "gst", "tax", "statement"],
    "cancel": ["stop", "abort", "revoke", "order"],
    "support": ["agent", "human", "contact", "email", "helpdesk"],
    "2fa": ["otp", "authenticator", "security", "twofactor", "verification"],
    "delete": ["remove", "deactivate", "close", "purge", "erase"],
    "internship": ["noc", "placement", "training", "offer", "certificate"],
    "discount": ["coupon", "promo", "voucher", "offer", "code"],
}

INTENTS = [
    {
        "name": "greeting",
        "patterns": {
            "hi", "hello", "hey", "hii", "namaste", "salam",
            "good morning", "good evening", "good afternoon",
        },
        "reply": (
            "Hello! Ask me anything about SaaS accounts, university campus policies, "
            "or billing & orders. I also correct typos and expand synonyms automatically."
        ),
    },
    {
        "name": "gratitude",
        "patterns": {"thanks", "thank you", "thx", "ty", "appreciate", "awesome", "great", "helpful"},
        "reply": (
            "Glad I could help! You can rate any reply to train the feedback tracker, "
            "or open the NLP Lab to inspect the exact BM25 and Cosine scores."
        ),
    },
    {
        "name": "identity",
        "patterns": {"who are you", "what are you", "what can you do", "help me", "help"},
        "reply": (
            "I'm Klara, a hybrid NLP FAQ assistant. I combine NLTK lemmatization, spell correction, "
            "WordNet synonym expansion, TF-IDF cosine similarity, and BM25 ranking locally on your server."
        ),
    },
    {
        "name": "farewell",
        "patterns": {"bye", "goodbye", "see you", "later", "exit", "quit"},
        "reply": "Goodbye! Your saved answers, custom FAQs, and analytics remain ready for next time.",
    },
]


class FAQNLPEngine:
    def __init__(self, data_path: Path = DATA_PATH):
        self.data_path = data_path
        self._init_nltk()
        self.faqs: list[dict] = self._load_faqs()

        # Vectorizers & BM25 stats
        self.word_vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.char_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.word_matrix = None
        self.char_matrix = None
        self.processed_docs: list[dict] = []
        self.vocab: set[str] = set()
        self.idf_map: dict[str, float] = {}
        self.avg_doc_len: float = 1.0

        # Live Feedback & Analytics state
        self.feedback_scores: dict[str, dict] = {}
        self.analytics = {
            "total_queries": 0,
            "matched_queries": 0,
            "confidence_sum": 0.0,
            "helpful_votes": 0,
            "unhelpful_votes": 0,
            "category_hits": Counter(),
            "gaps": [],
        }

        self.rebuild_index()

    def _init_nltk(self):
        self.use_nltk_tokenize = False
        self.use_nltk_lemma = False
        self.use_wordnet = False
        self.stop_words = set(FALLBACK_STOPWORDS)
        self.lemmatizer = None

        resources = [
            ("tokenizers/punkt", "punkt"),
            ("tokenizers/punkt_tab", "punkt_tab"),
            ("corpora/stopwords", "stopwords"),
            ("corpora/wordnet", "wordnet"),
        ]
        for lookup, pkg in resources:
            try:
                nltk.data.find(lookup)
            except LookupError:
                try:
                    nltk.download(pkg, quiet=True)
                except Exception:
                    pass

        try:
            word_tokenize("check tokenizer")
            self.use_nltk_tokenize = True
        except Exception:
            self.use_nltk_tokenize = False

        try:
            self.stop_words = set(stopwords.words("english")) | {"please", "kindly"}
        except Exception:
            self.stop_words = set(FALLBACK_STOPWORDS)

        try:
            lem = WordNetLemmatizer()
            lem.lemmatize("running")
            self.lemmatizer = lem
            self.use_nltk_lemma = True
            wordnet.synsets("refund")
            self.use_wordnet = True
        except Exception:
            self.lemmatizer = None
            self.use_nltk_lemma = False
            self.use_wordnet = False

    def _load_faqs(self) -> list[dict]:
        if self.data_path.exists():
            with open(self.data_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and data:
                    return data
        return []

    def _save_faqs(self):
        try:
            with open(self.data_path, "w", encoding="utf-8") as f:
                json.dump(self.faqs, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @staticmethod
    def _light_stem(word: str) -> str:
        for suffix in ("ing", "ied", "ies", "ed", "es", "s"):
            if len(word) > len(suffix) + 2 and word.endswith(suffix):
                return word[: -len(suffix)]
        return word

    def _lemmatize_word(self, token: str) -> str:
        if self.use_nltk_lemma and self.lemmatizer:
            v = self.lemmatizer.lemmatize(token, pos="v")
            return self.lemmatizer.lemmatize(v, pos="n")
        return self._light_stem(token)

    def _spell_correct(self, tokens: list[str]) -> tuple[list[str], list[dict]]:
        """Auto-correct misspelled tokens against the indexed FAQ vocabulary."""
        if not self.vocab:
            return tokens, []
        corrected = []
        fixes = []
        for tok in tokens:
            if len(tok) <= 3 or tok in self.vocab or tok in self.stop_words or tok.isdigit():
                corrected.append(tok)
                continue
            lemma = self._lemmatize_word(tok)
            if lemma in self.vocab:
                corrected.append(tok)
                continue
            matches = difflib.get_close_matches(tok, self.vocab, n=1, cutoff=0.78)
            if matches and matches[0] != tok:
                corrected.append(matches[0])
                fixes.append({"from": tok, "to": matches[0]})
            else:
                corrected.append(tok)
        return corrected, fixes

    def _expand_synonyms(self, lemmas: list[str]) -> list[str]:
        """Expand lemmas using domain synonyms + NLTK WordNet restricted to FAQ vocabulary."""
        expanded = []
        seen = set(lemmas)

        for lemma in lemmas:
            # 1. Domain synonym lookup (forward & reverse)
            for key, syns in DOMAIN_SYNONYMS.items():
                if lemma == key or lemma in syns:
                    for cand in [key] + syns:
                        if cand not in seen and cand in self.vocab:
                            seen.add(cand)
                            expanded.append(cand)

            # 2. WordNet synonyms filtered strictly to FAQ vocabulary to avoid drift
            if self.use_wordnet and len(lemma) > 2:
                try:
                    for syn in wordnet.synsets(lemma)[:3]:
                        for l in syn.lemmas()[:3]:
                            cand = self._lemmatize_word(l.name().lower().replace("_", ""))
                            if cand.isalpha() and cand not in seen and cand in self.vocab:
                                seen.add(cand)
                                expanded.append(cand)
                except Exception:
                    pass
        return expanded[:8]

    def preprocess(self, text: str, enable_expansion: bool = False) -> dict:
        raw = text.strip()
        cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", raw.lower())
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        if self.use_nltk_tokenize:
            try:
                tokens = [t for t in word_tokenize(cleaned) if t.isalnum()]
            except Exception:
                tokens = re.findall(r"[a-z0-9]+", cleaned)
        else:
            tokens = re.findall(r"[a-z0-9]+", cleaned)

        spell_fixes = []
        working_tokens = tokens
        if enable_expansion:
            working_tokens, spell_fixes = self._spell_correct(tokens)

        filtered = [t for t in working_tokens if t not in self.stop_words and len(t) > 1]
        if not filtered:
            filtered = working_tokens

        lemmas = [self._lemmatize_word(tok) for tok in filtered]
        synonyms = self._expand_synonyms(lemmas) if enable_expansion else []

        combined_lemmas = lemmas + synonyms
        return {
            "raw": raw,
            "cleaned": cleaned,
            "tokens": tokens,
            "spell_fixes": spell_fixes,
            "filtered": filtered,
            "lemmas": lemmas,
            "synonyms": synonyms,
            "normalized_text": " ".join(combined_lemmas) if combined_lemmas else cleaned,
            "backend": (
                "NLTK WordNet + BM25 + TF-IDF"
                if (self.use_nltk_tokenize and self.use_nltk_lemma)
                else "Hybrid BM25 + TF-IDF"
            ),
        }

    def rebuild_index(self):
        self.processed_docs = []
        self.vocab = set()
        word_corpus = []
        char_corpus = []
        df_counter: Counter = Counter()
        total_len = 0

        for faq in self.faqs:
            tags_str = " ".join(faq.get("tags", []))
            combined = f"{faq['question']} {faq['question']} {tags_str} {faq['answer']}"
            prep = self.preprocess(combined, enable_expansion=False)
            q_prep = self.preprocess(f"{faq['question']} {tags_str}", enable_expansion=False)

            doc_terms = prep["lemmas"]
            total_len += len(doc_terms)
            tf_counts = Counter(doc_terms)

            for term in set(doc_terms):
                df_counter[term] += 1
            for tok in prep["tokens"] + prep["lemmas"]:
                if len(tok) > 2:
                    self.vocab.add(tok)

            self.processed_docs.append(
                {
                    "faq": faq,
                    "q_lemmas": set(q_prep["lemmas"]),
                    "doc_lemmas": set(doc_terms),
                    "tf": tf_counts,
                    "doc_len": max(1, len(doc_terms)),
                }
            )
            word_corpus.append(prep["normalized_text"] or faq["question"].lower())
            char_corpus.append(f"{faq['question']} {tags_str}".lower())

        n_docs = len(self.processed_docs)
        self.avg_doc_len = (total_len / n_docs) if n_docs else 1.0
        self.idf_map = {
            term: math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
            for term, df in df_counter.items()
        }

        if word_corpus:
            self.word_matrix = self.word_vectorizer.fit_transform(word_corpus)
            self.char_matrix = self.char_vectorizer.fit_transform(char_corpus)
        else:
            self.word_matrix = None
            self.char_matrix = None

    def _bm25_score(self, query_terms: list[str], doc: dict, k1: float = 1.5, b: float = 0.75) -> float:
        if not query_terms:
            return 0.0
        score = 0.0
        max_possible = 0.0
        dl = doc["doc_len"]
        tf_map = doc["tf"]

        for term in set(query_terms):
            idf = self.idf_map.get(term, 0.0)
            if idf <= 0:
                continue
            max_possible += idf
            freq = tf_map.get(term, 0)
            if freq > 0:
                denom = freq + k1 * (1 - b + b * (dl / self.avg_doc_len))
                score += idf * ((freq * (k1 + 1)) / denom)

        if max_possible <= 0:
            return 0.0
        # Normalize to [0, 1] using soft saturation
        raw_ratio = score / (max_possible * 1.15)
        return min(1.0, raw_ratio)

    def _check_intent(self, cleaned: str) -> dict | None:
        if len(cleaned.split()) > 4:
            return None
        for intent in INTENTS:
            if cleaned in intent["patterns"]:
                return intent
        return None

    def _feedback_boost(self, faq_id: str) -> float:
        fb = self.feedback_scores.get(faq_id)
        if not fb:
            return 0.0
        net = fb["up"] - fb["down"]
        return max(-0.06, min(0.06, net * 0.015))

    def analyze_and_match(
        self,
        query: str,
        category: str = "All",
        algorithm: str = "ensemble",
        threshold: float = 0.18,
        top_k: int = 5,
        last_category: str = "",
        last_tags: list[str] | None = None,
        record_analytics: bool = True,
    ) -> dict:
        start = time.perf_counter()
        prep = self.preprocess(query, enable_expansion=True)

        if not prep["cleaned"]:
            raise ValueError("Please enter a question.")

        intent = self._check_intent(prep["cleaned"])
        query_terms = prep["lemmas"] + prep["synonyms"]
        q_term_set = set(query_terms)

        # Follow-up context hint for short contextual queries (e.g. "how long does it take?")
        is_short_followup = len(prep["tokens"]) <= 5 and bool(last_category)
        last_tag_set = set(last_tags or [])

        rankings = []
        if self.word_matrix is not None and self.faqs:
            q_word_vec = self.word_vectorizer.transform([prep["normalized_text"] or prep["cleaned"]])
            # Use spell-corrected string for char n-gram matching
            corrected_str = " ".join(prep["filtered"]) if prep["spell_fixes"] else prep["cleaned"]
            q_char_vec = self.char_vectorizer.transform([corrected_str or prep["cleaned"]])

            word_sims = cosine_similarity(q_word_vec, self.word_matrix).flatten()
            char_sims = cosine_similarity(q_char_vec, self.char_matrix).flatten()

            for idx, doc in enumerate(self.processed_docs):
                faq = doc["faq"]
                if category != "All" and faq["category"].lower() != category.lower():
                    continue

                w_cos = float(word_sims[idx])
                c_cos = float(char_sims[idx])
                bm25 = self._bm25_score(query_terms, doc)
                overlap = sorted(q_term_set.intersection(doc["q_lemmas"] | doc["doc_lemmas"]))
                overlap_bonus = min(0.12, len(overlap) * 0.035)

                ctx_bonus = 0.0
                if is_short_followup and faq["category"].lower() == last_category.lower():
                    ctx_bonus += 0.03
                    if last_tag_set.intersection(set(faq.get("tags", []))):
                        ctx_bonus += 0.03

                fb_adj = self._feedback_boost(faq["id"])

                if algorithm == "tfidf":
                    final = min(1.0, max(0.0, (0.82 * w_cos) + (0.18 * c_cos) + fb_adj))
                elif algorithm == "bm25":
                    final = min(1.0, max(0.0, bm25 + (0.12 * c_cos) + fb_adj))
                else:
                    # Hybrid Ensemble: Word TF-IDF + BM25 + Typo-Resilient Char Cosine + Overlap
                    final = min(
                        1.0,
                        max(
                            0.0,
                            (0.46 * w_cos) + (0.32 * bm25) + (0.22 * c_cos) + overlap_bonus + ctx_bonus + fb_adj,
                        ),
                    )

                rankings.append(
                    {
                        "id": faq["id"],
                        "category": faq["category"],
                        "question": faq["question"],
                        "answer": faq["answer"],
                        "tags": faq.get("tags", []),
                        "score": round(final, 4),
                        "word_cosine": round(w_cos, 4),
                        "bm25_score": round(bm25, 4),
                        "char_cosine": round(c_cos, 4),
                        "matched_tokens": overlap[:8],
                    }
                )

            rankings.sort(key=lambda r: r["score"], reverse=True)

        top_matches = rankings[:top_k]
        best = top_matches[0] if top_matches else None
        elapsed_ms = max(1, int((time.perf_counter() - start) * 1000))

        algo_labels = {
            "ensemble": "Hybrid Ensemble (TF-IDF + BM25)",
            "tfidf": "TF-IDF Cosine Similarity",
            "bm25": "BM25Okapi Probabilistic",
        }
        algo_name = algo_labels.get(algorithm, algo_labels["ensemble"])

        if intent and (not best or best["score"] < 0.36):
            result = {
                "matched": True,
                "match_type": f"Intent · {intent['name'].title()}",
                "answer": intent["reply"],
                "matched_question": None,
                "matched_id": None,
                "category": "Assistant",
                "tags": [],
                "confidence": 1.0,
                "matched_tokens": prep["lemmas"],
                "suggestions": [m["question"] for m in top_matches[:3]],
                "rankings": top_matches,
                "pipeline": prep,
                "latency_ms": elapsed_ms,
                "algorithm": algo_name,
            }
        elif best and best["score"] >= threshold:
            result = {
                "matched": True,
                "match_type": algo_name,
                "answer": best["answer"],
                "matched_question": best["question"],
                "matched_id": best["id"],
                "category": best["category"],
                "tags": best.get("tags", []),
                "confidence": best["score"],
                "matched_tokens": best["matched_tokens"] or prep["lemmas"][:5],
                "suggestions": [m["question"] for m in top_matches[1:4]],
                "rankings": top_matches,
                "pipeline": prep,
                "latency_ms": elapsed_ms,
                "algorithm": algo_name,
            }
        else:
            result = {
                "matched": False,
                "match_type": "Below Confidence Threshold",
                "answer": (
                    "No FAQ crossed the current confidence threshold. Try lowering the threshold, "
                    "picking a suggested question on the right, or converting this gap into a new FAQ under Analytics."
                ),
                "matched_question": None,
                "matched_id": None,
                "category": "Unmatched",
                "tags": [],
                "confidence": best["score"] if best else 0.0,
                "matched_tokens": prep["lemmas"],
                "suggestions": [m["question"] for m in top_matches[:3]],
                "rankings": top_matches,
                "pipeline": prep,
                "latency_ms": elapsed_ms,
                "algorithm": algo_name,
            }

        if record_analytics:
            self._record_query_metrics(query, result)

        return result

    def _record_query_metrics(self, query: str, result: dict):
        self.analytics["total_queries"] += 1
        self.analytics["confidence_sum"] += float(result.get("confidence", 0.0))
        if result["matched"]:
            self.analytics["matched_queries"] += 1
            self.analytics["category_hits"][result["category"]] += 1
        else:
            # Track unique unanswered queries as Knowledge Gaps
            existing = [g["query"].lower() for g in self.analytics["gaps"]]
            if query.strip().lower() not in existing:
                self.analytics["gaps"].insert(
                    0,
                    {
                        "query": query.strip(),
                        "best_score": round(float(result.get("confidence", 0.0)) * 100),
                        "timestamp": time.strftime("%H:%M"),
                    },
                )
                self.analytics["gaps"] = self.analytics["gaps"][:12]

    def record_feedback(self, faq_id: str | None, query: str, helpful: bool) -> dict:
        if helpful:
            self.analytics["helpful_votes"] += 1
        else:
            self.analytics["unhelpful_votes"] += 1
            if query.strip():
                existing = [g["query"].lower() for g in self.analytics["gaps"]]
                if query.strip().lower() not in existing:
                    self.analytics["gaps"].insert(
                        0,
                        {"query": query.strip(), "best_score": 0, "timestamp": time.strftime("%H:%M")},
                    )
                    self.analytics["gaps"] = self.analytics["gaps"][:12]

        if faq_id:
            entry = self.feedback_scores.setdefault(faq_id, {"up": 0, "down": 0})
            if helpful:
                entry["up"] += 1
            else:
                entry["down"] += 1
        return self.get_analytics()

    def get_analytics(self) -> dict:
        total = self.analytics["total_queries"]
        avg_conf = round((self.analytics["confidence_sum"] / total) * 100) if total else 0
        match_rate = round((self.analytics["matched_queries"] / total) * 100) if total else 0
        votes = self.analytics["helpful_votes"] + self.analytics["unhelpful_votes"]
        satisfaction = round((self.analytics["helpful_votes"] / votes) * 100) if votes else 100

        return {
            "total_queries": total,
            "match_rate": match_rate,
            "avg_confidence": avg_conf,
            "satisfaction": satisfaction,
            "helpful_votes": self.analytics["helpful_votes"],
            "unhelpful_votes": self.analytics["unhelpful_votes"],
            "category_hits": dict(self.analytics["category_hits"]),
            "gaps": self.analytics["gaps"],
            "total_faqs": len(self.faqs),
            "vocab_size": len(self.vocab),
        }

    def add_faq(self, question: str, answer: str, category: str, tags: list[str]) -> dict:
        new_item = {
            "id": f"custom-{uuid.uuid4().hex[:6]}",
            "category": category.strip() or "Custom",
            "question": question.strip(),
            "answer": answer.strip(),
            "tags": [t.strip().lower() for t in tags if t.strip()],
            "custom": True,
        }
        self.faqs.insert(0, new_item)
        # Clear from gaps if resolved
        self.analytics["gaps"] = [
            g for g in self.analytics["gaps"] if g["query"].lower() != new_item["question"].lower()
        ]
        self._save_faqs()
        self.rebuild_index()
        return new_item

    def delete_faq(self, faq_id: str) -> bool:
        before = len(self.faqs)
        self.faqs = [f for f in self.faqs if f["id"] != faq_id]
        if len(self.faqs) == before:
            return False
        self._save_faqs()
        self.rebuild_index()
        return True

    def import_from_file(self, filename: str, raw_bytes: bytes) -> int:
        text = raw_bytes.decode("utf-8", errors="ignore")
        ext = Path(filename).suffix.lower()
        items = []

        if ext == ".json":
            parsed = json.loads(text)
            if not isinstance(parsed, list):
                raise ValueError("JSON must be a list of objects with question & answer fields.")
            items = parsed
        elif ext == ".csv":
            reader = csv.DictReader(io.StringIO(text))
            for row in reader:
                q = (row.get("question") or row.get("Question") or "").strip()
                a = (row.get("answer") or row.get("Answer") or "").strip()
                cat = (row.get("category") or row.get("Category") or "Imported").strip()
                tags = (row.get("tags") or row.get("Tags") or "").split(",")
                if q and a:
                    items.append({"question": q, "answer": a, "category": cat, "tags": tags})
        elif ext in {".txt", ".md"}:
            # Parse Q: ... / A: ... or Markdown heading pairs
            blocks = re.findall(
                r"(?:^|\n)(?:Q:|Question:|###\s*)(.+?)\n(?:A:|Answer:)?\s*(.+?)(?=\n(?:Q:|Question:|###\s*)|\Z)",
                text,
                flags=re.IGNORECASE | re.DOTALL,
            )
            for q, a in blocks:
                if q.strip() and a.strip():
                    items.append(
                        {"question": q.strip(), "answer": re.sub(r"\s+", " ", a.strip()), "category": "Imported", "tags": []}
                    )
        else:
            raise ValueError("Unsupported file format. Upload .json, .csv, .txt, or .md.")

        added = 0
        for item in items:
            q = str(item.get("question", "")).strip()
            a = str(item.get("answer", "")).strip()
            if not q or not a:
                continue
            cat = str(item.get("category", "Imported")).strip() or "Imported"
            raw_tags = item.get("tags", [])
            tags = raw_tags if isinstance(raw_tags, list) else str(raw_tags).split(",")
            self.faqs.insert(
                0,
                {
                    "id": f"imp-{uuid.uuid4().hex[:6]}",
                    "category": cat,
                    "question": q,
                    "answer": a,
                    "tags": [str(t).strip().lower() for t in tags if str(t).strip()],
                    "custom": True,
                },
            )
            added += 1

        if added:
            self._save_faqs()
            self.rebuild_index()
        return added