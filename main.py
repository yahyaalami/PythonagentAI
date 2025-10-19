# main.py
import os
import json
from pathlib import Path
import uuid

import PyPDF2
from PIL import Image
import pytesseract
from serpapi import GoogleSearch
from openai import OpenAI
from openai import APIConnectionError, APIStatusError, BadRequestError, RateLimitError
from dotenv import load_dotenv

from utilities import Utilities
from terminal_colors import TerminalColors as tc
from sales_data import SalesData
from memory_store import MemoryStore
from discussion_store import DiscussionStore

# ─── Configure Tesseract on Windows ─────────────────────────────
if os.name == "nt":
    pytesseract.pytesseract.tesseract_cmd = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"

# ─── Load config ────────────────────────────────────────────────
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SERPAPI_KEY    = os.getenv("SERPAPI_API_KEY")
MODEL          = (os.getenv("MODEL_DEPLOYMENT_NAME") or "gpt-5").strip()

# OpenAI client with finite timeout & few retries
client = OpenAI(api_key=OPENAI_API_KEY, timeout=30.0, max_retries=1)
utils  = Utilities()

# Memory + DB helpers
memory = MemoryStore(utils)
sd = SalesData(utils)

# NEW: discussions DB
store = DiscussionStore()
session_id = str(uuid.uuid4())

# ─── Small compat shim for token/sampling params ─────────────────
def compat_kwargs(model: str, max_tokens: int | None = None, temperature: float | None = None) -> dict:
    """
    Build kwargs compatible with the target model family.
    - gpt-5-* : use max_completion_tokens, OMIT temperature (some endpoints reject it).
    - others  : use max_tokens and allow temperature.
    """
    m = (model or "").lower()
    kw: dict = {}
    if m.startswith("gpt-5"):
        if max_tokens is not None:
            kw["max_completion_tokens"] = max_tokens
        # Omit temperature/top_p/etc. if unsupported
    else:
        if max_tokens is not None:
            kw["max_tokens"] = max_tokens
        if temperature is not None:
            kw["temperature"] = temperature
    return kw

# Load DB schema info
try:
    DB_INFO = sd.get_database_info_sync()
except Exception as e:
    print(f"{tc.RED}DB schema load failed: {e}{tc.RESET}")
    DB_INFO = ""

# System prompt
INSTR_FILE = "instructions/data_analyst_powerbi.txt"
system_msg = {"role": "system", "content": utils.load_instructions(INSTR_FILE)}

print(f"{tc.GREEN}Power BI Data Analyst Agent ready!{tc.RESET}")
print(f"{tc.PURPLE}Session ID: {session_id}{tc.RESET}")
print(f"{tc.PURPLE}Using model: {MODEL}{tc.RESET}")

# Tools for function calling
FUNCTIONS = [
    {
        "name": "async_fetch_sales_data_using_sqlite_query",
        "description": "Run an arbitrary SQL SELECT against the sales database",
        "parameters": {
            "type": "object",
            "properties": {
                "sqlite_query": {"type": "string", "description": "An SQL SELECT statement"}
            },
            "required": ["sqlite_query"],
        },
    },
    {
        "name": "search_web",
        "description": "Perform a Google search via SerpAPI and return top results",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query string"},
                "num_results": {"type": "integer", "description": "Number of results to return", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "save_memory",
        "description": "Store a short, long-lived fact about the user/project/preferences for future use.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Single-sentence fact to remember."},
                "tags": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["text"],
        },
    },
]

# ─── File ingestion helpers ──────────────────────────────────────
def load_json_file(path: str) -> str:
    data = json.load(open(path, encoding="utf-8"))
    return json.dumps(data, indent=2)

def extract_text_from_pdf(path: str) -> str:
    reader = PyPDF2.PdfReader(path)
    return "\n".join(page.extract_text() or "" for page in reader.pages)

def ocr_image(path: str) -> str:
    img = Image.open(path)
    return pytesseract.image_to_string(img)

def search_web(query: str, num_results: int = 5) -> str:
    if not SERPAPI_KEY:
        return json.dumps({"error": "SERPAPI_API_KEY missing"})
    params = {"engine": "google", "q": query, "api_key": SERPAPI_KEY, "num": num_results}
    search = GoogleSearch(params)
    results = search.get_dict().get("organic_results", [])[:num_results]
    simplified = [
        {"title": r.get("title"), "link": r.get("link"), "snippet": r.get("snippet")}
        for r in results
    ]
    return json.dumps(simplified, indent=2)

# ─── Main loop ────────────────────────────────────────────────────
chat_history = []

while True:
    raw = input(f"\n{tc.GREEN}Query or file:path (or '/new' or 'exit'):{tc.RESET} ").strip()
    if raw.lower() in ("exit", "quit"):
        print(f"\n{tc.GREEN}Goodbye!{tc.RESET}")
        break

    # Restart conversation (new session)
    if raw.lower() in ("/new", "session:new"):
        session_id = str(uuid.uuid4())
        chat_history = []
        print(f"{tc.PURPLE}Started new session: {session_id}{tc.RESET}")
        continue

    # Manual memory save
    if raw.lower().startswith("remember:"):
        text = raw.split(":", 1)[1].strip()
        memory.add(text, tags=["manual"])
        store.add_message(session_id, "user", raw)  # log this command
        print(f"{tc.GREEN}Saved to memory: {text}{tc.RESET}")
        continue

    # Prepare user content
    p = Path(raw.replace("file:", "", 1).strip())
    if raw.startswith("file:") or p.exists():
        fp = raw.replace("file:", "", 1).strip()
        ext = Path(fp).suffix.lower()
        try:
            if ext == ".json":
                c = load_json_file(fp)
                user_content = f"Here is my Power BI JSON:\n```json\n{c}\n```"
            elif ext in (".png", ".jpg", ".jpeg"):
                t = ocr_image(fp)
                user_content = f"OCR’d screenshot text:\n{t}"
            elif ext == ".pdf":
                t = extract_text_from_pdf(fp)
                user_content = f"PDF text:\n{t}"
            elif ext in (".csv", ".md"):
                txt = open(fp, encoding="utf-8").read()
                user_content = f"Table data:\n```csv\n{txt}\n```"
            else:
                print(f"{tc.RED}Unsupported file type: {ext}{tc.RESET}")
                continue
        except Exception as e:
            print(f"{tc.RED}Failed to read {fp}: {e}{tc.RESET}")
            continue
    else:
        user_content = raw

    # Add user message to history and DB
    chat_history.append({"role": "user", "content": user_content})
    store.add_message(session_id, "user", user_content)  # log

    # Recall memory
    recalled = memory.search(user_content, top_k=5)
    mem_text = "\n".join(f"- {m['text']} (score={m['score']})" for m in recalled)

    # Build messages for API
    messages = [system_msg]
    if mem_text:
        messages.append({"role": "system", "content": f"Relevant long-term memory:\n{mem_text}"})
    if DB_INFO:
        messages.append({"role": "system", "content": f"SQLite schema & distincts:\n{DB_INFO}"})
    messages += chat_history

    # Call model (FIRST CALL)
    try:
        print("[LLM] first call…")
        resp1 = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            functions=FUNCTIONS,
            function_call="auto",
            **compat_kwargs(MODEL, max_tokens=500, temperature=0.2)
        )
    except (APIConnectionError, APIStatusError, RateLimitError, BadRequestError) as e:
        print(f"{tc.RED}OpenAI call failed: {getattr(e, 'message', repr(e))}{tc.RESET}")
        continue
    except Exception as e:
        print(f"{tc.RED}Unexpected OpenAI error: {repr(e)}{tc.RESET}")
        continue

    msg1 = resp1.choices[0].message

    # Handle function calls
    if getattr(msg1, "function_call", None):
        name = msg1.function_call.name
        args = json.loads(msg1.function_call.arguments or "{}")

        if name == "async_fetch_sales_data_using_sqlite_query":
            sql = args.get("sqlite_query", "")
            print(f"{tc.PURPLE}📡 Running SQL: {sql}{tc.RESET}")
            result = sd.fetch_sales_data_sync(sql)

        elif name == "search_web":
            q = args.get("query", "")
            n = int(args.get("num_results", 5))
            print(f"{tc.PURPLE}🌐 Searching web: {q}{tc.RESET}")
            result = search_web(q, n)

        elif name == "save_memory":
            text = args.get("text", "").strip()
            tags = args.get("tags") or []
            if text:
                memory.add(text, tags=tags)
            result = json.dumps({"status": "saved", "text": text, "tags": tags})

        else:
            result = json.dumps({"error": f"Unknown function {name}"})

        # Append function result
        messages.append({"role": "assistant", "content": None, "function_call": msg1.function_call})
        messages.append({"role": "function", "name": name, "content": result})

        # Call model (FOLLOW-UP)
        try:
            print("[LLM] follow-up call…")
            resp2 = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                functions=FUNCTIONS,
                **compat_kwargs(MODEL, max_tokens=700, temperature=0.2)
            )
            final = resp2.choices[0].message.content or ""
        except (APIConnectionError, APIStatusError, RateLimitError, BadRequestError) as e:
            print(f"{tc.RED}OpenAI follow-up failed: {getattr(e, 'message', repr(e))}{tc.RESET}")
            continue
        except Exception as e:
            print(f"{tc.RED}Unexpected OpenAI follow-up error: {repr(e)}{tc.RESET}")
            continue
    else:
        final = msg1.content or ""

    # Print and store assistant reply
    print(f"\n{tc.BLUE}{final}{tc.RESET}")
    chat_history.append({"role": "assistant", "content": final})
    store.add_message(session_id, "assistant", final)  # log
