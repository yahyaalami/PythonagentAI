# test_sql_agent.py

import os
import json
from dotenv import load_dotenv
from openai import OpenAI

from utilities import Utilities
from sales_data import SalesData

# ─── Configuration ────────────────────────────────────────────────
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL          = os.getenv("MODEL_DEPLOYMENT_NAME", "gpt-4o-mini")

# Instantiate the new client
client = OpenAI(api_key=OPENAI_API_KEY)

# ─── Tool spec ─────────────────────────────────────────────────────
FUNCTIONS = [
    {
        "name": "async_fetch_sales_data_using_sqlite_query",
        "description": "Run an arbitrary SQL query against the Contoso Sales database.",
        "parameters": {
            "type": "object",
            "properties": {
                "sqlite_query": {
                    "type": "string",
                    "description": "The SQL SELECT query to execute"
                }
            },
            "required": ["sqlite_query"]
        }
    }
]

# ─── Build system prompt ───────────────────────────────────────────
utils = Utilities()
sd    = SalesData(utils)

# Use the sync helper to get your schema into the prompt
schema = sd.get_database_info_sync()
instr  = utils.load_instructions("instructions/function_calling.txt")
system_prompt = instr.replace("{database_schema_string}", schema)

messages = [
    {"role": "system", "content": system_prompt},
    {"role": "user",   "content": "What are the distinct regions in the sales data?"}
]

# ─── Step 1: ask the model with function_call="auto" ────────────────
response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    functions=FUNCTIONS,
    function_call="auto",
)

msg = response.choices[0].message

# ─── Step 2: if the model wants to call your function, run it ───────
if msg.function_call:
    name = msg.function_call.name
    args = json.loads(msg.function_call.arguments)
    query = args["sqlite_query"]

    print("\n▶️ Model requested function call:")
    print("   ", query)

    # Execute the SQL locally (sync helper)
    result_json = sd.fetch_sales_data_sync(query)

    # ─── Step 3: send the function result back ───────────────────────
    followup = client.chat.completions.create(
        model=MODEL,
        messages=messages + [
            msg,
            {"role": "function", "name": name, "content": result_json}
        ],
    )
    final = followup.choices[0].message.content
else:
    final = msg.content

print("\n🛑 Final answer:")
print(final)
