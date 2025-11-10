import io
import json
import os
import re
import shutil
import uuid
import hashlib
from pathlib import Path
from typing import List, Optional, Tuple

import faiss
import httpx
import numpy as np
import google.generativeai as genai
from fastapi import FastAPI, HTTPException, Form, Response, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from urllib.parse import quote_plus

try:
    from pdfminer.high_level import extract_text  # type: ignore
except Exception:
    def extract_text(*args, **kwargs):  # type: ignore
        return ""

try:
    import fitz  # type: ignore
    import pytesseract
    from PIL import Image
except Exception:
    fitz = None  # type: ignore
    pytesseract = None  # type: ignore
    Image = None  # type: ignore

OCR_AVAILABLE = all(obj is not None for obj in (fitz, pytesseract, Image))


# ---------- LLM config ----------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "models/gemini-2.5-flash")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    gemini_client = genai
else:
    gemini_client = None
print(f"LLM: using model={GEMINI_MODEL}, api_key_set={bool(GEMINI_API_KEY)}")


def extract_text_from_response(resp) -> str:
    """Safely pull text from Gemini response even when quick accessor is unavailable."""
    if resp is None:
        return ""
    segments: List[str] = []
    try:
        text_value = getattr(resp, "text", None)
    except Exception:
        text_value = None
    if isinstance(text_value, str) and text_value.strip():
        segments.append(text_value.strip())
    candidates = getattr(resp, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None)
        parts = getattr(content, "parts", None) if content is not None else None
        for part in parts or []:
            text_part = getattr(part, "text", None)
            if isinstance(text_part, str) and text_part.strip():
                segments.append(text_part.strip())
    if segments:
        ordered_unique: List[str] = []
        for seg in segments:
            if seg not in ordered_unique:
                ordered_unique.append(seg)
        return "\n".join(ordered_unique).strip()

    if isinstance(resp, str):
        return resp.strip()
    if isinstance(resp, dict):
        try:
            return json.dumps(resp)
        except Exception:
            return str(resp)
    return str(resp).strip()


_JSON_DECODER = json.JSONDecoder()


def extract_first_json_payload(raw_text: str):
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    length = len(cleaned)
    for idx, ch in enumerate(cleaned):
        if ch in "[{":
            try:
                obj, _ = _JSON_DECODER.raw_decode(cleaned[idx:])
                return obj
            except Exception:
                continue
    return None


def run_gemini(question: str, topic_ids: List[str]) -> str:
    if not gemini_client:
        return "Chat service not configured (missing GEMINI_API_KEY)."

    topic_hint = ", ".join(topic_ids) if topic_ids else "general"
    system = f"You are an exam tutor for: {topic_hint}. Keep answers concise and correct."
    prompt = f"{system}\n\nUser: {question}\nAssistant:"

    try:
        model = gemini_client.GenerativeModel(GEMINI_MODEL)
        response = model.generate_content(
            prompt,
            generation_config={"temperature": 0.3, "max_output_tokens": 350}
        )
        text_out = extract_text_from_response(response)
        return text_out or "Sorry, no answer was generated."
    except Exception as e:
        return f"LLM error: {e}"


# ---------- Fixed environment ----------
os.environ.setdefault("DB_HOST", "database-1.cz4awskagtly.ap-south-1.rds.amazonaws.com")
os.environ.setdefault("DB_USER", "admin")
os.environ.setdefault("DB_PASS", "$UJArAJU562")
os.environ.setdefault("DB_NAME", "exam")
os.environ.setdefault("AWS_REGION", "ap-south-1")
os.environ.setdefault("LOGS_BUCKET", "da1-logs")

# ---------- App and CORS ----------
app = FastAPI(title="Exam Buddy API")

ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    # "http://43.205.192.60",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def add_cors_headers(request: Request, call_next):
    resp = await call_next(request)
    origin = request.headers.get("origin", "")
    if origin in ALLOWED_ORIGINS:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Vary"] = "Origin"
    return resp


app.add_middleware(BaseHTTPMiddleware, dispatch=add_cors_headers)


@app.api_route("/topics", methods=["OPTIONS"])
@app.api_route("/quiz", methods=["OPTIONS"])
async def cors_preflight(request: Request):
    origin = request.headers.get("origin", "")
    headers = {
        "Access-Control-Allow-Methods": request.headers.get(
            "access-control-request-method", "GET,POST,OPTIONS"
        ),
        "Access-Control-Allow-Headers": request.headers.get(
            "access-control-request-headers", "Content-Type"
        ),
        "Access-Control-Max-Age": "600",
        "Vary": "Origin",
    }
    if origin in ALLOWED_ORIGINS:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
    return Response(status_code=204, headers=headers)


@app.get("/")
def root():
    return {"message": "Exam backend OK"}


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)


print("BOOT: CORS wired")

# ---------- PDF RAG Pipeline ----------

# Configurable directories
VECTOR_DIR = os.getenv("VECTOR_DIR", "./data/indexes")
SQLITE_PATH = os.getenv("SQLITE_PATH", "./data/app.db")
STORAGE_DIR = os.getenv("STORAGE_DIR", "./storage")

def ensure_dirs():
    Path(STORAGE_DIR).mkdir(parents=True, exist_ok=True)
    Path(VECTOR_DIR).mkdir(parents=True, exist_ok=True)
    Path("./data").mkdir(parents=True, exist_ok=True)

def pdf_to_text(pdf_path, text_path):
    """Extract text from a PDF with hybrid strategy:
    1. Try pdfminer for selectable text.
    2. For pages with insufficient text, render page via PyMuPDF & OCR with Tesseract.
    Caches output as JSON list of {page, text}.
    """
    if Path(text_path).exists():
        try:
            with open(text_path, "r", encoding="utf-8") as f:
                cached = json.load(f)
            # Basic validation of cache
            if isinstance(cached, list) and all(isinstance(p, dict) and "page" in p for p in cached):
                return cached
        except Exception:
            pass  # fall through to fresh extraction

    page_map = []
    # First pass: pdfminer (fast for text-based PDFs)
    try:
        raw_text = extract_text(pdf_path)
        miner_pages = raw_text.split("\f")
    except Exception:
        miner_pages = []

    doc = None
    if OCR_AVAILABLE:
        try:
            doc = fitz.open(pdf_path)  # type: ignore[attr-defined]
        except Exception as doc_err:
            print(f"[WARN] PyMuPDF failed, falling back to pdfminer only: {doc_err}")
            doc = None

    total_pages = 0
    if doc is not None:
        total_pages = doc.page_count
    elif miner_pages:
        total_pages = len(miner_pages)
    else:
        raise RuntimeError("Unable to read PDF content from PDF.")

    for page_index in range(total_pages):
        page_no = page_index + 1
        mined = miner_pages[page_index].strip() if page_index < len(miner_pages) else ""
        # Heuristic: if mined text is too short (<30 chars), attempt OCR
        if len(mined) < 30 and doc is not None and OCR_AVAILABLE:
            try:
                page = doc.load_page(page_index)
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x for better OCR resolution
                img_bytes = pix.tobytes("png")
                img = Image.open(io.BytesIO(img_bytes))
                ocr_text = pytesseract.image_to_string(img)
                combined = (mined + "\n" + ocr_text).strip()
                mined = combined if combined else mined
            except Exception as ocr_err:
                print(f"[WARN] OCR failed on page {page_no}: {ocr_err}")
        page_map.append({"page": page_no, "text": mined})

    # Filter empty pages but keep order
    page_map = [p for p in page_map if p.get("text", "").strip()]

    if doc is not None:
        doc.close()

    with open(text_path, "w", encoding="utf-8") as f:
        json.dump(page_map, f)
    return page_map

def chunk_text(page_map, chunk_size=1000, overlap=150):
    def _clean_line(line: str) -> str:
        # remove page numbers and common header/footer artifacts
        line = re.sub(r"^\s*Page\s+\d+\s*(of\s*\d+)?\s*$", "", line, flags=re.IGNORECASE)
        line = re.sub(r"^\s*\d+\s*$", "", line)
        return line.strip()

    # Identify repeated header/footer lines to drop
    freq = {}
    for page in page_map:
        for ln in [line.strip() for line in page["text"].splitlines() if line.strip()]:
            freq[ln] = freq.get(ln, 0) + 1
    # Any line appearing on >30% pages considered boilerplate
    threshold = max(2, int(0.3 * max(1, len(page_map))))
    boiler = {ln for ln, c in freq.items() if c >= threshold and len(ln) < 120}

    chunks = []
    for page in page_map:
        # clean lines
        lines = [
            clean
            for clean in (_clean_line(ln) for ln in page["text"].splitlines())
            if clean and clean not in boiler
        ]
        text = " ".join(lines)
        tokens = text.split()
        i = 0
        while i < len(tokens):
            chunk_tokens = tokens[i:i+chunk_size]
            chunk_text = " ".join(chunk_tokens)
            chunks.append({
                "docId": page.get("docId"),
                "page": page["page"],
                "text": chunk_text,
                "section": None
            })
            i += chunk_size - overlap
    return chunks

def embed_chunk(chunk):
    h = hashlib.sha256(chunk["text"].encode("utf-8")).digest()
    return np.frombuffer(h, dtype=np.uint8)[:128].astype(np.float32)

def build_vector_index(docId, chunks):
    index_path = Path(VECTOR_DIR) / f"{docId}.index"
    if index_path.exists():
        return index_path
    embeddings = np.stack([embed_chunk(c) for c in chunks])
    index = faiss.IndexFlatL2(embeddings.shape[1])
    index.add(embeddings)
    faiss.write_index(index, str(index_path))
    with open(Path(VECTOR_DIR) / f"{docId}_chunks.json", "w", encoding="utf-8") as f:
        json.dump(chunks, f)
    return index_path

def search_chunks(docId, query, top_k=5):
    index_path = Path(VECTOR_DIR) / f"{docId}.index"
    chunks_path = Path(VECTOR_DIR) / f"{docId}_chunks.json"
    if not index_path.exists() or not chunks_path.exists():
        return []
    index = faiss.read_index(str(index_path))
    with open(chunks_path, "r", encoding="utf-8") as f:
        chunks = json.load(f)
    q_emb = embed_chunk({"text": query})
    D, I = index.search(q_emb.reshape(1, -1), top_k)
    results = []
    for idx, score in zip(I[0], D[0]):
        if idx < len(chunks):
            c = chunks[idx]
            c["score"] = float(score)
            results.append(c)
    return results

ensure_dirs()


def normalize_quiz_items(items: List, max_items: int) -> List[dict]:
    normalized = []
    seen_questions = set()
    for idx, item in enumerate(items):
        if len(normalized) >= max_items:
            break
        question = ""
        answer = ""
        explanation = ""
        answer_text = ""
        options: List[str] = []
        references = []
        item_id = f"auto-{idx + 1}"
        item_type = "short_answer"
        correct_index = -1

        if isinstance(item, dict):
            question = str(
                item.get("question")
                or item.get("prompt")
                or item.get("stem")
                or item.get("text")
                or item.get("q")
                or ""
            ).strip()
            answer = str(
                item.get("correct_answer")
                or item.get("answer")
                or item.get("correctAnswer")
                or item.get("solution")
                or ""
            ).strip()
            explanation = str(
                item.get("explanation")
                or item.get("rationale")
                or item.get("explain")
                or answer
            ).strip()
            answer_text = answer
            raw_options = item.get("options") or item.get("choices") or item.get("answers")
            if isinstance(raw_options, dict):
                options = [str(v).strip() for v in raw_options.values() if str(v).strip()]
            elif isinstance(raw_options, list):
                options = [str(v).strip() for v in raw_options if str(v).strip()]
            elif isinstance(raw_options, str):
                split_opts = re.split(r"[\n;,]+", raw_options)
                options = [opt.strip() for opt in split_opts if opt.strip()]
            references = item.get("references") if isinstance(item.get("references"), list) else []
            item_id = str(item.get("id") or item_id)
            item_type = str(item.get("type") or item_type)

            if isinstance(item.get("correct_index"), int):
                correct_index = item.get("correct_index")
            elif isinstance(item.get("correctOption"), int):
                correct_index = int(item.get("correctOption"))
            elif isinstance(item.get("correct_option"), int):
                correct_index = int(item.get("correct_option"))

            if options:
                if answer_text:
                    letter_match = re.match(r"^[A-Ha-h]", answer_text)
                    if letter_match:
                        guessed = ord(letter_match.group(0).upper()) - 65
                        if 0 <= guessed < len(options):
                            correct_index = guessed
                            answer_text = options[guessed]
                    if correct_index < 0:
                        for opt_idx, opt in enumerate(options):
                            if answer_text.lower() in opt.lower() or opt.lower() in answer_text.lower():
                                correct_index = opt_idx
                                answer_text = opt
                                break
                elif correct_index >= 0 and correct_index < len(options):
                    answer_text = options[correct_index]
                elif isinstance(item.get("answer_key"), str):
                    letter_match = re.match(r"^[A-Ha-h]", item.get("answer_key"))
                    if letter_match:
                        guessed = ord(letter_match.group(0).upper()) - 65
                        if 0 <= guessed < len(options):
                            correct_index = guessed
                            answer_text = options[guessed]
        else:
            question = str(item).strip()
            explanation = question
            answer_text = question

        if question.lstrip().startswith('{"quiz"'):
            continue
        question = question or f"Question {idx + 1}"
        if not answer_text and explanation:
            answer_text = explanation
        norm_key = question.lower()
        if norm_key and norm_key in seen_questions:
            continue
        seen_questions.add(norm_key)
        normalized.append(
            {
                "id": item_id,
                "type": item_type,
                "question": question[:500],
                "options": options,
                "correct_answer": answer_text or answer,
                "explanation": explanation or answer_text,
                "answer_text": answer_text or answer,
                "correct_index": correct_index,
                "references": references,
            }
        )
    return normalized


def coerce_quiz_from_text(raw_text: str, max_items: int) -> List[dict]:
    if not raw_text:
        return []
    cleaned = raw_text.strip()
    if not cleaned:
        return []

    quizzes: List[dict] = []
    qa_pattern = re.compile(
        r"(?:Q(?:uestion)?\s*\d*[:\-\)]\s*)(.+?)(?:\n+\s*(?:Answer|Explanation|A)\s*[:\-\)]\s*(.+?)(?=\n\s*(?:Q|Question)\b|\Z))",
        re.IGNORECASE | re.DOTALL,
    )
    for match_idx, match in enumerate(qa_pattern.finditer(cleaned)):
        if len(quizzes) >= max_items:
            break
        question = match.group(1).strip()
        answer = (match.group(2) or "").strip()
        if not question:
            continue
        if question.lstrip().startswith('{"quiz"'):
            continue
        quizzes.append(
            {
                "id": f"auto-{match_idx + 1}",
                "type": "short_answer",
                "question": question[:500],
                "options": [],
                "correct_answer": answer,
                "explanation": answer or question,
                "answer_text": answer or question,
                "correct_index": -1,
                "references": [],
            }
        )

    if not quizzes:
        enumerated_pattern = re.compile(
            r"(?:^|\n)\s*(?:Q(?:uestion)?\s*)?(\d+)[\).:\-]\s*(.+?)(?=(?:\n\s*(?:Q(?:uestion)?\s*)?\d+[\).:\-])|\Z)",
            re.IGNORECASE | re.DOTALL,
        )
        blocks = enumerated_pattern.findall(cleaned)
        if not blocks:
            blocks = [(str(idx + 1), part) for idx, part in enumerate(re.split(r"\n{2,}", cleaned)) if part.strip()]

        for enum_idx, (_, block_raw) in enumerate(blocks):
            if len(quizzes) >= max_items:
                break
            block = block_raw.strip()
            if not block:
                continue

            lines = [line.strip() for line in block.splitlines() if line.strip()]
            if not lines:
                continue

            question_lines: List[str] = []
            options: List[str] = []
            answer_hint = ""
            explanation_hint = ""

            for line in lines:
                opt_letter = re.match(r"^(?:Option\s+)?([A-Ha-h])[\).:\-]\s*(.+)", line)
                opt_number = re.match(r"^(?:Option\s+)?([1-9])[\).:\-]\s*(.+)", line)
                if opt_letter:
                    options.append(opt_letter.group(2).strip())
                    continue
                if opt_number:
                    options.append(opt_number.group(2).strip())
                    continue

                ans_match = re.match(r"^(?:Answer|Correct(?: Answer| Option)?|Ans|Solution)\s*[:\-]\s*(.+)", line, re.IGNORECASE)
                if ans_match:
                    answer_hint = ans_match.group(1).strip()
                    continue

                expl_match = re.match(r"^(?:Explanation|Because|Reason|Rationale)\s*[:\-]\s*(.+)", line, re.IGNORECASE)
                if expl_match:
                    explanation_hint = expl_match.group(1).strip()
                    continue

                question_lines.append(line)

            question_text = " ".join(question_lines).strip() if question_lines else lines[0]
            if not question_text:
                question_text = f"Question {len(quizzes) + 1}"
            if question_text.lstrip().startswith('{"quiz"'):
                continue

            correct_index = -1
            answer_text = answer_hint

            if options:
                if answer_hint:
                    letter_match = re.match(r"^[A-Ha-h]", answer_hint)
                    if letter_match:
                        guessed = ord(letter_match.group(0).upper()) - 65
                        if 0 <= guessed < len(options):
                            correct_index = guessed
                            answer_text = options[guessed]
                    if correct_index < 0:
                        for idx_opt, option in enumerate(options):
                            if answer_hint.lower() in option.lower() or option.lower() in answer_hint.lower():
                                correct_index = idx_opt
                                answer_text = option
                                break
                if correct_index == -1 and not answer_text and len(options) == 1:
                    correct_index = 0
                    answer_text = options[0]
            else:
                answer_text = answer_text or explanation_hint

            quizzes.append(
                {
                    "id": f"auto-{len(quizzes) + 1}",
                    "type": "short_answer" if not options else "multiple_choice",
                    "question": question_text[:500],
                    "options": options,
                    "correct_answer": answer_text or "",
                    "explanation": explanation_hint or answer_text or question_text,
                    "answer_text": answer_text or explanation_hint or question_text,
                    "correct_index": correct_index,
                    "references": [],
                }
            )

    if not quizzes and cleaned:
        truncated = cleaned.splitlines()[0].strip()
        quizzes.append(
            {
                "id": "auto-1",
                "type": "short_answer",
                "question": truncated[:500],
                "options": [],
                "correct_answer": "",
                "explanation": cleaned[:500],
                "answer_text": cleaned[:500],
                "correct_index": -1,
                "references": [],
            }
        )

    return quizzes[:max_items]


def normalize_flashcard_items(items: List, max_items: int) -> List[dict]:
    normalized = []
    seen_fronts = set()
    for idx, item in enumerate(items):
        if len(normalized) >= max_items:
            break
        front = ""
        back = ""
        references = []
        card_id = f"auto-{idx + 1}"

        if isinstance(item, dict):
            def _coerce_text(value) -> str:
                if value is None:
                    return ""
                if isinstance(value, (dict, list)):
                    try:
                        return json.dumps(value, ensure_ascii=False)
                    except Exception:
                        return str(value)
                return str(value)

            front = _coerce_text(
                item.get("front")
                or item.get("front_text")
                or item.get("question")
                or item.get("term")
                or item.get("prompt")
                or item.get("title")
                or item.get("heading")
            ).strip()
            back = _coerce_text(
                item.get("back")
                or item.get("answer")
                or item.get("answer_text")
                or item.get("definition")
                or item.get("response")
                or item.get("explanation")
                or item.get("details")
                or item.get("content")
                or item.get("summary")
                or item.get("body")
                or front  # Fallback to front if back is missing
            ).strip()
            references = item.get("references") if isinstance(item.get("references"), list) else []
            card_id = str(item.get("id") or card_id)
        else:
            segment = str(item).strip()
            if ":" in segment:
                parts = segment.split(":", 1)
                front = parts[0].strip()
                back = parts[1].strip()
            else:
                parts = re.split(r"\s*[-–]\s*", segment, maxsplit=1)
                if len(parts) == 2:
                    front = parts[0].strip()
                    back = parts[1].strip()
                else:
                    lines = [ln.strip() for ln in segment.splitlines() if ln.strip()]
                    front = lines[0] if lines else segment
                    back = " ".join(lines[1:]).strip() if len(lines) > 1 else front  # Fallback to front

        front = front or f"Flashcard {idx + 1}"
        if not back:
            back = front  # Ensure back always has content
        if front.lstrip().startswith('{"deck_title"'):
            continue
        norm_front = front.lower()
        if norm_front in seen_fronts:
            continue
        seen_fronts.add(norm_front)
        normalized.append(
            {
                "id": card_id,
                "front": front[:300],
                "back": back[:600],
                "references": references,
            }
        )
    return normalized


def coerce_flashcards_from_text(raw_text: str, max_items: int) -> List[dict]:
    if not raw_text:
        return []
    cleaned = raw_text.strip()
    if not cleaned:
        return []

    cards: List[dict] = []
    pair_pattern = re.compile(
        r"(?:Term|Question|Card)\s*\d*[:\-\)]\s*(.+?)(?:\n+\s*(?:Definition|Answer|Response|A)\s*[:\-\)]\s*(.+?)(?=\n\s*(?:Term|Question|Card)\b|\Z))",
        re.IGNORECASE | re.DOTALL,
    )
    for match_idx, match in enumerate(pair_pattern.finditer(cleaned)):
        if len(cards) >= max_items:
            break
        front = match.group(1).strip()
        back = (match.group(2) or "").strip()
        if not front or not back:
            continue
        cards.append(
            {
                "id": f"auto-{match_idx + 1}",
                "front": front[:300],
                "back": back[:600] or front[:600],
                "references": [],
            }
        )

    if not cards:
        lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
        for idx, line in enumerate(lines):
            if len(cards) >= max_items:
                break
            if ":" in line:
                front, back = [part.strip() for part in line.split(":", 1)]
            else:
                parts = re.split(r"\s*[-–]\s*", line, maxsplit=1)
                if len(parts) == 2:
                    front, back = parts[0].strip(), parts[1].strip()
                else:
                    front, back = line, ""
            if not back:
                continue
            cards.append(
                {
                    "id": f"auto-{idx + 1}",
                    "front": front[:300] or f"Flashcard {idx + 1}",
                    "back": back[:600],
                    "references": [],
                }
            )

    if not cards and cleaned:
        lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
        if len(lines) >= 2:
            cards.append(
                {
                    "id": "auto-1",
                    "front": lines[0][:300],
                    "back": " ".join(lines[1:])[:600],
                    "references": [],
                }
            )

    return cards[:max_items]

# ---------- Models ----------
class Topic(BaseModel):
    id: str
    name: str
    parentId: Optional[str] = None


class Citation(BaseModel):
    title: str
    url: Optional[str] = None
    chunkId: Optional[str] = None


class ChatRequest(BaseModel):
    sessionId: str
    message: str
    topicIds: List[str]
    mode: str  # "explain" | "quiz" | "flashcards"


class ChatResponse(BaseModel):
    answer: str
    citations: List[Citation] = []
    followups: List[str] = []
    usage: Optional[dict] = None


class QuizItem(BaseModel):
    id: str
    stem: str
    options: List[str]
    correctIndex: int
    explain: Optional[str] = None
    source: Optional[str] = None


# ---------- AWS and DB ----------
REGION = os.getenv("AWS_REGION", "ap-south-1")
LOGS_BUCKET = os.getenv("LOGS_BUCKET", "da1-logs")

DB_HOST = os.getenv("DB_HOST", "")
DB_USER = os.getenv("DB_USER", "")
DB_PASS = os.getenv("DB_PASS", "")
DB_NAME = os.getenv("DB_NAME", "exam")

ENGINE = None
if DB_HOST and DB_USER:
    encoded_pw = quote_plus(DB_PASS or "")
    print(f"DB: host={DB_HOST}, user={DB_USER}, pw_set={bool(DB_PASS)}, db={DB_NAME}")
    ENGINE = create_engine(
        f"mysql+pymysql://{DB_USER}:{encoded_pw}@{DB_HOST}/{DB_NAME}",
        pool_pre_ping=True,
        pool_recycle=3600,
    )
    print(f"DB: Engine initialized for {DB_HOST}/{DB_NAME}")
else:
    print("DB: No credentials provided; persistence routes will error if called.")


@app.get("/health")
def health():
    try:
        if not ENGINE:
            return {"status": "no-engine"}
        with ENGINE.begin() as conn:
            conn.execute(text("SELECT 1"))
        llm = bool(gemini_client)
        return {"status": "ok", "llm_ready": llm, "model": GEMINI_MODEL if llm else None}
    except Exception as e:
        return {"status": "db-error", "detail": str(e)}


# ---------- Routes ----------








@app.post("/attempts/save")
def save_attempt(userId: str = Form(...), topicId: str = Form(...), score: int = Form(...), total: int = Form(...)):
    if not ENGINE:
        return {"ok": False, "error": "db-not-configured"}
    try:
        with ENGINE.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO quiz_attempts(user_id, topic_id, score, total) "
                    "VALUES (:u,:t,:s,:tot)"
                ),
                {"u": userId, "t": topicId, "s": score, "tot": total},
            )
        return {"ok": True}
    except Exception as err:
        print(f"[WARN] save_attempt failed: {err}")
        return {"ok": False, "error": "db-write-failed"}


@app.get("/profile/{userId}")
def profile(userId: str):
    if not ENGINE:
        return {"quizzes": 0, "accuracy": 0, "streak": 0}
    try:
        with ENGINE.begin() as conn:
            row = conn.execute(
                text(
                    "SELECT COUNT(*) AS quizzes, "
                    "COALESCE(ROUND(AVG(score * 100 / NULLIF(total,0))),0) AS accuracy "
                    "FROM quiz_attempts WHERE user_id=:u"
                ),
                {"u": userId},
            ).mappings().first()
        return {"quizzes": int(row["quizzes"]), "accuracy": int(row["accuracy"]), "streak": 0}
    except Exception as err:
        print(f"[WARN] profile lookup failed: {err}")
        return {"quizzes": 0, "accuracy": 0, "streak": 0}


def presign_asset_upload(filename: str):
    if not filename:
        raise HTTPException(status_code=400, detail="filename is required")
    # Local file path for upload
    file_path = Path(STORAGE_DIR) / "user-uploads" / filename
    file_path.parent.mkdir(parents=True, exist_ok=True)
    # Return a dummy local URL for upload
    url = f"/storage/user-uploads/{filename}"
    return {"url": url, "fields": {}}


# ---------- PDF Upload Endpoint ----------

@app.post("/api/upload")
async def upload_pdf(userId: str = Form(None), file: UploadFile = File(...)):
    # Default userId if not provided
    if not userId or userId.strip() == "":
        userId = "user-123"
    docId = str(uuid.uuid4())
    user_dir = Path(STORAGE_DIR) / userId / docId
    user_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = user_dir / "raw.pdf"
    with open(pdf_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    text_path = user_dir / "text.json"
    try:
        page_map = pdf_to_text(str(pdf_path), str(text_path))
        for p in page_map:
            p["docId"] = docId
        chunks = chunk_text(page_map)
        build_vector_index(docId, chunks)
        return {"docId": docId, "title": file.filename, "pages": len(page_map), "extractedChars": sum(len(p['text']) for p in page_map)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Cannot proceed: PDF text unavailable. Error: {str(e)}")


@app.post("/api/upload-and-quiz")
async def upload_and_quiz(
    userId: str = Form(None),
    file: UploadFile = File(...),
    count: int = Form(5),
    difficulty: str = Form("medium"),
):
    """Single-call convenience: upload PDF, extract (with OCR), build index, and generate quiz."""
    if not gemini_client:
        raise HTTPException(status_code=500, detail="Gemini API not configured")
    if not userId or userId.strip() == "":
        userId = "user-123"
    docId = str(uuid.uuid4())
    user_dir = Path(STORAGE_DIR) / userId / docId
    user_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = user_dir / "raw.pdf"
    with open(pdf_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    text_path = user_dir / "text.json"
    try:
        page_map = pdf_to_text(str(pdf_path), str(text_path))
        for p in page_map:
            p["docId"] = docId
        chunks = chunk_text(page_map)
        build_vector_index(docId, chunks)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"PDF processing failed: {e}")

    # Generate quiz immediately using existing logic
    try:
        # Reuse a slice of chunks for context
        context_chunks = chunks[:10]
        context = "\n\n".join([f"[Page {c['page']}]: {c['text']}" for c in context_chunks])
        system = (
            "You are PDFStudyAssistant. Generate helpful quiz questions from the provided PDF excerpts. "
            "Return JSON with a `quiz` array of objects containing question text, answer, explanation, and page references. "
            "Prefer multiple-choice when possible; include answer and brief rationale."
        )
        prompt = (
            f"{system}\n\nPDF Content:\n{context}\n\nGenerate {count} {difficulty} difficulty questions focused on key concepts."
        )
        model = gemini_client.GenerativeModel(GEMINI_MODEL)
        response = model.generate_content(
            prompt,
            generation_config={"temperature": 0.6, "max_output_tokens": 2000},
        )
        result_text = getattr(response, "text", "")
        quiz_items: List[dict] = []
        if result_text.strip():
            json_match = re.search(r"\{.*\}", result_text, re.DOTALL)
            if json_match:
                try:
                    parsed = json.loads(json_match.group())
                    if isinstance(parsed, dict) and isinstance(parsed.get("quiz"), list):
                        quiz_items = normalize_quiz_items(parsed["quiz"], count)
                    elif isinstance(parsed, list):
                        quiz_items = normalize_quiz_items(parsed, count)
                except Exception:
                    pass
            if not quiz_items:
                quiz_items = coerce_quiz_from_text(result_text, count)
        return {
            "docId": docId,
            "title": file.filename,
            "pages": len(page_map),
            "quiz": quiz_items,
            "raw": result_text[:1000],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {e}")


# ---------- PDF-Based Chat Endpoint ----------
@app.post("/api/chat")
async def pdf_chat(docId: str = Form(...), query: str = Form(...)):
    if not gemini_client:
        raise HTTPException(status_code=500, detail="Gemini API not configured")
    
    # Retrieve relevant chunks
    chunks = search_chunks(docId, query, top_k=5)
    if not chunks:
        return {
            "answer": "The PDF doesn't contain information about this topic. Please try a different question or upload a relevant PDF.",
            "references": [],
            "suggestions": ["Try asking about content in the PDF", "Upload a different PDF"]
        }
    
    # Build context from chunks
    context = "\n\n".join([f"[Page {c['page']}]: {c['text']}" for c in chunks])
    
    # Call Gemini with PDF context
    system = "You are PDFStudyAssistant. Only use the supplied context from the user's uploaded PDF. Answer concisely and cite page numbers."
    prompt = f"{system}\n\nContext:\n{context}\n\nUser question: {query}\n\nAssistant:"
    
    try:
        model = gemini_client.GenerativeModel(GEMINI_MODEL)
        response = model.generate_content(
            prompt,
            generation_config={"temperature": 0.3, "max_output_tokens": 500}
        )
        answer = extract_text_from_response(response) or "Sorry, no answer was generated."
        print("[DEBUG] /api/chat raw Gemini response:\n", answer)
        # Extract unique pages for references
        pages = list(set([c['page'] for c in chunks]))
        references = [{"page": p, "section": None} for p in pages]
        return {
            "answer": answer,
            "references": references,
            "suggestions": ["Ask another question", "Generate quiz", "Create flashcards"]
        }
    except Exception as e:
        import traceback
        print("[ERROR] /api/chat exception:", e)
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"LLM error: {str(e)}")


# ---------- PDF-Based Quiz Endpoint ----------
QUIZ_PROVIDER = os.getenv("QUIZ_PROVIDER", "gemini")  # "gemini" | "external"
QUIZ_API_URL = os.getenv("QUIZ_API_URL", "")
QUIZ_API_KEY = os.getenv("QUIZ_API_KEY", "")


@app.post("/api/quiz")
async def pdf_quiz(
    docId: str = Form(...),
    count: int = Form(5),
    difficulty: str = Form("medium"),
    qtype: str = Form("auto"),  # mcq|true_false|short_answer|auto
):
    if not gemini_client:
        if QUIZ_PROVIDER != "external":
            raise HTTPException(status_code=500, detail="Quiz provider not configured")
    
    # Retrieve chunks for quiz generation
    chunks = search_chunks(docId, "", top_k=10)
    if not chunks:
        raise HTTPException(status_code=404, detail="No content found in PDF")
    
    # Concatenate a clean text body for optional external API
    full_text = "\n\n".join([c["text"] for c in chunks if c.get("text")])

    # External provider flow
    if QUIZ_PROVIDER == "external" and QUIZ_API_URL:
        try:
            headers = {"Content-Type": "application/json"}
            if QUIZ_API_KEY:
                headers["Authorization"] = f"Bearer {QUIZ_API_KEY}"
            payload = {
                "text": full_text,
                "count": count,
                "difficulty": difficulty,
                "type": qtype,
            }
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(QUIZ_API_URL, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            items = data.get("quiz") if isinstance(data, dict) else data
            quiz_items = normalize_quiz_items(items or [], count)
            return {"quiz": quiz_items}
        except Exception as e:
            print("[ERROR] external quiz provider:", e)
            # fall back to Gemini below

    # Gemini provider (default)
    context = "\n\n".join([f"[Page {c['page']}]: {c['text']}" for c in chunks])
    type_hint = {
        "mcq": "multiple-choice",
        "true_false": "true/false",
        "short_answer": "short answer",
        "auto": "mixed",
    }.get(qtype, "mixed")
    system = (
        "You are PDFStudyAssistant. Generate helpful quiz questions from the provided PDF excerpts. "
        "Return ONLY valid JSON without any markdown formatting or code blocks. "
        "Format: {\"quiz\": [{\"question\": \"text\", \"options\": [\"A\", \"B\", \"C\", \"D\"], \"correct_answer\": \"B\", \"explanation\": \"why\", \"references\": \"Page X\"}]}"
    )
    prompt = (
        f"{system}\n\nPDF Content:\n{context}\n\nGenerate {count} {difficulty} {type_hint} questions focused on key concepts. Return raw JSON only."
    )
    try:
        model = gemini_client.GenerativeModel(GEMINI_MODEL)
        response = model.generate_content(
            prompt,
            generation_config={"temperature": 0.5, "max_output_tokens": 2000}
        )
        result_text = extract_text_from_response(response)
        print("[DEBUG] /api/quiz raw Gemini response:\n", result_text)
        if not result_text:
            return {"quiz": [], "error": "No quiz could be generated from the PDF. Try a different document or adjust parameters."}

        quiz_items: List[dict] = []
        parsed_json = extract_first_json_payload(result_text)

        if parsed_json is not None:
            if isinstance(parsed_json, dict) and isinstance(parsed_json.get("quiz"), list):
                quiz_items = normalize_quiz_items(parsed_json["quiz"], count)
            elif isinstance(parsed_json, list):
                quiz_items = normalize_quiz_items(parsed_json, count)
            elif isinstance(parsed_json, dict):
                quiz_items = normalize_quiz_items(list(parsed_json.values()), count)

        if not quiz_items:
            quiz_items = coerce_quiz_from_text(result_text, count)

        if quiz_items:
            return {"quiz": quiz_items}

        print("[ERROR] /api/quiz: unable to extract questions from response.")
        return {"quiz": [], "error": "Quiz generation failed: unable to interpret the model output."}
    except Exception as e:
        import traceback
        print("[ERROR] /api/quiz exception:", e)
        traceback.print_exc()
        return {"quiz": [], "error": f"Quiz generation error: {str(e)}"}


# ---------- PDF-Based Flashcards Endpoint ----------
@app.post("/api/flashcards")
async def pdf_flashcards(docId: str = Form(...), count: int = Form(10)):
    if not gemini_client:
        raise HTTPException(status_code=500, detail="Gemini API not configured")
    
    # Retrieve chunks for flashcard generation
    chunks = search_chunks(docId, "", top_k=15)
    if not chunks:
        raise HTTPException(status_code=404, detail="No content found in PDF")
    
    context = "\n\n".join([f"[Page {c['page']}]: {c['text']}" for c in chunks])
    
    system = (
        "You are PDFStudyAssistant. Generate helpful study flashcards from the provided PDF excerpts. "
        "Return ONLY valid JSON without any markdown formatting or code blocks. "
        "Format: {\"deck_title\": \"title\", \"cards\": [{\"front\": \"question/term\", \"back\": \"answer/definition\"}]}"
    )
    prompt = (
        f"{system}\n\nPDF Content:\n{context}\n\nCreate {count} concise flashcards that summarize the essential points. Return raw JSON only."
    )
    
    try:
        model = gemini_client.GenerativeModel(GEMINI_MODEL)
        response = model.generate_content(
            prompt,
            generation_config={"temperature": 0.5, "max_output_tokens": 2000}
        )
        # Defensive: check for valid text output
        result_text = extract_text_from_response(response)
        print("[DEBUG] /api/flashcards raw Gemini response:\n", result_text)
        if not result_text:
            return {"deck_title": "Flashcards", "cards": [], "error": "No flashcards could be generated from the PDF. Try a different document or ask a different question."}

        cards: List[dict] = []
        deck_title = "Flashcards from PDF"

        parsed_json = extract_first_json_payload(result_text)

        if parsed_json is not None:
            if isinstance(parsed_json, dict):
                potential_cards: List[dict] = []
                if isinstance(parsed_json.get("cards"), list):
                    potential_cards = parsed_json["cards"]
                elif any(isinstance(v, list) for v in parsed_json.values()):
                    for value in parsed_json.values():
                        if isinstance(value, list):
                            potential_cards.extend(value)
                else:
                    potential_cards = list(parsed_json.values())
                deck_title = str(parsed_json.get("deck_title") or deck_title)
                cards = normalize_flashcard_items(potential_cards, count)
            elif isinstance(parsed_json, list):
                cards = normalize_flashcard_items(parsed_json, count)

        if not cards:
            cards = coerce_flashcards_from_text(result_text, count)

        if cards:
            return {"deck_title": deck_title, "cards": cards}

        print("[ERROR] /api/flashcards: unable to extract cards from response.")
        return {"deck_title": "Flashcards", "cards": [], "error": "Flashcard generation failed: unable to interpret the model output."}
    except Exception as e:
        import traceback
        print("[ERROR] /api/flashcards exception:", e)
        traceback.print_exc()
        return {"deck_title": "Flashcards", "cards": [], "error": f"Flashcard generation error: {str(e)}"}


# ---------- Optional: DB-only helpers ----------
def retrieve_context(conn, topic_ids: List[str], message: str) -> List[dict]:
    kw = f"%{message[:64]}%"
    ctx: List[dict] = []

    if topic_ids:
        rows = conn.execute(
            text("SELECT id, text FROM questions WHERE topic_id IN :tids ORDER BY difficulty LIMIT 3"),
            {"tids": tuple(topic_ids)},
        ).mappings().all()
        for r in rows:
            ctx.append({"type": "q", "id": r["id"], "title": f"Q{r['id']}", "text": r["text"], "source": None})

    try:
        rows = conn.execute(
            text("SELECT id, title, content, source FROM notes WHERE content LIKE :kw ORDER BY id DESC LIMIT 3"),
            {"kw": kw},
        ).mappings().all()
        for r in rows:
            ctx.append({"type": "n", "id": r["id"], "title": r["title"], "text": r["content"], "source": r.get("source")})
    except Exception:
        pass

    return ctx


def compose_db_answer(ctx: List[dict], user_q: str) -> Tuple[str, List[dict], List[str]]:
    if not ctx:
        ans = f"Quick guidance: {user_q}. Practice a few MCQs in this topic and review core definitions."
        return ans, [], ["Give 3 MCQs", "Explain with example", "Create flashcards"]

    lead = ctx[0]["text"]
    ans_lines = [lead]
    if len(ctx) > 1:
        ans_lines.append("Also useful:")
        for c in ctx[1:3]:
            snippet = c["text"][:140].strip().replace("\n", " ")
            ans_lines.append(f"- {c['title']}: {snippet}…")

    citations = [{"title": c["title"], "chunkId": str(c["id"]), "url": c.get("source")} for c in ctx[:3]]
    followups = ["Give 3 MCQs", "Explain with example", "Create flashcards"]
    return "\n".join(ans_lines), citations, followups


# ---------- Run server ----------
if __name__ == "__main__":
    import uvicorn
    ensure_dirs()
    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="info")

