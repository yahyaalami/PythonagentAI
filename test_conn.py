import os
from dotenv import load_dotenv
import openai

def test_openai_connection():
    # Load variables from .env
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not api_key:
        print("❌ OPENAI_API_KEY is not set in your .env")
        return

    openai.api_key = api_key

    try:
        # v1.x interface: use openai.models.list()
        resp = openai.models.list()
        models = resp.data if hasattr(resp, "data") else resp["data"]
        count = len(models)
        print(f"✅ Connected! Found {count} model(s) available.")
        for m in models[:5]:
            # in v1.x each model object has an 'id' attribute
            print(f" • {m.id}")
    except Exception as e:
        print("❌ Connection test failed:")
        print("   ", e)

if __name__ == "__main__":
    test_openai_connection()