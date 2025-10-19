import os
import json
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI
import PyPDF2
from PIL import Image
import pytesseract

# ─── Load environment & init OpenAI ─────────────────────────────────
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL          = os.getenv("MODEL_DEPLOYMENT_NAME", "gpt-4o-mini")
client = OpenAI(api_key=OPENAI_API_KEY)

# ─── Load system instructions ────────────────────────────────────────
from utilities import Utilities
utils = Utilities()
INSTR_FILE = "instructions/data_analyst_powerbi.txt"
instructions = utils.load_instructions(INSTR_FILE)
system_msg = {"role": "system", "content": instructions}

# ─── File ingestion helpers ─────────────────────────────────────────
def load_json_file(path: Path) -> str:
    data = json.load(open(path, encoding="utf-8"))
    return json.dumps(data, indent=2)

def extract_text_from_pdf(path: Path) -> str:
    reader = PyPDF2.PdfReader(str(path))
    texts = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(texts)

def ocr_image(path: Path) -> str:
    img = Image.open(path)
    return pytesseract.image_to_string(img)

# ─── Streamlit UI ────────────────────────────────────────────────────
st.set_page_config(page_title="Power BI Data Analyst", layout="wide")
st.title("🖥️ Power BI Data Analyst Agent")

# Sidebar inputs
st.sidebar.header("Upload Dashboard or Ask a Question")
uploaded_file = st.sidebar.file_uploader(
    "Choose a file", type=["json","png","jpg","jpeg","pdf","csv","md"]
)
user_query = st.sidebar.text_input("Or type your question:")

if st.sidebar.button("Submit"):
    # Build user message
    if uploaded_file is not None:
        ext = Path(uploaded_file.name).suffix.lower()
        tmp_path = Path("temp_") / uploaded_file.name
        tmp_path.parent.mkdir(exist_ok=True)
        with open(tmp_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        if ext == ".json":
            payload = load_json_file(tmp_path)
            header = f"Here is my Power BI report JSON:\n```json\n{payload}\n```"
        elif ext in (".png",".jpg",".jpeg"):  # OCR image
            header = f"Dashboard screenshot OCR text:\n{ocr_image(tmp_path)}"
        elif ext == ".pdf":
            header = f"PDF text:\n{extract_text_from_pdf(tmp_path)}"
        else:  # csv or md
            content = open(tmp_path, encoding="utf-8").read()
            header = f"Table data:\n```csv\n{content}\n```"
        if user_query:
            user_content = header + "\n\n" + user_query
        else:
            user_content = header
    else:
        user_content = user_query

    # Ensure there's something to send
    if not user_content:
        st.sidebar.error("Please upload a file or enter a question.")
    else:
        # Display chat
        chat_placeholder = st.empty()
        chat_placeholder.markdown("**Agent** is typing...")

        # Call OpenAI streaming
        response = client.chat.completions.create(
            model=MODEL,
            messages=[system_msg, {"role":"user","content":user_content}],
            stream=True
        )

        output = ""
        for chunk in response:
            delta = chunk.choices[0].delta
            if hasattr(delta, "content") and delta.content:
                output += delta.content
                chat_placeholder.markdown(output)
        # Cleanup temp file
        if uploaded_file:
            tmp_path.unlink()

