from src.agents.graph import BASE_PROMPT, build_system_text
from src.tools.common import clean_text

# WHY THESE TESTS: they need no LLM, no Gmail and no database, so they run in about a second
# on every push. The first one would have caught the "summary never reaches the model" bug.


def test_summary_is_added_to_prompt():
    text = build_system_text("User asked about the Acme invoice.", [])
    assert "User asked about the Acme invoice." in text


def test_facts_are_added_to_prompt():
    text = build_system_text("", [(1, "My manager is Priya")])
    assert "My manager is Priya" in text


def test_no_summary_and_no_facts_gives_base_prompt():
    assert build_system_text("", []) == BASE_PROMPT


def test_todays_date_is_added_to_prompt():
    # found by the evals: without the date the model searched in the year 2023
    text = build_system_text("", [], today="Today's date is Thursday, 26 November 2026.")
    assert "26 November 2026" in text


def test_clean_text_removes_links_and_spaces():
    assert clean_text("Hi\n\n  see https://track.x.com/abc?id=1   thanks") == "Hi see [link] thanks"


def test_clean_text_cuts_long_text():
    assert len(clean_text("a" * 5000)) == 1500
