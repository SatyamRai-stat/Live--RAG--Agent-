from huggingface_hub import InferenceClient
from src.config import HF_TOKEN, MODEL1

# FIX CHANGE: the model now comes from MODEL1 in config.py, and errors are printed in one line.
# WHY: before, this script had its own model name ("meta-llama/Llama-3.2-3B:featherless-ai")
#      written in the code, so MODEL1 in config.py was never used, and that model had been
#      removed from the provider. With one shared name you only change config.py.
#      The try/except turns the long traceback into one clear line, for example
#          Hugging Face error: Purchase pre-paid credits to continue using Inference Providers.

client = InferenceClient(
    api_key=HF_TOKEN,
    provider="auto",
)

try:
    response = client.chat_completion(
        model=MODEL1,
        messages=[
            {
                "role": "user",
                "content": "Say hello in one short sentence."
            }
        ],
        max_tokens=50,
    )
    print(response.choices[0].message.content)
except Exception as e:
    print("Hugging Face error:", str(e).splitlines()[-1][:200])
