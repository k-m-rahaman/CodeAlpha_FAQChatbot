import ast
import datetime
import io
import json
import math
import operator
import os
import re
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from web_fallback import HAS_DDGS, search_live_knowledge

try:
    import nltk
    from nltk.corpus import stopwords as nltk_stopwords
    from nltk.corpus import wordnet as nltk_wordnet
    from nltk.stem import WordNetLemmatizer
    from nltk.tokenize import word_tokenize

    HAS_NLTK = True
except ImportError:
    HAS_NLTK = False

try:
    from fastembed import TextEmbedding

    HAS_FASTEMBED = True
except ImportError:
    TextEmbedding = None
    HAS_FASTEMBED = False

try:
    from pypdf import PdfReader

    HAS_PYPDF = True
except ImportError:
    PdfReader = None
    HAS_PYPDF = False

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
KB_STORE_PATH = DATA_DIR / "knowledge_base.json"
LEGACY_FAQS_PATH = BASE_DIR / "faqs_data.json"

FALLBACK_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for",
    "from", "get", "have", "how", "i", "in", "is", "it", "me", "my", "of", "on",
    "or", "please", "should", "tell", "that", "the", "their", "there", "these",
    "this", "to", "was", "we", "what", "when", "where", "which", "who", "why",
    "will", "with", "would", "you", "your",
}

DEFAULT_FAQS = [
    {
        "id": "faq-saas-1",
        "category": "SaaS",
        "question": "How do I reset my forgotten password?",
        "answer": "Click 'Forgot Password' on the sign-in screen, enter your registered email address, and open the verification link sent within 2 minutes. For security, reset links expire after 15 minutes.",
        "tags": ["password", "login", "account", "reset", "locked out"],
    },
    {
        "id": "faq-saas-2",
        "category": "SaaS",
        "question": "How do I enable two-factor authentication (2FA)?",
        "answer": "Go to Account Settings → Security → Two-Factor Authentication. Scan the QR code with Google Authenticator or Authy, enter the 6-digit code, and store your backup recovery codes safely.",
        "tags": ["2fa", "authenticator", "security", "mfa", "otp"],
    },
    {
        "id": "faq-saas-3",
        "category": "SaaS",
        "question": "Can I export all my workspace data?",
        "answer": "Yes. Open Settings → Privacy & Data → Export Archive to download your projects, chat logs, and attachments as a structured JSON or ZIP bundle.",
        "tags": ["export", "backup", "download", "json", "data"],
    },
    {
        "id": "faq-saas-4",
        "category": "SaaS",
        "question": "How do I invite teammates to a shared workspace?",
        "answer": "Open Workspace Settings → Members → Invite by Email, choose a role (Viewer, Editor, or Admin), and send the invitation link. Teammates gain access immediately upon accepting.",
        "tags": ["team", "invite", "collaborate", "members", "roles"],
    },
    {
        "id": "faq-saas-5",
        "category": "SaaS",
        "question": "How do I delete my account permanently?",
        "answer": "Navigate to Settings → Account → Danger Zone → Delete Account. You will be asked to confirm via password or OTP, after which all personal data is purged within 30 days.",
        "tags": ["delete", "close account", "privacy", "remove"],
    },
    {
        "id": "faq-saas-6",
        "category": "SaaS",
        "question": "Why am I not receiving verification emails?",
        "answer": "Check your Spam or Promotions folder first, whitelist no-reply@workspace.app, and wait up to 3 minutes before clicking 'Resend'. Corporate firewalls sometimes delay automated emails.",
        "tags": ["email", "verification", "otp", "spam", "not received"],
    },
    {
        "id": "faq-saas-7",
        "category": "SaaS",
        "question": "Does the app support dark mode and keyboard shortcuts?",
        "answer": "Yes. Toggle Light or Dark mode from the top navigation bar at any time, and press Ctrl+K (or Cmd+K on Mac) to open the quick command palette.",
        "tags": ["dark mode", "theme", "shortcuts", "ctrl k"],
    },
    {
        "id": "faq-saas-8",
        "category": "SaaS",
        "question": "What browsers are supported?",
        "answer": "The platform runs best on the latest versions of Chrome, Edge, Safari, and Firefox. Voice input uses the Web Speech API and works best in Chrome or Edge.",
        "tags": ["browser", "chrome", "edge", "voice", "compatibility"],
    },
    {
        "id": "faq-campus-1",
        "category": "Campus",
        "question": "What is the minimum attendance required to sit for semester exams?",
        "answer": "Students must maintain at least 75% overall attendance across theory and lab classes to be eligible for end-semester examinations. Medical condonation down to 65% requires verified hospital documentation approved by the HOD.",
        "tags": ["attendance", "75%", "exam", "eligibility", "medical"],
    },
    {
        "id": "faq-campus-2",
        "category": "Campus",
        "question": "How do I apply for an internship NOC (No Objection Certificate)?",
        "answer": "Submit your offer letter along with the Internship NOC form through the Training & Placement (T&P) portal or department office at least 5 working days before your joining date.",
        "tags": ["noc", "internship", "placement", "certificate", "offer letter"],
    },
    {
        "id": "faq-campus-3",
        "category": "Campus",
        "question": "How is semester SGPA and CGPA calculated?",
        "answer": "SGPA is the credit-weighted average of grade points earned in a single semester: Sum(Credits × Grade Point) ÷ Total Semester Credits. CGPA is the cumulative credit-weighted average across all completed semesters.",
        "tags": ["sgpa", "cgpa", "grades", "credits", "result"],
    },
    {
        "id": "faq-campus-4",
        "category": "Campus",
        "question": "How do I request a bonafide certificate or official transcript?",
        "answer": "Log in to the Student Portal → Academic Services → Document Request, select Bonafide Certificate or Transcript, and pay the nominal processing fee if applicable. Processing takes 2–4 working days.",
        "tags": ["bonafide", "transcript", "documents", "registrar", "certificate"],
    },
    {
        "id": "faq-campus-5",
        "category": "Campus",
        "question": "What are the central library hours and borrowing limits?",
        "answer": "The central library is open Monday to Saturday from 8:30 AM to 8:00 PM (extended to 10:00 PM during exams). Undergraduate students may borrow up to 4 books for 14 days with one online renewal.",
        "tags": ["library", "books", "timings", "borrow", "fine"],
    },
    {
        "id": "faq-campus-6",
        "category": "Campus",
        "question": "How do I apply for a supplementary or backlog examination?",
        "answer": "When the Examination Cell opens the backlog portal (typically 3 weeks before exams), select your pending subject codes, pay the per-paper exam fee online, and download the updated admit card.",
        "tags": ["backlog", "supplementary", "exam", "admit card", "reappear"],
    },
    {
        "id": "faq-campus-7",
        "category": "Campus",
        "question": "How can I connect to the campus Wi-Fi network?",
        "answer": "Select the 'Campus-WiFi' SSID, open any browser to load the captive portal, and sign in with your Student Roll Number and ERP password. Each student may register up to two devices.",
        "tags": ["wifi", "internet", "portal", "login", "campus"],
    },
    {
        "id": "faq-campus-8",
        "category": "Campus",
        "question": "What should I do if I lose my student ID card?",
        "answer": "Report the loss immediately at the Administration Desk or Student Portal, submit a duplicate ID request with a passport-size photo and replacement fee receipt, and collect the new card within 5 working days.",
        "tags": ["id card", "lost", "duplicate", "campus", "admin"],
    },
    {
        "id": "faq-billing-1",
        "category": "Billing",
        "question": "How do I get a refund for a returned item?",
        "answer": "Once your returned package passes quality inspection at the warehouse, refunds are initiated automatically within 2 business days. UPI and wallet refunds settle in 24–48 hours, while bank cards take 5–7 business days.",
        "tags": ["refund", "return", "money back", "upi", "bank"],
    },
    {
        "id": "faq-billing-2",
        "category": "Billing",
        "question": "Why was my bank payment deducted even though the order failed?",
        "answer": "When a network timeout occurs during checkout, banks occasionally hold the amount temporarily. Failed authorizations are auto-reversed by your bank within 3–5 business days; share your transaction reference ID with support if it takes longer.",
        "tags": ["payment failed", "deducted", "charged", "declined", "card", "upi"],
    },
    {
        "id": "faq-billing-3",
        "category": "Billing",
        "question": "How do I cancel my subscription before the next renewal?",
        "answer": "Open Billing → Manage Subscription → Cancel Plan at least 24 hours before your renewal date. You keep full access until the end of your current paid billing cycle.",
        "tags": ["cancel", "subscription", "renewal", "plan", "auto-pay"],
    },
    {
        "id": "faq-billing-4",
        "category": "Billing",
        "question": "Where can I download my GST invoice or payment receipt?",
        "answer": "Go to Orders or Billing → Payment History and click 'Download PDF Invoice' next to any completed transaction. You can add your GSTIN under Billing Profile before checkout.",
        "tags": ["invoice", "receipt", "gst", "pdf", "billing"],
    },
    {
        "id": "faq-billing-5",
        "category": "Billing",
        "question": "What is the return window for delivered orders?",
        "answer": "Most physical items can be returned or exchanged within 10 days of delivery as long as they are unused and in original packaging with tags intact. Opened consumables and digital licenses are non-returnable unless defective.",
        "tags": ["return window", "exchange", "policy", "damaged", "days"],
    },
    {
        "id": "faq-billing-6",
        "category": "Billing",
        "question": "Which payment methods are accepted?",
        "answer": "We accept UPI, RuPay/Visa/Mastercard debit and credit cards, NetBanking, and major digital wallets. International orders are supported via Visa, Mastercard, and Apple Pay.",
        "tags": ["payment", "upi", "cards", "international", "methods"],
    },
    {
        "id": "faq-billing-7",
        "category": "Billing",
        "question": "Can I upgrade or downgrade my plan mid-month?",
        "answer": "Yes. Upgrades take effect immediately with prorated billing for the remaining days in your cycle. Downgrades apply automatically at the start of your next billing period.",
        "tags": ["upgrade", "downgrade", "prorated", "plan", "billing"],
    },
    {
        "id": "faq-billing-8",
        "category": "Billing",
        "question": "How do I apply a student discount or promo code?",
        "answer": "Enter your promo code in the 'Discount Code' field on the checkout summary page before paying. Verified .edu or university email holders can unlock student pricing under Billing → Student Verification.",
        "tags": ["promo", "coupon", "discount", "student", "code"],
    },
]

CONVERSATIONAL_INTENTS = [
    (
        re.compile(r"^(hi|hello|hey|good morning|good afternoon|good evening|namaste|yo|hola)\b[!. ]*$", re.I),
        "Hello! Ask me anything—from campus/SaaS/billing FAQs and uploaded PDFs to math, scenario calculations, coding, or real-world facts.",
    ),
    (
        re.compile(r"^(thanks|thank you|thx|cheers|appreciate it|ty)\b[!. ]*$", re.I),
        "You're welcome! Ask a follow-up question anytime, or click '+ Teach KB' on any reply to save it permanently.",
    ),
    (
        re.compile(r"^(bye|goodbye|see you|exit|quit)\b[!. ]*$", re.I),
        "Goodbye! Your custom FAQs, uploaded documents, and saved library stay preserved locally.",
    ),
    (
        re.compile(r"^(who are you|what can you do|help)\??$", re.I),
        "I am a 4-tier Hybrid NLP + RAG Assistant:\n1. Instant Logic Solver (math, units, attendance & return-policy calculations)\n2. Hybrid Knowledge Base (NLTK + WordNet + BM25 + TF-IDF + FastEmbed ONNX across FAQs & uploaded PDFs)\n3. Live Wikipedia + Web Search fallback (zero API keys)\n4. Local Ollama / Optional Cloud LLM reasoning for synthesis, coding, and follow-ups.",
    ),
]


# =============================================================================
# TIER 1: DETERMINISTIC LOGIC, RULE APPLICATION, MATH & UNIT SOLVER
# =============================================================================
def _solve_deterministic_logic(query: str) -> dict | None:
    q = query.strip()
    ql = q.lower()

    # 1. Attendance Eligibility Scenario Solver ("attended 20 out of 30 classes...")
    att_match = re.search(
        r"(?:attend(?:ed)?|present(?:\s+for)?)\s*(\d+)\s*(?:out\s+of|of|/)\s*(\d+)",
        ql,
    ) or (
        re.search(r"(\d+)\s*(?:out\s+of|/)\s*(\d+)", ql)
        if any(w in ql for w in ("attendance", "class", "classes", "lecture", "exam", "eligible"))
        else None
    )
    if att_match:
        attended = int(att_match.group(1))
        total = int(att_match.group(2))
        if 0 <= attended <= total and total > 0:
            pct = (attended / total) * 100.0
            if pct >= 75.0:
                can_miss = int(math.floor((attended / 0.75) - total))
                verdict = (
                    f"Your current attendance is {pct:.1f}% ({attended}/{total} classes), which meets the 75% minimum requirement—so you are eligible to sit for semester exams."
                )
                if can_miss > 0:
                    verdict += f" You have a buffer of up to {can_miss} class{'es' if can_miss != 1 else ''} before dropping below 75%."
            elif pct >= 65.0:
                needed = max(1, math.ceil((0.75 * total - attended) / 0.25))
                verdict = (
                    f"Your attendance is {pct:.1f}% ({attended}/{total} classes), which is below the standard 75% exam requirement.\n\n"
                    f"• To reach 75% normally: Attend the next {needed} consecutive classes without missing any ({attended + needed}/{total + needed} = {((attended + needed)/(total + needed))*100:.1f}%).\n"
                    f"• Medical option: Because you are above 65%, you may qualify for medical condonation with verified hospital documentation approved by your HOD."
                )
            else:
                needed = max(1, math.ceil((0.75 * total - attended) / 0.25))
                needed_65 = max(1, math.ceil((0.65 * total - attended) / 0.35))
                verdict = (
                    f"Your attendance is {pct:.1f}% ({attended}/{total} classes), which is below both the 75% standard threshold and the 65% medical condonation floor.\n\n"
                    f"• To reach 75% eligibility: Attend the next {needed} consecutive classes.\n"
                    f"• To reach the 65% medical floor: Attend at least {needed_65} consecutive classes."
                )
            return {
                "answer": verdict,
                "category": "Campus",
                "mode_label": "Rule Reasoning",
                "match_type": "Policy Rule + Math Solver",
                "matched_question": "Applied 75% attendance / 65% medical condonation policy",
            }

    # 2. Return Window Scenario Solver ("bought/delivered 12 days ago, can I return it?")
    ret_match = re.search(r"(\d+)\s*days?\s*(?:ago|back|since|after)", ql)
    if ret_match and any(w in ql for w in ("return", "refund", "exchange", "delivered", "bought", "order")):
        days = int(ret_match.group(1))
        opened = any(w in ql for w in ("opened", "open", "used", "unboxed", "broken seal"))
        defective = any(w in ql for w in ("defect", "defective", "broken", "damaged", "faulty"))
        if days <= 10:
            if opened and not defective:
                ans = (
                    f"You are within the 10-day return window ({days} days since delivery, {10 - days} days remaining), "
                    "however standard returns require items to be unused in original packaging with tags intact. "
                    "Opened consumables and digital licenses are non-returnable unless the item is defective."
                )
            else:
                ans = (
                    f"Yes — at {days} days since delivery, you are within the 10-day return/exchange window ({10 - days} days left). "
                    "Once the returned item passes warehouse inspection, UPI/wallet refunds settle in 24–48 hours and bank card refunds take 5–7 business days."
                )
        else:
            ans = (
                f"No — at {days} days since delivery, this is {days - 10} day{'s' if (days - 10) != 1 else ''} past the standard 10-day return window. "
                "You would only be eligible if the product carries a manufacturer warranty or arrived damaged/defective and was reported earlier."
            )
        return {
            "answer": ans,
            "category": "Billing",
            "mode_label": "Rule Reasoning",
            "match_type": "Return Policy Logic Evaluator",
            "matched_question": "Applied 10-day return & refund policy",
        }

    # 3. Date & Time Queries
    if re.search(r"\b(what\s+time\s+is\s+it|current\s+time|time\s+now)\b", ql):
        now = datetime.datetime.now()
        return {
            "answer": f"The current local time is {now.strftime('%I:%M %p')} ({now.strftime('%A, %B %d, %Y')}).",
            "category": "Assistant",
            "mode_label": "Live Clock",
            "match_type": "System Clock Tool",
            "matched_question": "Local time lookup",
        }

    if re.search(r"\b(what\s+(?:is\s+)?(?:today'?s?\s+)?date|what\s+day\s+is\s+(?:it|today)|today'?s?\s+date)\b", ql):
        now = datetime.datetime.now()
        return {
            "answer": f"Today is {now.strftime('%A, %B %d, %Y')}.",
            "category": "Assistant",
            "mode_label": "Live Calendar",
            "match_type": "System Calendar Tool",
            "matched_question": "Local date lookup",
        }

    # 4. Unit Conversions
    unit_match = re.match(
        r"^(?:convert\s+|what\s+is\s+)?(-?\d+(?:\.\d+)?)\s*(km|kilometers?|miles?|mi|kg|kilograms?|lbs?|pounds?|cm|inches?|in|c|celsius|f|fahrenheit)\s+(?:to|in)\s+(km|kilometers?|miles?|mi|kg|kilograms?|lbs?|pounds?|cm|inches?|in|c|celsius|f|fahrenheit)\??$",
        ql,
    )
    if unit_match:
        val = float(unit_match.group(1))
        src = unit_match.group(2).rstrip("s")
        dst = unit_match.group(3).rstrip("s")
        norm = {
            "kilometer": "km", "mile": "mi", "kilogram": "kg", "pound": "lb",
            "inche": "in", "celsiu": "c", "fahrenheit": "f",
        }
        src = norm.get(src, src)
        dst = norm.get(dst, dst)
        conv = None
        if (src, dst) == ("km", "mi"):
            conv = f"{val:g} km = {val * 0.621371:.4g} miles"
        elif (src, dst) == ("mi", "km"):
            conv = f"{val:g} miles = {val * 1.60934:.4g} km"
        elif (src, dst) == ("kg", "lb"):
            conv = f"{val:g} kg = {val * 2.20462:.4g} lbs"
        elif (src, dst) == ("lb", "kg"):
            conv = f"{val:g} lbs = {val * 0.453592:.4g} kg"
        elif (src, dst) == ("cm", "in"):
            conv = f"{val:g} cm = {val / 2.54:.4g} inches"
        elif (src, dst) == ("in", "cm"):
            conv = f"{val:g} inches = {val * 2.54:.4g} cm"
        elif (src, dst) == ("c", "f"):
            conv = f"{val:g}°C = {(val * 9.0 / 5.0) + 32.0:.4g}°F"
        elif (src, dst) == ("f", "c"):
            conv = f"{val:g}°F = {(val - 32.0) * 5.0 / 9.0:.4g}°C"
        if conv:
            return {
                "answer": conv,
                "category": "Reasoning",
                "mode_label": "Unit Converter",
                "match_type": "Deterministic Converter",
                "matched_question": f"Unit conversion ({src} → {dst})",
            }

    # 5. Percentages & Safe Arithmetic
    pct_match = re.match(r"^(?:what\s+is\s+|calculate\s+)?(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(\d+(?:\.\d+)?)\??$", ql)
    if pct_match:
        pct, total = float(pct_match.group(1)), float(pct_match.group(2))
        val = (pct / 100.0) * total
        return {
            "answer": f"{pct:g}% of {total:g} = {val:,.6g}",
            "category": "Reasoning",
            "mode_label": "Math Solver",
            "match_type": "Deterministic Calculator",
            "matched_question": f"Percentage calculation ({pct:g}% of {total:g})",
        }

    sqrt_match = re.match(r"^(?:what\s+is\s+)?(?:square\s+root\s+of|sqrt\s*\(?)\s*(\d+(?:\.\d+)?)\)?\??$", ql)
    if sqrt_match:
        num = float(sqrt_match.group(1))
        return {
            "answer": f"√{num:g} = {math.sqrt(num):.6g}",
            "category": "Reasoning",
            "mode_label": "Math Solver",
            "match_type": "Deterministic Calculator",
            "matched_question": f"Square root of {num:g}",
        }

    expr_match = re.match(r"^(?:what\s+is\s+|calculate\s+|solve\s+)?([0-9\s\+\-\*\/\(\)\.\^%]+)\??$", ql)
    if expr_match:
        expr = expr_match.group(1).strip().replace("^", "**")
        if any(op in expr for op in ("+", "-", "*", "/", "%")):
            ops = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
                ast.Mod: operator.mod,
                ast.Pow: operator.pow,
                ast.USub: operator.neg,
                ast.UAdd: operator.pos,
            }

            def _eval(node):
                if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                    return node.value
                if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
                    return ops[type(node.op)](_eval(node.operand))
                if isinstance(node, ast.BinOp) and type(node.op) in ops:
                    left, right = _eval(node.left), _eval(node.right)
                    if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                        raise ValueError("Exponent too large")
                    return ops[type(node.op)](left, right)
                raise ValueError("Unsupported expression")

            try:
                result = _eval(ast.parse(expr, mode="eval").body)
                return {
                    "answer": f"{expr.replace('**', '^')} = {result:,.6g}",
                    "category": "Reasoning",
                    "mode_label": "Math Solver",
                    "match_type": "Deterministic Calculator",
                    "matched_question": "Arithmetic evaluation",
                }
            except Exception:
                pass

    return None


# =============================================================================
# TIER 4: REASONING BRAIN (LOCAL OLLAMA + OPTIONAL FREE CLOUD API)
# =============================================================================
class ReasoningBrainClient:
    """Connects to Local Ollama first, with optional zero-SDK Groq/Gemini env-var fallback."""

    def __init__(self, ollama_url: str = "http://127.0.0.1:11434"):
        self.ollama_url = ollama_url.rstrip("/")
        self.preferred_prefixes = ("qwen", "gemma", "llama", "phi", "granite", "lfm", "mistral", "deepseek")
        self.cached_models: list[str] = []
        self.active_ollama_model: str | None = None
        self.last_check = 0.0

    def detect(self, force: bool = False) -> dict[str, Any]:
        now = time.time()
        if force or (now - self.last_check) >= 20.0:
            self.last_check = now
            try:
                req = urllib.request.Request(f"{self.ollama_url}/api/tags", method="GET")
                with urllib.request.urlopen(req, timeout=0.6) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    names = [
                        m.get("name")
                        for m in data.get("models", [])
                        if m.get("name") and "embed" not in m.get("name", "").lower()
                    ]
                    self.cached_models = names
                    chosen = names[0] if names else None
                    for pref in self.preferred_prefixes:
                        match = next((n for n in names if pref in n.lower()), None)
                        if match:
                            chosen = match
                            break
                    self.active_ollama_model = chosen
            except Exception:
                self.cached_models = []
                self.active_ollama_model = None

        if self.active_ollama_model:
            return {
                "available": True,
                "provider": "ollama",
                "model": self.active_ollama_model,
                "models": list(self.cached_models),
            }
        if os.getenv("GROQ_API_KEY"):
            return {
                "available": True,
                "provider": "groq",
                "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                "models": [],
            }
        if os.getenv("GEMINI_API_KEY"):
            return {
                "available": True,
                "provider": "gemini",
                "model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                "models": [],
            }
        return {"available": False, "provider": None, "model": None, "models": []}

    def _call_ollama(self, model: str, messages: list[dict], temperature: float, max_tokens: int) -> str | None:
        payload = json.dumps(
            {
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {"temperature": temperature, "num_predict": max_tokens},
            }
        ).encode("utf-8")
        try:
            req = urllib.request.Request(
                f"{self.ollama_url}/api/chat",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=28.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return (data.get("message") or {}).get("content", "").strip() or None
        except Exception:
            return None

    def _call_groq(self, model: str, messages: list[dict], temperature: float, max_tokens: int) -> str | None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            return None
        payload = json.dumps(
            {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        ).encode("utf-8")
        try:
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip() or None
        except Exception:
            return None

    def _call_gemini(self, model: str, messages: list[dict], temperature: float, max_tokens: int) -> str | None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return None
        system_txt = "\n".join(m["content"] for m in messages if m["role"] == "system")
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
            if m["role"] != "system"
        ]
        payload = json.dumps(
            {
                "system_instruction": {"parts": [{"text": system_txt}]},
                "contents": contents,
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
            }
        ).encode("utf-8")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        try:
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["candidates"][0]["content"]["parts"][0]["text"].strip() or None
        except Exception:
            return None

    def generate(
        self,
        query: str,
        context_text: str,
        history: list[dict],
        mode: str,  # "kb_rag" | "web_rag" | "general"
    ) -> tuple[str | None, str | None]:
        info = self.detect()
        if not info["available"]:
            return None, None

        if mode == "kb_rag":
            system_prompt = (
                "You are a sharp, logical AI assistant. Use the Knowledge Base sources below to answer the user.\n"
                "Rules:\n"
                "1. APPLY the rules to the user's specific numbers or scenario instead of just copy-pasting.\n"
                "2. Combine multiple sources cleanly when the question has multiple parts, citing [Source 1], [Source 2].\n"
                "3. Keep your answer clear, structured, and concise. Never invent policy rules not supported by the sources.\n\n"
                f"{context_text}"
            )
            temp = 0.2
        elif mode == "web_rag":
            system_prompt = (
                "You are a knowledgeable, logical AI assistant. Use the live web & Wikipedia context below to give a direct, "
                "accurate, well-reasoned answer to the user's question. Synthesize clearly in 2–5 sentences or concise bullet points. "
                "If the user asked for reasoning, comparison, or code, apply your own logic alongside the facts.\n\n"
                f"{context_text}"
            )
            temp = 0.35
        else:
            system_prompt = (
                "You are a clear, logical AI assistant. Answer the user's question directly with sound step-by-step reasoning, "
                "clean examples or code if requested, and concise formatting."
            )
            temp = 0.5

        messages = [{"role": "system", "content": system_prompt}]
        for turn in history[-6:]:
            role = turn.get("role")
            content = str(turn.get("content", "")).strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content[:600]})
        messages.append({"role": "user", "content": query})

        provider, model = info["provider"], info["model"]
        reply = None
        if provider == "ollama":
            reply = self._call_ollama(model, messages, temp, 420)
        elif provider == "groq":
            reply = self._call_groq(model, messages, temp, 450)
        elif provider == "gemini":
            reply = self._call_gemini(model, messages, temp, 450)

        label = f"{provider.title()} ({model.split(':')[0]})" if reply else None
        return reply, label


# =============================================================================
# MAIN HYBRID NLP + 4-TIER CASCADE ENGINE
# =============================================================================
class HybridNLPEngine:
    def __init__(self):
        self.lock = threading.RLock()
        self.stopwords = set(FALLBACK_STOPWORDS)
        self.lemmatizer = None
        self.has_wordnet = False
        self.nlp_tag = "Regex NLP"

        self._init_nltk()

        self.embedder = None
        self.semantic_enabled = False
        self.embed_matrix: np.ndarray | None = None
        self._init_fastembed()

        self.brain = ReasoningBrainClient()
        self.brain.detect(force=True)

        self.faqs: list[dict] = []
        self.docs_meta: list[dict] = []

        self.word_vectorizer: TfidfVectorizer | None = None
        self.char_vectorizer: TfidfVectorizer | None = None
        self.word_matrix = None
        self.char_matrix = None
        self.doc_tokens: list[list[str]] = []
        self.doc_freqs: Counter = Counter()
        self.avg_doc_len: float = 1.0
        self.vocab_words: set[str] = set()

        self._load_store()
        self.rebuild_index()

    def _init_nltk(self):
        if not HAS_NLTK:
            return
        try:
            for pkg in ("punkt", "punkt_tab", "stopwords", "wordnet", "omw-1.4"):
                try:
                    nltk.data.find(f"tokenizers/{pkg}" if "punkt" in pkg else f"corpora/{pkg}")
                except LookupError:
                    nltk.download(pkg, quiet=True)

            self.stopwords = set(nltk_stopwords.words("english")) | {"please", "tell", "could", "would"}
            self.lemmatizer = WordNetLemmatizer()
            _ = self.lemmatizer.lemmatize("running", pos="v")
            self.has_wordnet = True
            self.nlp_tag = "NLTK + WordNet"
        except Exception:
            self.stopwords = set(FALLBACK_STOPWORDS)
            self.lemmatizer = None
            self.has_wordnet = False
            self.nlp_tag = "NLTK Lite"

    def _init_fastembed(self):
        if not HAS_FASTEMBED or TextEmbedding is None:
            return
        try:
            print("  [FAQ Chatbot] Loading FastEmbed ONNX semantic model (BAAI/bge-small-en-v1.5)...")
            self.embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
            self.semantic_enabled = True
        except Exception as exc:
            print(f"  [FAQ Chatbot] FastEmbed unavailable, using lexical hybrid ({exc})")
            self.embedder = None
            self.semantic_enabled = False

    def backend_summary(self) -> str:
        parts = [self.nlp_tag, "BM25 + TF-IDF"]
        if self.semantic_enabled:
            parts.append("FastEmbed")
        if HAS_DDGS:
            parts.append("Live Web")
        b = self.brain.detect()
        if b["available"] and b["model"]:
            parts.append(f"{b['provider'].title()} ({b['model'].split(':')[0]})")
        return " · ".join(parts)

    # -------------------------------------------------------------------------
    # PERSISTENCE (COMPATIBLE WITH LEGACY faqs_data.json)
    # -------------------------------------------------------------------------
    def _load_store(self):
        if KB_STORE_PATH.exists():
            try:
                raw = json.loads(KB_STORE_PATH.read_text(encoding="utf-8"))
                self.faqs = raw.get("faqs") or [dict(i, source_type="faq") for i in DEFAULT_FAQS]
                self.docs_meta = raw.get("docs_meta") or []
                return
            except Exception:
                pass

        self.faqs = [dict(item, source_type="faq") for item in DEFAULT_FAQS]
        seen_qs = {f["question"].lower() for f in self.faqs}

        # Automatically merge any legacy faqs_data.json entries if present
        if LEGACY_FAQS_PATH.exists():
            try:
                legacy = json.loads(LEGACY_FAQS_PATH.read_text(encoding="utf-8"))
                if isinstance(legacy, list):
                    for item in legacy:
                        q = str(item.get("question", "")).strip()
                        a = str(item.get("answer", "")).strip()
                        if q and a and q.lower() not in seen_qs:
                            seen_qs.add(q.lower())
                            self.faqs.append(
                                {
                                    "id": item.get("id") or f"faq-{uuid.uuid4().hex[:8]}",
                                    "category": item.get("category") or "Custom",
                                    "question": q,
                                    "answer": a,
                                    "tags": item.get("tags") or [],
                                    "source_type": "faq",
                                }
                            )
            except Exception:
                pass

        self.docs_meta = []
        self._save_store()

    def _save_store(self):
        payload = {"faqs": self.faqs, "docs_meta": self.docs_meta}
        KB_STORE_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # -------------------------------------------------------------------------
    # PREPROCESSING & SYNONYM EXPANSION
    # -------------------------------------------------------------------------
    def _clean_text(self, text: str) -> str:
        t = text.lower().strip()
        t = re.sub(r"[^a-z0-9\s%'-]", " ", t)
        return re.sub(r"\s+", " ", t)

    def _tokenize(self, cleaned: str) -> list[str]:
        if HAS_NLTK:
            try:
                return [tok for tok in word_tokenize(cleaned) if re.search(r"[a-z0-9]", tok)]
            except Exception:
                pass
        return re.findall(r"[a-z0-9]+", cleaned)

    def _correct_token(self, tok: str) -> str:
        if len(tok) < 4 or tok in self.vocab_words or not self.vocab_words:
            return tok
        best, best_score = tok, 0.0
        b1 = {tok[i : i + 2] for i in range(len(tok) - 1)}
        for cand in self.vocab_words:
            if abs(len(cand) - len(tok)) > 2 or cand[0] != tok[0]:
                continue
            b2 = {cand[i : i + 2] for i in range(len(cand) - 1)}
            if not b1 or not b2:
                continue
            sim = (2.0 * len(b1 & b2)) / (len(b1) + len(b2))
            if sim > best_score and sim >= 0.72:
                best_score, best = sim, cand
        return best

    def _expand_synonyms(self, lemmas: list[str]) -> list[str]:
        if not self.has_wordnet:
            return []
        added, seen = [], set(lemmas)
        for word in lemmas[:6]:
            if len(word) < 4:
                continue
            try:
                count = 0
                for syn in nltk_wordnet.synsets(word)[:2]:
                    for lm in syn.lemmas()[:2]:
                        name = lm.name().lower().replace("_", " ")
                        if " " not in name and name.isalpha() and name not in seen:
                            seen.add(name)
                            added.append(name)
                            count += 1
                            if count >= 2:
                                break
                    if count >= 2:
                        break
            except Exception:
                continue
        return added

    def preprocess(self, text: str, spell_correct: bool = False) -> dict[str, Any]:
        cleaned = self._clean_text(text)
        tokens = self._tokenize(cleaned)
        lemmas = []
        for tok in tokens:
            if tok in self.stopwords or len(tok) <= 1:
                continue
            w = self._correct_token(tok) if spell_correct else tok
            if self.lemmatizer is not None:
                try:
                    w = self.lemmatizer.lemmatize(w, pos="v")
                    w = self.lemmatizer.lemmatize(w, pos="n")
                except Exception:
                    pass
            lemmas.append(w)

        synonyms = self._expand_synonyms(lemmas) if spell_correct else []
        return {
            "cleaned": cleaned,
            "tokens": tokens,
            "lemmas": lemmas,
            "expanded_synonyms": synonyms,
            "processed_text": " ".join(lemmas + synonyms) if lemmas else cleaned,
        }

    # -------------------------------------------------------------------------
    # INDEXING (TF-IDF + BM25 + FASTEMBED)
    # -------------------------------------------------------------------------
    def _entry_corpus_text(self, item: dict) -> str:
        tags = " ".join(item.get("tags") or [])
        q = item.get("question", "")
        a = item.get("answer", "")
        return f"{q} {q} {tags} {a}"

    def rebuild_index(self):
        with self.lock:
            if not self.faqs:
                self.word_matrix = None
                self.char_matrix = None
                self.embed_matrix = None
                return

            self.doc_tokens = []
            self.doc_freqs = Counter()
            self.vocab_words = set()
            processed_docs, raw_docs = [], []

            for item in self.faqs:
                raw_text = self._entry_corpus_text(item)
                raw_docs.append(self._clean_text(raw_text))
                p = self.preprocess(raw_text, spell_correct=False)
                toks = p["lemmas"] or p["tokens"]
                self.doc_tokens.append(toks)
                self.vocab_words.update(toks)
                for unique_tok in set(toks):
                    self.doc_freqs[unique_tok] += 1
                processed_docs.append(" ".join(toks) if toks else p["cleaned"])

            self.avg_doc_len = max(1.0, sum(len(d) for d in self.doc_tokens) / len(self.doc_tokens))
            self.word_vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
            self.word_matrix = self.word_vectorizer.fit_transform(processed_docs)

            self.char_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
            self.char_matrix = self.char_vectorizer.fit_transform(raw_docs)

            if self.semantic_enabled and self.embedder is not None:
                try:
                    embed_texts = [
                        f"{f.get('category', '')}: {f.get('question', '')}\n{f.get('answer', '')}"
                        for f in self.faqs
                    ]
                    vecs = np.array(list(self.embedder.embed(embed_texts)), dtype=np.float32)
                    norms = np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-10
                    self.embed_matrix = vecs / norms
                except Exception:
                    self.embed_matrix = None

    def _bm25_scores(self, query_tokens: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
        n_docs = len(self.doc_tokens)
        if n_docs == 0 or not query_tokens:
            return np.zeros(n_docs, dtype=np.float32)

        scores = np.zeros(n_docs, dtype=np.float32)
        for q_tok in set(query_tokens):
            df = self.doc_freqs.get(q_tok, 0)
            if df == 0:
                continue
            idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
            for i, d_toks in enumerate(self.doc_tokens):
                tf = d_toks.count(q_tok)
                if tf == 0:
                    continue
                dl = len(d_toks)
                denom = tf + k1 * (1.0 - b + b * (dl / self.avg_doc_len))
                scores[i] += idf * ((tf * (k1 + 1.0)) / denom)

        max_s = float(np.max(scores)) if scores.size else 0.0
        if max_s > 0:
            scores = np.tanh(scores / max(2.8, max_s * 0.75))
        return scores

    # -------------------------------------------------------------------------
    # CRUD & DOCUMENT UPLOAD / CHUNKING
    # -------------------------------------------------------------------------
    def add_faq(self, question: str, answer: str, category: str = "Custom", tags: list[str] | None = None) -> dict:
        item = {
            "id": f"faq-{uuid.uuid4().hex[:8]}",
            "category": category.strip() or "Custom",
            "question": question.strip(),
            "answer": answer.strip(),
            "tags": [t.strip().lower() for t in (tags or []) if t.strip()],
            "source_type": "faq",
        }
        with self.lock:
            self.faqs.append(item)
            self._save_store()
            self.rebuild_index()
        return item

    def delete_faq(self, faq_id: str) -> bool:
        with self.lock:
            before = len(self.faqs)
            self.faqs = [f for f in self.faqs if f.get("id") != faq_id]
            if len(self.faqs) == before:
                return False
            self._save_store()
            self.rebuild_index()
            return True

    def import_faqs(self, items: list[dict]) -> int:
        added = 0
        with self.lock:
            for raw in items:
                q = str(raw.get("question", "")).strip()
                a = str(raw.get("answer", "")).strip()
                if not q or not a:
                    continue
                self.faqs.append(
                    {
                        "id": f"faq-{uuid.uuid4().hex[:8]}",
                        "category": str(raw.get("category", "Custom")).strip() or "Custom",
                        "question": q,
                        "answer": a,
                        "tags": [str(t).strip().lower() for t in (raw.get("tags") or []) if str(t).strip()],
                        "source_type": "faq",
                    }
                )
                added += 1
            if added:
                self._save_store()
                self.rebuild_index()
        return added

    @staticmethod
    def _chunk_text(text: str, chunk_words: int = 160, overlap_words: int = 35) -> list[str]:
        paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        chunks: list[str] = []
        buf_words: list[str] = []

        for para in paragraphs:
            words = para.split()
            if len(buf_words) + len(words) <= chunk_words:
                buf_words.extend(words)
            else:
                if buf_words:
                    chunks.append(" ".join(buf_words))
                carry = buf_words[-overlap_words:] if len(buf_words) > overlap_words else buf_words
                if len(words) > chunk_words:
                    step = max(40, chunk_words - overlap_words)
                    for i in range(0, len(words), step):
                        part = words[i : i + chunk_words]
                        if part:
                            chunks.append(" ".join(part))
                    buf_words = []
                else:
                    buf_words = carry + words

        if buf_words:
            chunks.append(" ".join(buf_words))
        return [c for c in chunks if len(c.split()) >= 8]

    def ingest_document(self, filename: str, raw_bytes: bytes) -> dict:
        ext = Path(filename).suffix.lower()
        pages: list[tuple[int, str]] = []

        if ext == ".pdf":
            if not HAS_PYPDF or PdfReader is None:
                raise ValueError("PDF parsing requires pypdf (run: pip install pypdf).")
            reader = PdfReader(io.BytesIO(raw_bytes))
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append((idx, txt))
        elif ext in {".txt", ".md", ".csv"}:
            txt = raw_bytes.decode("utf-8", errors="ignore").strip()
            if txt:
                pages.append((1, txt))
        else:
            raise ValueError("Unsupported file type. Upload a .PDF, .TXT, or .MD file.")

        if not pages:
            raise ValueError("No readable text could be extracted from that file.")

        doc_id = f"doc-{uuid.uuid4().hex[:8]}"
        stem = Path(filename).stem
        new_entries = []

        for page_num, page_text in pages:
            for c_idx, chunk in enumerate(self._chunk_text(page_text), start=1):
                first_line = chunk.split(".")[0][:88].strip()
                title = f"{stem} (p.{page_num}) — {first_line}" if ext == ".pdf" else f"{stem} #{c_idx} — {first_line}"
                new_entries.append(
                    {
                        "id": f"{doc_id}-c{len(new_entries) + 1}",
                        "doc_id": doc_id,
                        "filename": filename,
                        "page": page_num,
                        "category": "Docs",
                        "question": title,
                        "answer": chunk,
                        "tags": [stem.lower(), "document", ext.lstrip(".")],
                        "source_type": "document",
                    }
                )

        if not new_entries:
            raise ValueError("The uploaded file had too little text to index.")

        doc_record = {
            "doc_id": doc_id,
            "filename": filename,
            "chunks": len(new_entries),
            "uploaded_at": time.strftime("%H:%M"),
        }

        with self.lock:
            self.faqs.extend(new_entries)
            self.docs_meta.append(doc_record)
            self._save_store()
            self.rebuild_index()

        return doc_record

    def delete_document(self, doc_id: str) -> bool:
        with self.lock:
            before = len(self.faqs)
            self.faqs = [f for f in self.faqs if f.get("doc_id") != doc_id]
            self.docs_meta = [d for d in self.docs_meta if d.get("doc_id") != doc_id]
            if len(self.faqs) == before:
                return False
            self._save_store()
            self.rebuild_index()
            return True

    # -------------------------------------------------------------------------
    # HYBRID SCORING & 4-TIER ANSWER CASCADE
    # -------------------------------------------------------------------------
    def _resolve_followup(self, query: str, history: list[dict]) -> str:
        words = query.strip().split()
        pronoun_cue = bool(
            re.search(r"\b(it|that|this|they|them|those|same|more|also|about|what if|and what)\b", query.lower())
        )
        if len(words) <= 8 and pronoun_cue and history:
            prev_user = next((m.get("content", "") for m in reversed(history) if m.get("role") == "user"), "")
            if prev_user and prev_user.lower() != query.lower():
                return f"{prev_user} — {query}"
        return query

    def score_query(self, query: str, category: str = "All") -> tuple[dict, list[dict]]:
        with self.lock:
            pipe = self.preprocess(query, spell_correct=True)
            n = len(self.faqs)
            if n == 0 or self.word_matrix is None:
                return pipe, []

            q_proc = pipe["processed_text"]
            q_clean = pipe["cleaned"]

            w_scores = cosine_similarity(self.word_vectorizer.transform([q_proc]), self.word_matrix)[0]
            c_scores = cosine_similarity(self.char_vectorizer.transform([q_clean]), self.char_matrix)[0]
            bm25_scores = self._bm25_scores(pipe["lemmas"] + pipe["expanded_synonyms"])

            if self.semantic_enabled and self.embedder is not None and self.embed_matrix is not None:
                try:
                    q_emb = np.array(list(self.embedder.embed([query]))[0], dtype=np.float32)
                    q_emb = q_emb / (np.linalg.norm(q_emb) + 1e-10)
                    raw_sem = np.dot(self.embed_matrix, q_emb)
                    # Calibrate BGE cosine similarity (~0.45 baseline for unrelated pairs)
                    sem_scores = np.clip((raw_sem - 0.42) / 0.50, 0.0, 1.0)
                except Exception:
                    sem_scores = np.zeros(n, dtype=np.float32)
            else:
                sem_scores = np.zeros(n, dtype=np.float32)

            ranked = []
            cat_filter = (category or "All").strip().lower()
            query_lemma_set = set(pipe["lemmas"] + pipe["expanded_synonyms"])

            for idx, item in enumerate(self.faqs):
                if cat_filter != "all" and item.get("category", "").lower() != cat_filter:
                    continue

                w_s = float(w_scores[idx])
                c_s = float(c_scores[idx])
                b_s = float(bm25_scores[idx])
                s_s = float(sem_scores[idx])

                if self.semantic_enabled and self.embed_matrix is not None:
                    lexical = (0.45 * b_s) + (0.35 * w_s) + (0.20 * c_s)
                    blended = (0.52 * s_s) + (0.48 * lexical)
                    # Never let zero-keyword paraphrases get dragged below threshold
                    hybrid = max(blended, s_s * 0.90)
                    if s_s >= 0.50 and lexical >= 0.22:
                        hybrid = min(0.99, hybrid + 0.08)
                else:
                    hybrid = (0.44 * b_s) + (0.36 * w_s) + (0.20 * c_s)

                doc_set = set(self.doc_tokens[idx])
                matched_toks = sorted(query_lemma_set & doc_set)

                ranked.append(
                    {
                        "id": item["id"],
                        "question": item["question"],
                        "answer": item["answer"],
                        "category": item["category"],
                        "source_type": item.get("source_type", "faq"),
                        "filename": item.get("filename"),
                        "page": item.get("page"),
                        "score": round(min(1.0, hybrid), 4),
                        "semantic": round(s_s, 4),
                        "bm25": round(b_s, 4),
                        "tfidf_word": round(w_s, 4),
                        "tfidf_char": round(c_s, 4),
                        "matched_tokens": matched_toks,
                    }
                )

            ranked.sort(key=lambda r: r["score"], reverse=True)
            return pipe, ranked

    def _extractive_multi_source_reply(self, query: str, top_matches: list[dict]) -> tuple[str, str, str]:
        best = top_matches[0]
        is_compound = bool(re.search(r"\b(and|also|plus|both|compare|vs)\b", query.lower()))
        if (
            is_compound
            and len(top_matches) >= 2
            and top_matches[1]["score"] >= 0.30
            and top_matches[1]["id"] != best["id"]
        ):
            second = top_matches[1]
            combined = (
                f"1. {best['question']}\n{best['answer']}\n\n"
                f"2. {second['question']}\n{second['answer']}"
            )
            return combined, "multi_source", "Multi-Source Synthesis"

        if best["source_type"] == "document":
            q_words = set(re.findall(r"[a-z0-9]{3,}", query.lower())) - self.stopwords
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", best["answer"]) if s.strip()]
            if len(sentences) > 3 and q_words:
                scored_sents = sorted(
                    enumerate(sentences),
                    key=lambda pair: len(set(re.findall(r"[a-z0-9]{3,}", pair[1].lower())) & q_words),
                    reverse=True,
                )
                chosen = sorted(scored_sents[:3], key=lambda pair: pair[0])
                excerpt = " ".join(s for _, s in chosen)
                src_note = f"(Source: {best.get('filename', 'Document')}, p.{best.get('page', 1)})"
                return f"{excerpt}\n\n{src_note}", "hybrid_retrieval", "Document Grounded"

        return best["answer"], "hybrid_retrieval", "Hybrid Semantic Match" if self.semantic_enabled else "Hybrid NLP Match"

    def answer_query(
        self,
        query: str,
        category: str = "All",
        history: list[dict] | None = None,
        allow_general: bool = True,
        use_llm: bool = True,
    ) -> dict[str, Any]:
        start = time.perf_counter()
        history = history or []
        raw_q = query.strip()

        # ---------------------------------------------------------------------
        # TIER 0: CONVERSATIONAL INTENTS
        # ---------------------------------------------------------------------
        for pattern, reply in CONVERSATIONAL_INTENTS:
            if pattern.match(raw_q):
                pipe = self.preprocess(raw_q, spell_correct=False)
                return {
                    "answer": reply,
                    "matched": True,
                    "mode": "conversational",
                    "mode_label": "Conversational",
                    "match_type": "Intent Router",
                    "confidence": 1.0,
                    "category": "Assistant",
                    "matched_question": None,
                    "matched_tokens": pipe["lemmas"],
                    "sources": [],
                    "score_breakdown": {"semantic": 0.0, "bm25": 0.0, "tfidf_word": 0.0, "tfidf_char": 0.0},
                    "suggestions": [f["question"] for f in self.faqs[:3]],
                    "pipeline": {**pipe, "resolved_query": raw_q},
                    "latency_ms": max(1, int((time.perf_counter() - start) * 1000)),
                    "engine_used": self.backend_summary(),
                    "can_save_to_kb": False,
                }

        # ---------------------------------------------------------------------
        # TIER 1: DETERMINISTIC LOGIC, MATH, UNIT & RULE-APPLICATION SOLVER
        # ---------------------------------------------------------------------
        logic_hit = _solve_deterministic_logic(raw_q)
        if logic_hit:
            pipe = self.preprocess(raw_q, spell_correct=False)
            return {
                "answer": logic_hit["answer"],
                "matched": True,
                "mode": "logic",
                "mode_label": logic_hit["mode_label"],
                "match_type": logic_hit["match_type"],
                "confidence": 1.0,
                "category": logic_hit["category"],
                "matched_question": logic_hit["matched_question"],
                "matched_tokens": pipe["lemmas"] or pipe["tokens"],
                "sources": [],
                "score_breakdown": {"semantic": 1.0, "bm25": 0.0, "tfidf_word": 0.0, "tfidf_char": 0.0},
                "suggestions": [],
                "pipeline": {**pipe, "resolved_query": raw_q},
                "latency_ms": max(1, int((time.perf_counter() - start) * 1000)),
                "engine_used": self.backend_summary(),
                "can_save_to_kb": False,
            }

        # ---------------------------------------------------------------------
        # TIER 2: 4-SIGNAL HYBRID KNOWLEDGE BASE (FAQs + UPLOADED PDFs/DOCS)
        # ---------------------------------------------------------------------
        resolved_q = self._resolve_followup(raw_q, history)
        pipe, ranked = self.score_query(resolved_q, category=category)

        # Higher threshold for general queries so unrelated world questions route cleanly to Tier 3 Web/LLM
        threshold = 0.28 if self.semantic_enabled else 0.20
        top = ranked[0] if ranked else None
        relevant = [r for r in ranked[:4] if r["score"] >= threshold]
        suggestions = [r["question"] for r in ranked[1:4] if r["score"] >= 0.14]

        breakdown = {
            "semantic": top["semantic"] if top else 0.0,
            "bm25": top["bm25"] if top else 0.0,
            "tfidf_word": top["tfidf_word"] if top else 0.0,
            "tfidf_char": top["tfidf_char"] if top else 0.0,
        }

        if top and top["score"] >= threshold:
            sources_payload = [
                {
                    "id": r["id"],
                    "title": r["question"],
                    "category": r["category"],
                    "score": r["score"],
                    "source_type": r["source_type"],
                    "url": None,
                    "snippet": r["answer"][:180] + ("…" if len(r["answer"]) > 180 else ""),
                }
                for r in relevant
            ]

            kb_context = "\n\n".join(
                f"[Source {i} — {r['category']} | {r['question']}]\n{r['answer']}"
                for i, r in enumerate(relevant[:4], start=1)
            )

            answer_text = None
            mode = "hybrid_retrieval"
            mode_label = "KB Match"
            match_type = "FastEmbed + BM25 + TF-IDF" if self.semantic_enabled else "BM25 + Hybrid TF-IDF"

            if use_llm:
                llm_reply, llm_tag = self.brain.generate(raw_q, kb_context, history, mode="kb_rag")
                if llm_reply:
                    answer_text = llm_reply
                    mode = "rag_grounded"
                    mode_label = "RAG Grounded"
                    match_type = f"KB RAG · {llm_tag}"

            if not answer_text:
                answer_text, mode, mode_label = self._extractive_multi_source_reply(raw_q, relevant or [top])

            return {
                "answer": answer_text,
                "matched": True,
                "mode": mode,
                "mode_label": mode_label,
                "match_type": match_type,
                "confidence": top["score"],
                "category": top["category"],
                "matched_question": top["question"],
                "matched_tokens": top["matched_tokens"],
                "sources": sources_payload,
                "score_breakdown": breakdown,
                "suggestions": suggestions,
                "pipeline": {**pipe, "resolved_query": resolved_q},
                "latency_ms": max(1, int((time.perf_counter() - start) * 1000)),
                "engine_used": self.backend_summary(),
                "can_save_to_kb": False,
            }

        # ---------------------------------------------------------------------
        # TIER 3 & TIER 4: LIVE WIKIPEDIA + WEB SEARCH + LLM REASONING
        # ---------------------------------------------------------------------
        if allow_general:
            # Skip web lookup for pure coding/creative prompts if an LLM is directly available
            is_code_or_creative = bool(
                re.search(r"\b(write\s+a?\s*(?:code|python|java|c\+\+|js|sql|function|script|poem|email|letter)|debug|refactor)\b", raw_q.lower())
            )

            web_pack = {"found": False, "answer": "", "sources": [], "context_text": ""}
            if not (is_code_or_creative and self.brain.detect()["available"]):
                web_pack = search_live_knowledge(resolved_q)

            # 3A. Web-RAG with Local Ollama / Optional Cloud LLM
            if use_llm and web_pack["found"]:
                llm_reply, llm_tag = self.brain.generate(raw_q, web_pack["context_text"], history, mode="web_rag")
                if llm_reply:
                    return {
                        "answer": llm_reply,
                        "matched": True,
                        "mode": "web_rag",
                        "mode_label": "Web RAG",
                        "match_type": f"Live Web + {llm_tag}",
                        "confidence": 0.92,
                        "category": "Web AI",
                        "matched_question": f"Synthesized from {len(web_pack['sources'])} live web sources",
                        "matched_tokens": pipe["lemmas"],
                        "sources": web_pack["sources"],
                        "score_breakdown": breakdown,
                        "suggestions": [r["question"] for r in ranked[:3]],
                        "pipeline": {**pipe, "resolved_query": resolved_q},
                        "latency_ms": max(1, int((time.perf_counter() - start) * 1000)),
                        "engine_used": self.backend_summary(),
                        "can_save_to_kb": True,
                    }

            # 3B. Pure LLM Reasoning (Coding, logic, conceptual explanation)
            if use_llm:
                llm_reply, llm_tag = self.brain.generate(raw_q, "", history, mode="general")
                if llm_reply:
                    return {
                        "answer": llm_reply,
                        "matched": True,
                        "mode": "rag_general",
                        "mode_label": "AI Reasoning",
                        "match_type": f"Direct Reasoning · {llm_tag}",
                        "confidence": 0.90,
                        "category": "General AI",
                        "matched_question": f"Answered via {llm_tag}",
                        "matched_tokens": pipe["lemmas"],
                        "sources": web_pack["sources"],
                        "score_breakdown": breakdown,
                        "suggestions": [r["question"] for r in ranked[:3]],
                        "pipeline": {**pipe, "resolved_query": resolved_q},
                        "latency_ms": max(1, int((time.perf_counter() - start) * 1000)),
                        "engine_used": self.backend_summary(),
                        "can_save_to_kb": True,
                    }

            # 3C. Zero-LLM Live Wikipedia + DDGS Direct Answer (works out-of-the-box with zero keys!)
            if web_pack["found"]:
                primary_title = web_pack["sources"][0]["title"]
                return {
                    "answer": web_pack["answer"],
                    "matched": True,
                    "mode": "web_search",
                    "mode_label": "Live Web",
                    "match_type": "Wikipedia + DDGS Live Search",
                    "confidence": web_pack["sources"][0]["score"],
                    "category": web_pack["sources"][0]["category"],
                    "matched_question": primary_title,
                    "matched_tokens": pipe["lemmas"],
                    "sources": web_pack["sources"],
                    "score_breakdown": breakdown,
                    "suggestions": [r["question"] for r in ranked[:3]],
                    "pipeline": {**pipe, "resolved_query": resolved_q},
                    "latency_ms": max(1, int((time.perf_counter() - start) * 1000)),
                    "engine_used": self.backend_summary(),
                    "can_save_to_kb": True,
                }

        # ---------------------------------------------------------------------
        # STRICT KB FALLBACK (Only reached in Strict KB mode or totally offline)
        # ---------------------------------------------------------------------
        hint_qs = [r["question"] for r in ranked[:3]]
        note = (
            "Strict KB mode is enabled, so I only answer from your indexed FAQs and uploaded documents. Switch to 'Smart AI' in the top bar for live web & general reasoning."
            if not allow_general
            else "No matching FAQ was found and live web/local LLM was unreachable. Check your internet connection or start Ollama locally."
        )
        return {
            "answer": note,
            "matched": False,
            "mode": "fallback",
            "mode_label": "Strict KB",
            "match_type": "Below Confidence Threshold",
            "confidence": top["score"] if top else 0.0,
            "category": "Unmatched",
            "matched_question": None,
            "matched_tokens": pipe["lemmas"],
            "sources": [],
            "score_breakdown": breakdown,
            "suggestions": hint_qs,
            "pipeline": {**pipe, "resolved_query": resolved_q},
            "latency_ms": max(1, int((time.perf_counter() - start) * 1000)),
            "engine_used": self.backend_summary(),
            "can_save_to_kb": False,
        }

    def analyze_query(self, query: str, category: str = "All") -> dict[str, Any]:
        pipe, ranked = self.score_query(query, category=category)
        return {
            "pipeline": pipe,
            "semantic_enabled": self.semantic_enabled,
            "rankings": ranked[:6],
        }