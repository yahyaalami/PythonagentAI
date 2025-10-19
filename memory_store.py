import json
from pathlib import Path
from typing import List, Dict, Optional
import numpy as np
from openai import OpenAI
from utilities import Utilities

EMBED_MODEL = "text-embedding-3-small"

def _cos_sim(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-12
    return float(np.dot(a, b) / denom)

class MemoryStore:
    def __init__(self, utils: Utilities, file_name: str = "files/memories.jsonl"):
        self.utils = utils
        self.path = utils.shared_files_path / file_name
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("", encoding="utf-8")
        self.client = OpenAI()

    def _embed(self, text: str) -> List[float]:
        resp = self.client.embeddings.create(model=EMBED_MODEL, input=text)
        return resp.data[0].embedding

    def add(self, text: str, tags: Optional[List[str]] = None, user_id: str = "default") -> None:
        rec = {
            "user_id": user_id,
            "text": text.strip(),
            "tags": tags or [],
            "embedding": self._embed(text)
        }
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    def _iter(self):
        with self.path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    yield json.loads(line)

    def search(self, query: str, top_k: int = 5, user_id: str = "default") -> List[Dict]:
        q_emb = np.array(self._embed(query), dtype=float)
        scored = []
        for rec in self._iter():
            if rec.get("user_id") != user_id:
                continue
            emb = np.array(rec["embedding"], dtype=float)
            scored.append((_cos_sim(q_emb, emb), rec))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"text": r["text"], "score": round(s, 3), "tags": r.get("tags", [])} for s, r in scored[:top_k]]
