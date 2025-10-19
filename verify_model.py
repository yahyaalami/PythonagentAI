# verify_model.py (final)
import os
from dotenv import load_dotenv
from openai import OpenAI
from openai import APIConnectionError, APIStatusError, BadRequestError, RateLimitError

def compat_kwargs(model: str, max_tokens: int = 5, temperature: float | None = None) -> dict:
    """
    Build kwargs compatible with the target model.
    - gpt-4o-mini : use max_completion_tokens, and DO NOT send temperature at all.
    - others  : use max_tokens and (optionally) temperature.
    """
    m = (model or "").lower()
    kw: dict = {}
    if m.startswith("gpt-4o-mini"):
        kw["max_completion_tokens"] = max_tokens
        # temperature not supported → omit the key entirely
    else:
        kw["max_tokens"] = max_tokens
        if temperature is not None:
            kw["temperature"] = temperature
    return kw

def main():
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    model   = os.getenv("MODEL_DEPLOYMENT_NAME", "").strip()

    if not api_key:
        print("❌ Missing OPENAI_API_KEY in .env"); raise SystemExit(1)
    if not model:
        print("❌ Missing MODEL_DEPLOYMENT_NAME in .env"); raise SystemExit(1)

    print(f"🔎 Verifying model: {model}")
    client = OpenAI(api_key=api_key, timeout=30.0, max_retries=1)

    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "ping"},
                {"role": "user", "content": "Reply with 'pong'."}
            ],
            **compat_kwargs(model, max_tokens=5, temperature=0)  # temp omitted for gpt-5
        )
        text = (resp.choices[0].message.content or "").strip()
        print(f"✅ Model responded: {text!r}")
        print("✅ PASS: Model is available and responding.")
        return 0

    except (APIConnectionError, APIStatusError, RateLimitError, BadRequestError) as e:
        print(f"❌ FAIL: OpenAI API error for model '{model}': {getattr(e, 'message', repr(e))}")
        return 2
    except Exception as e:
        print(f"❌ FAIL: Unexpected error for model '{model}': {repr(e)}")
        return 3

if __name__ == "__main__":
    raise SystemExit(main())
