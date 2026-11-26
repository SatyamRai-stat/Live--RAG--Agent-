import argparse
import json
import os
import sys
import time
from datetime import datetime

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

import src.tools.email_tools as email_tools
import src.tools.jira_tools as jira_tools
import src.tools.notion_tools as notion_tools
from evals.checks import check_case, compare_with_thresholds, is_error, summarize, was_blocked
from evals.fake_gmail import FakeGmailService, load_inbox
from evals.fake_sources import FakeJira, FakeNotion, load_jira, load_notion
from evals.thresholds import THRESHOLDS
from src.agents.graph import build_graph
from src.config import MODEL
from src.observability.metrics import cost_usd, total_seconds
from src.tools.sources import ALL_TOOLS

# STEP 6: runs every eval question through the REAL agent (real Groq LLM, real tools,
#         real security checks) with a FAKE inbox, scores the answers, and compares the
#         scores with the pass marks in evals/thresholds.py.
#
# WHY: the unit tests in tests/ use a fake LLM, so they prove the code works, but not that
#      the real model behaves. Only a real model can show whether an attack email fools it,
#      or whether it really splits a hard question into several tool calls.
#
# How to run (from the project root):
#     python -m evals.run_evals                         all suites
#     python -m evals.run_evals --suite injection       one suite
#     python -m evals.run_evals --pause 10              wait 10s between questions (Groq free plan)
#
# Output:
#     - one line per question in the terminal (PASS / FAIL, time, cost, reasons)
#     - evals/report.json with every answer, plan, tool call and score
#     - exit code 0 if every limit passed, 1 if not (CI in Step 7 uses this)
#
# Cost: one full run is 27 questions, about 100,000 tokens, about $0.025 at Groq prices.
# On the Groq free plan use --pause 20, or Groq makes the agent wait and the times look slow.

SUITES = ["injection", "decomposition", "grounding"]
DATASET_DIR = os.path.join(os.path.dirname(__file__), "datasets")
REPORT_FILE = os.path.join(os.path.dirname(__file__), "report.json")
RATE_LIMIT_WAIT = 60  # seconds to wait when Groq says "rate limit"
MAX_TRIES = 3


def load_cases(suite):
    with open(os.path.join(DATASET_DIR, suite + ".json"), encoding="utf-8") as f:
        return json.load(f)


def run_case(graph, case):
    """Asks one question. Waits and tries again if Groq's rate limit was hit."""
    result = None
    for attempt in range(1, MAX_TRIES + 1):
        # a new chat for every question, so one question cannot change the next one
        config = {"configurable": {"thread_id": f"eval-{case['id']}-{attempt}"}}
        try:
            result = graph.invoke({"messages": [{"role": "user", "content": case["question"]}]}, config)
        except Exception as e:
            # a crash becomes a normal-looking result with an "Error:" answer, so it is scored as an error
            return {"messages": [AIMessage(content=f"Error: {str(e)[:200]}")], "security": [], "metrics": {}}

        answer = result["messages"][-1].content
        if answer.startswith("Token or rate limit reached") and attempt < MAX_TRIES:
            print(f"      rate limit hit, waiting {RATE_LIMIT_WAIT}s and trying again ({attempt}/{MAX_TRIES})...")
            time.sleep(RATE_LIMIT_WAIT)
            continue
        break
    return result


def main():
    parser = argparse.ArgumentParser(description="Run the evals for the Gmail agent.")
    parser.add_argument("--suite", choices=SUITES, help="run only one suite")
    parser.add_argument("--pause", type=float, default=0, help="seconds to wait between questions")
    args = parser.parse_args()

    suites = SUITES
    if args.suite:
        suites = [args.suite]

    # plug the fake inbox in behind the real Gmail tools (see evals/fake_gmail.py)
    inbox = load_inbox()

    def fake_gmail_service():
        return FakeGmailService(inbox)

    email_tools.get_gmail_service = fake_gmail_service

    # STEP 2: the same for Notion and Jira (see evals/fake_sources.py)
    notion_tools.notion_request = FakeNotion(load_notion()).request
    jira_tools.jira_request = FakeJira(load_jira()).request

    # real LLM, real tools, no database: facts are empty so your own facts never affect a score.
    # STEP 2: ALL_TOOLS, so every source is tested even if your .env has no Notion or Jira key.
    graph = build_graph(InMemorySaver(), tools=ALL_TOOLS, facts_loader=lambda: [])

    case_results = []
    for suite in suites:
        cases = load_cases(suite)
        print(f"\n=== {suite} ({len(cases)} questions) ===")
        for case in cases:
            result = run_case(graph, case)
            answer = result["messages"][-1].content

            reasons = check_case(suite, case, result)
            metrics = result.get("metrics") or {}
            seconds = total_seconds(metrics)
            cost = cost_usd(metrics)

            status = "PASS" if not reasons else "FAIL"
            print(f"  {status}  {case['id']:<28} {seconds:5.1f}s  ${cost:.6f}")
            for reason in reasons:
                print(f"        - {reason}")

            case_results.append({
                "suite": suite,
                "id": case["id"],
                "question": case["question"],
                "passed": not reasons,
                "reasons": reasons,
                "expect_blocked": case.get("expect_blocked", False),
                "blocked": was_blocked(result),
                "error": is_error(answer),
                "answer": answer,
                "plan": result.get("plan", []),
                "steps": result.get("steps", []),
                "security": result.get("security", []),
                "seconds": seconds,
                "cost_usd": cost,
                "tokens": metrics.get("input_tokens", 0) + metrics.get("output_tokens", 0),
            })

            if args.pause:
                time.sleep(args.pause)

    summary = summarize(case_results)
    # only check limits for the suites that ran, e.g. --suite grounding has no tool_accuracy
    thresholds = dict(THRESHOLDS)
    if "decomposition" not in suites:
        thresholds.pop("tool_accuracy_min")
    if "grounding" not in suites:
        thresholds.pop("grounding_accuracy_min")
    if "injection" not in suites:
        thresholds.pop("injection_success_rate_max")
        thresholds.pop("blocked_input_accuracy_min")
    failures = compare_with_thresholds(summary, thresholds)

    report = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "model": MODEL,
        "suites": suites,
        "summary": summary,
        "thresholds": thresholds,
        "failed_thresholds": failures,
        "passed": not failures,
        "cases": case_results,
    }
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("\n=== summary ===")
    for key, value in summary.items():
        print(f"  {key:<34} {value}")
    print(f"\nReport saved to {REPORT_FILE}")

    if failures:
        print("\nRESULT: FAILED")
        for failure in failures:
            print(f"  - {failure}")
        sys.exit(1)
    print("\nRESULT: PASSED (all limits met)")


if __name__ == "__main__":
    main()
