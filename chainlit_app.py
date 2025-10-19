import os
import json
import uuid
from pathlib import Path

import chainlit as cl
from chainlit.input_widget import Select, Switch  
from dotenv import load_dotenv
from openai import OpenAI
import PyPDF2
from PIL import Image
import pytesseract
from serpapi import GoogleSearch

from utilities import Utilities
from sales_data import SalesData
from terminal_colors import TerminalColors as tc
from discussion_store import DiscussionStore

# ─── Windows-only: set Tesseract path if needed ───────────────────────────────
if os.name == "nt":
    pytesseract.pytesseract.tesseract_cmd = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"

# ─── Config & clients ─────────────────────────────────────────────────────────
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SERPAPI_KEY    = os.getenv("SERPAPI_API_KEY")
MODEL          = os.getenv("MODEL_DEPLOYMENT_NAME", "gpt-4o-mini")
client         = OpenAI(api_key=OPENAI_API_KEY)

utils  = Utilities()
sd     = SalesData(utils)
store  = DiscussionStore()  # discussions.db

INSTR_FILE  = "instructions/data_analyst_powerbi.txt"
system_text = utils.load_instructions(INSTR_FILE)

# Preload DB schema to help the model write SQL
try:
    DB_INFO = sd.get_database_info_sync()
except Exception as e:
    DB_INFO = ""
    print(f"{tc.RED}[Chainlit] DB schema load failed: {e}{tc.RESET}")

# ─── Tools (function calling) ─────────────────────────────────────────────────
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
]

# ─── Helpers ──────────────────────────────────────────────────────────────────
def load_json_file(path: Path) -> str:
    data = json.load(open(path, encoding="utf-8"))
    return json.dumps(data, indent=2)

def extract_text_from_pdf(path: Path) -> str:
    reader = PyPDF2.PdfReader(str(path))
    return "\n".join(p.extract_text() or "" for p in reader.pages)

def ocr_image(path: Path) -> str:
    img = Image.open(path)
    return pytesseract.image_to_string(img)

def prepare_file_content(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".json":
        return f"Power BI JSON:\n```json\n{load_json_file(path)}\n```"
    if ext in (".png", ".jpg", ".jpeg"):
        return f"OCR’d screenshot text:\n{ocr_image(path)}"
    if ext == ".pdf":
        return f"PDF text:\n{extract_text_from_pdf(path)}"
    if ext in (".csv", ".md"):
        txt = open(path, encoding="utf-8").read()
        return f"Table data:\n```csv\n{txt}\n```"
    raise ValueError("Unsupported file type")

def search_web(query: str, num_results: int = 5) -> str:
    params = {"engine": "google", "q": query, "api_key": SERPAPI_KEY, "num": num_results}
    search = GoogleSearch(params)
    results = search.get_dict().get("organic_results", [])[:num_results]
    simplified = [{"title": r.get("title"), "link": r.get("link"), "snippet": r.get("snippet")} for r in results]
    return json.dumps(simplified, indent=2)

# ─── Sidebar (Chat Settings) ──────────────────────────────────────────────────
PLACEHOLDER = "— Pick a conversation —"
NO_SESSIONS = "(no saved conversations yet)"

async def refresh_sidebar():
    """Build the left panel with recent conversations and a 'new chat' toggle."""
    sessions = store.list_sessions(limit=30)

    # Build labels-only + internal mapping label -> session_id
    labels = []
    id_map = {}
    for s in sessions:
        label = f"{(s['last_at'] or '')[:16]} • {s['title']} ({s['count']})"
        labels.append(label)
        id_map[label] = s["session_id"]

    cl.user_session.set("session_id_map", id_map)

    if labels:
        values = [PLACEHOLDER] + labels
        help_text = "Load a saved conversation"
    else:
        values = [PLACEHOLDER, NO_SESSIONS]
        help_text = "No saved conversations yet"

    # Legacy-safe widgets (id=..., initial_index required on some builds)
    await cl.ChatSettings([
        Select(
            id="session_select",
            label="Conversations",
            values=values,
            initial_index=0,           # keep placeholder selected
            description=help_text
        ),
        Switch(
            id="new_conversation",
            label="🆕 New conversation",
            initial=False,
            description="Start a fresh chat"
        ),
    ]).send()

async def render_history(history):
    """Render a session's history to the chat UI (Chainlit won't auto-show it)."""
    for m in history:
        if m["role"] == "user":
            await cl.Message(author="You", content=m["content"]).send()
        elif m["role"] == "assistant":
            await cl.Message(content=m["content"]).send()

# ─── Lifecycle ────────────────────────────────────────────────────────────────
@cl.on_chat_start
async def on_start():
    cl.user_session.set("messages", [{"role": "system", "content": system_text}])
    cl.user_session.set("session_id", str(uuid.uuid4()))
    await refresh_sidebar()
    await cl.Message(
        content="👋 Welcome! Upload a file or ask a question. Use the parameter panel to load past chats or toggle **New conversation**."
    ).send()

@cl.on_settings_update
async def on_settings_update(settings: dict):
    try:
        # New conversation toggle
        if settings.get("new_conversation") is True:
            cl.user_session.set("session_id", str(uuid.uuid4()))
            cl.user_session.set("messages", [{"role": "system", "content": system_text}])
            await cl.Message(content="🆕 New conversation started.").send()
            await refresh_sidebar()
            return

        # Read only our id, never any legacy "Select" key
        picked = settings.get("session_select")
        if not picked or picked in (PLACEHOLDER, NO_SESSIONS):
            return

        id_map = cl.user_session.get("session_id_map") or {}
        sid = id_map.get(picked)
        if not sid:
            # Defensive fallback: some builds may return the id directly
            sid = picked if isinstance(picked, str) and len(picked) > 10 else None
        if not sid:
            return  # invalid selection → ignore silently

        # Load & rebuild state
        history = store.get_session_messages(sid)
        msgs = [{"role": "system", "content": system_text}]
        for m in history:
            msgs.append({"role": m["role"], "content": m["content"]})

        cl.user_session.set("messages", msgs)
        cl.user_session.set("session_id", sid)

        await cl.Message(content="✅ Loaded conversation").send()
        await render_history(history)

    except Exception as e:
        # swallow to avoid the UI showing the exception as a red bubble
        print("[on_settings_update] swallowed error:", repr(e))

@cl.on_message
async def main(message: cl.Message):
    msgs = cl.user_session.get("messages")
    session_id = cl.user_session.get("session_id")

    # Slash command to reset (optional quick action)
    if message.content and message.content.strip().lower() in ("/new", "/reset"):
        cl.user_session.set("session_id", str(uuid.uuid4()))
        cl.user_session.set("messages", [{"role": "system", "content": system_text}])
        await cl.Message(content="🧹 Conversation reset.").send()
        await refresh_sidebar()
        return

    # File uploads
    if message.elements:
        for elem in message.elements:
            if hasattr(elem, "path"):
                file_path = Path(elem.path)
                try:
                    file_content = prepare_file_content(file_path)
                    await cl.Message(content=f"📄 Uploaded `{file_path.name}`").send()
                    msgs.append({"role": "user", "content": file_content})
                    store.add_message(session_id, "user", file_content)
                except Exception as e:
                    await cl.Message(content=f"{tc.RED}Failed to read `{file_path.name}`: {e}{tc.RESET}").send()

    # Text input
    if message.content:
        msgs.append({"role": "user", "content": message.content})
        store.add_message(session_id, "user", message.content)

    # Build messages for the model
    full_msgs = msgs.copy()
    if DB_INFO:
        full_msgs.insert(1, {"role": "system", "content": f"SQLite schema & distincts:\n{DB_INFO}"})

    # First call (allow tools)
    response = client.chat.completions.create(
        model=MODEL,
        messages=full_msgs,
        functions=FUNCTIONS,
        function_call="auto"
    )
    m = response.choices[0].message

    # Tool routing
    if m.function_call:
        name = m.function_call.name
        args = json.loads(m.function_call.arguments or "{}")

        if name == "async_fetch_sales_data_using_sqlite_query":
            query = args.get("sqlite_query", "")
            await cl.Message(content=f"🛰️ Running SQL:\n```sql\n{query}\n```").send()
            result = sd.fetch_sales_data_sync(query)

        elif name == "search_web":
            q = args.get("query", "")
            n = int(args.get("num_results", 5))
            await cl.Message(content=f"🌐 Searching web for: **{q}**").send()
            result = search_web(q, n)

        else:
            result = json.dumps({"error": f"Unknown function {name}"})

        # Return function result to the model
        msgs.append({"role": "assistant", "content": None, "function_call": m.function_call})
        msgs.append({"role": "function", "name": name, "content": result})

        followup = client.chat.completions.create(
            model=MODEL,
            messages=msgs,
            functions=FUNCTIONS
        )
        answer = followup.choices[0].message.content or ""
    else:
        answer = m.content or ""

    # Send + persist assistant answer
    msgs.append({"role": "assistant", "content": answer})
    store.add_message(session_id, "assistant", answer)
    cl.user_session.set("messages", msgs)

    await cl.Message(content=answer).send()
    # refresh sidebar to update ordering/counts (and avoid any rogue value)
    await refresh_sidebar()
