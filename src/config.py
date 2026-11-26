import os 
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY=os.getenv("GROQ_API_KEY") 
MODEL = "openai/gpt-oss-120b"

# STEP 5 CHANGE: the price of the model, in US dollars per 1 million tokens.
# WHY: tokens are what Groq charges for, so with these two numbers every question gets a cost.
#      Example: a question that uses 3,000 input tokens and 200 output tokens costs
#          3000 / 1,000,000 * 0.15  +  200 / 1,000,000 * 0.60  =  $0.00057
#      Prices change, so check https://groq.com/pricing and update these if needed
#      (checked Nov 2026; one older source lists 0.75 for output).
#      If you change MODEL, change these two numbers too.
PRICE_PER_1M_INPUT = 0.15
PRICE_PER_1M_OUTPUT = 0.60

HF_TOKEN=os.getenv("HF_TOKEN")
# FIX CHANGE: new model name, without a fixed provider.
# WHY: "Qwen/Qwen2.5-0.5B-Instruct:featherless-ai" is no longer served ("not supported by
#      provider 'featherless-ai'"). Without the ":provider" ending, Hugging Face picks any
#      provider that serves the model. Only scripts/check_hf.py uses this; the agent uses Groq.
MODEL1 = "meta-llama/Llama-3.1-8B-Instruct"

DB_URI = os.getenv("DB_URI")