from datetime import datetime
import re

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver

from src.agents.graph import build_graph
from src.agents.memory import forget_fact, load_facts, save_fact
from src.config import DB_URI
from src.observability.metrics import cost_usd, format_metrics, total_seconds
from src.security.guards import MAX_QUESTION_LENGTH
from src.tools.sources import source_status

# CHANGE: agent.py now holds only the chat loop (the part that uses input() and print()).
#         Memory moved to memory.py, and the prompt, nodes and graph moved to graph.py.
# WHY: you still start the app the same way:
#          python -m src.agents.agent
#      but other code can now import the graph without starting the chat loop or
#      connecting to Groq. Example for the evals we will add:
#          from src.agents.graph import build_graph

# STEP 4 CHANGE: MAX_QUESTION_LENGTH now comes from src/security/guards.py.
# WHY: the guard node checks the length too, so evals and other entry points are protected.
#      One shared value means changing it in one place changes it everywhere. The check below
#      stays, so a very long question is never saved in the chat history at all.


# STEP 3 CHANGE: prints the plan and the tool calls that really happened, one under the other.
# WHY: this is the "show how the agent decomposes the question" part. Example output:
#     [plan]
#       1. Search Gmail for emails about the Acme interview
#       2. Read the newest one to find the time
#     [steps]
#       1. search_emails({'query': 'subject:interview acme'})
#       2. read_email({'email_id': '19a2f...'})
# If the plan says 2 steps but only 1 tool ran, the agent decided step 2 was not needed.
def print_trace(result):
    plan = result.get("plan", [])
    steps = result.get("steps", [])

    if plan:
        print("[plan]")
        number = 1
        for step in plan:
            print(f"  {number}. {step}")
            number += 1
    else:
        print("[plan] none")  # a greeting, a blocked question, or the planner was skipped

    if steps:
        print("[steps]")
        number = 1
        for step in steps:
            print(f"  {number}. {step['tool']}({step['args']})")
            number += 1

    # STEP 4 CHANGE: shows what the security checks caught, for example
    #     [security] injection flagged in read_email result
    #     [security] unknown email address hidden: payme@evil.com
    for problem in result.get("security", []):
        print(f"[security] {problem}")

    # STEP 5 CHANGE: one line with the cost of this question, for example
    #     [metrics] 4 LLM calls | 2 tool calls | 5,210 tokens (4,980 in / 230 out) | 3.1s (plan 0.7s, chat 2.4s) | $0.000885
    if result.get("metrics"):
        print(format_metrics(result["metrics"]))


# CHAT LOOP
def main():
    try:
        with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
            checkpointer.setup()  # creates the checkpoint tables the first time, safe to repeat
            graph = build_graph(checkpointer)
            # STEP 2 CHANGE: show which live sources are switched on, for example
            #     Sources: Gmail on | Notion on | Jira off (add JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN to .env)
            print(source_status())

            thread_id = input("Chat name to resume or create (Enter = default): ").strip() or "default"
            config = {"configurable": {"thread_id": thread_id}}
            saved = graph.get_state(config).values.get("messages", [])
            print(f"Chat '{thread_id}' ({len(saved)} saved messages).")
            print("Commands: remember: <fact> | forget <id> | facts | summary | cost | new | chat <name> | exit")

            # STEP 5 CHANGE: running totals for this run of the program.
            # WHY: one question costs a fraction of a cent, which is hard to judge. The total
            #      shows what a whole session costs, for example
            #          Session: 6 questions | $0.0041 | 17.3s
            #      Type 'cost' to see it, and it is printed when you exit.
            session_questions = 0
            session_cost = 0.0
            session_seconds = 0.0

            while True:
                try:
                    question = input("\nYou: ").strip()
                except (EOFError, KeyboardInterrupt):
                    print("\nBye.")
                    break

                if not question:
                    continue

                lower = question.lower()

                if lower in ["exit", "quit", "bye"]:
                    print(f"Session: {session_questions} questions | ${session_cost:.4f} | {session_seconds:.1f}s")
                    print("Chatbot: Goodbye, have a nice day.")
                    break

                if lower == "cost":
                    print(f"Session: {session_questions} questions | ${session_cost:.4f} | {session_seconds:.1f}s")
                    continue

                if lower == "new":
                    thread_id = datetime.now().strftime("chat-%Y%m%d-%H%M%S")
                    config = {"configurable": {"thread_id": thread_id}}
                    print(f"Started a new chat: {thread_id}")
                    continue

                if lower.startswith("chat "):
                    name = question[5:].strip()[:50]
                    if not name:
                        print("Usage: chat <name>")
                        continue
                    thread_id = name
                    config = {"configurable": {"thread_id": thread_id}}
                    saved = graph.get_state(config).values.get("messages", [])
                    print(f"Switched to '{thread_id}' ({len(saved)} saved messages).")
                    continue

                if lower == "summary":
                    values = graph.get_state(config).values
                    print("Summary:", values.get("summary") or "(none yet)")
                    print("Messages kept:", len(values.get("messages", [])))
                    continue

                if lower == "facts":
                    facts = load_facts()
                    if not facts:
                        print("No facts saved.")
                    for fact_id, fact in facts:
                        print(f"{fact_id}: {fact}")
                    continue

                match = re.match(r"remember\s*:(.*)", question, re.IGNORECASE | re.DOTALL)
                if match:
                    print(save_fact(match.group(1)))
                    continue

                match = re.fullmatch(r"forget\s+(\d+)", lower)
                if match:
                    print(forget_fact(int(match.group(1))))
                    continue

                if lower == "forget" or re.fullmatch(r"forget\s+\S+", lower):
                    print("Usage: forget <id>   (type 'facts' to see ids)")
                    continue

                if len(question) > MAX_QUESTION_LENGTH:
                    print(f"Question too long ({len(question)} characters). Keep it under {MAX_QUESTION_LENGTH}.")
                    continue

                try:
                    result = graph.invoke(
                        {"messages": [{"role": "user", "content": question}]}, config
                    )
                    print_trace(result)
                    print("\nAnswer:", result["messages"][-1].content)

                    metrics = result.get("metrics", {})
                    session_questions += 1
                    session_cost += cost_usd(metrics)
                    session_seconds += total_seconds(metrics)
                except KeyboardInterrupt:
                    print("\nCancelled.")
                except Exception as e:
                    print("Error:", str(e)[:300])

    except psycopg.OperationalError as e:
        print("Cannot connect to PostgreSQL. Is the container running (docker ps)? Is DB_URI correct?")
        print(str(e)[:300])


if __name__ == "__main__":
    main()
