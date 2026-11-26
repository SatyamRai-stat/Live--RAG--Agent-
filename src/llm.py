from langchain_openai import ChatOpenAI

from src.config import GROQ_API_KEY, MODEL

# CHANGE: the LLM is now created inside a function, not when the file is imported.
# WHY: before, agent.py ran   llm = ChatOpenAI(...)   as soon as it was imported.
#      If GROQ_API_KEY was missing (for example in CI, or in a test), even
#          from src.agents.agent import save_fact
#      crashed, although save_fact never uses the LLM.
#      Now the LLM is only created when create_llm() is called, and tests can pass
#      a fake LLM instead:
#          graph = build_graph(checkpointer, llm=FakeLLM(...))


def create_llm():
    return ChatOpenAI(
        model=MODEL,
        api_key=GROQ_API_KEY,
        base_url="https://api.groq.com/openai/v1",
        temperature=0,
    )
