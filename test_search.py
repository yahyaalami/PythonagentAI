import os
import json
from dotenv import load_dotenv
from serpapi import GoogleSearch

load_dotenv()
SERPAPI_KEY = os.getenv("SERPAPI_API_KEY")

def search_web(query: str, num_results: int = 5) -> str:
    params = {
        "engine": "google",
        "q": query,
        "api_key": SERPAPI_KEY,
        "num": num_results
    }
    search = GoogleSearch(params)
    results = search.get_dict().get("organic_results", [])[:num_results]
    simplified = [
        {"title": r.get("title"), "link": r.get("link"), "snippet": r.get("snippet")}
        for r in results
    ]
    return json.dumps(simplified, indent=2)

if __name__ == "__main__":
    res = search_web("latest OpenAI news", 3)
    print(res)