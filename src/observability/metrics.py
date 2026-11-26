from src.config import PRICE_PER_1M_INPUT, PRICE_PER_1M_OUTPUT

# STEP 5: measures what each question costs, in tokens, seconds and dollars.
# WHY: Step 3 added a planner, so every question makes one extra LLM call. Without numbers
#      we cannot tell whether that is worth it, or notice when a change makes the bot slow
#      or expensive. The CI pipeline (Step 7) will fail a push when these numbers get too high.
#
# Every node adds its numbers to ONE dictionary saved in the chat state as "metrics", e.g.
#     {
#         "llm_calls": 3, "tool_calls": 2,
#         "input_tokens": 2900, "output_tokens": 240,
#         "seconds": {"guard": 0.0, "plan": 0.6, "chat": 2.2},
#     }
# The guard node starts a new, empty dictionary for every question.


def new_metrics():
    return {"llm_calls": 0, "tool_calls": 0, "input_tokens": 0, "output_tokens": 0, "seconds": {}}


def add_tokens(metrics, messages):
    """Adds the token counts of every AI message that came straight from the LLM.

    Groq sends the counts with each reply, and LangChain keeps them in m.usage_metadata, e.g.
        {"input_tokens": 1450, "output_tokens": 60, "total_tokens": 1510}
    Messages we built ourselves (like the final AIMessage in chat_node) have no counts,
    so they are skipped and nothing is counted twice.
    """
    for m in messages:
        if m.type != "ai":
            continue
        usage = getattr(m, "usage_metadata", None)
        if not usage:
            continue
        metrics["llm_calls"] += 1
        metrics["input_tokens"] += usage.get("input_tokens", 0)
        metrics["output_tokens"] += usage.get("output_tokens", 0)


def add_seconds(metrics, node_name, seconds):
    metrics["seconds"][node_name] = round(seconds, 3)


def copy_metrics(state):
    """Returns a copy of the metrics in the state, so a node never changes the old one in place."""
    old = state.get("metrics") or new_metrics()
    metrics = dict(old)
    metrics["seconds"] = dict(old.get("seconds", {}))
    return metrics


def total_seconds(metrics):
    total = 0
    for seconds in metrics.get("seconds", {}).values():
        total += seconds
    return round(total, 3)


def cost_usd(metrics):
    cost = metrics.get("input_tokens", 0) / 1_000_000 * PRICE_PER_1M_INPUT
    cost += metrics.get("output_tokens", 0) / 1_000_000 * PRICE_PER_1M_OUTPUT
    return cost


def format_metrics(metrics):
    """One line for the CLI, for example:
    [metrics] 3 LLM calls | 2 tool calls | 3,140 tokens (2,900 in / 240 out) | 2.8s (plan 0.6s, chat 2.2s) | $0.000579
    """
    parts = []
    for name, seconds in metrics.get("seconds", {}).items():
        if seconds >= 0.05:  # leave out near-zero steps like the guard
            parts.append(f"{name} {seconds:.1f}s")

    # the "(plan 0.6s, chat 2.2s)" part is left out when every step was near zero,
    # for example a blocked question, so the line does not end in an empty "()"
    node_times = ""
    if parts:
        node_times = f" ({', '.join(parts)})"

    tokens_in = metrics.get("input_tokens", 0)
    tokens_out = metrics.get("output_tokens", 0)
    return (
        f"[metrics] {metrics.get('llm_calls', 0)} LLM calls | {metrics.get('tool_calls', 0)} tool calls | "
        f"{tokens_in + tokens_out:,} tokens ({tokens_in:,} in / {tokens_out:,} out) | "
        f"{total_seconds(metrics):.1f}s{node_times} | ${cost_usd(metrics):.6f}"
    )
