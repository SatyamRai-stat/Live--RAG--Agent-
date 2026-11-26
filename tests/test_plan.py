from src.agents.graph import build_system_text, parse_plan

# WHY: the planner's reply is free text from an LLM, so parse_plan must handle messy replies.
# These tests feed it the kinds of replies real models give.


def test_numbered_lines_become_steps():
    assert parse_plan("1. Search Gmail for Acme\n2. Read the newest email") == [
        "Search Gmail for Acme",
        "Read the newest email",
    ]


def test_extra_text_is_ignored():
    text = "Here is the plan:\n1) Search Gmail for Acme\nThat is all."
    assert parse_plan(text) == ["Search Gmail for Acme"]


def test_plan_is_cut_to_max_steps():
    text = "1. a\n2. b\n3. c\n4. d\n5. e\n6. f"
    assert parse_plan(text) == ["a", "b", "c", "d", "e"]  # STEP 2: max is now 5


def test_answer_directly_means_no_plan():
    assert parse_plan("1. Answer directly") == []


def test_reply_without_numbers_gives_no_plan():
    assert parse_plan("I think you should search Gmail.") == []


def test_plan_is_added_to_prompt():
    text = build_system_text("", [], ["Search Gmail for Acme", "Read the newest email"])
    assert "1. Search Gmail for Acme\n2. Read the newest email" in text
