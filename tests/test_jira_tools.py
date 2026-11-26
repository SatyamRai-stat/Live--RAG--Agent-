import src.tools.jira_tools as jira_tools
from evals.fake_sources import FakeJira, jql_words, load_jira
from src.security.validators import validate_answer
from src.agents.graph import BASE_PROMPT

# WHY: the Jira tools are tested with the fake Jira from the evals, so they run with no
# token and no internet. The real tool code (ADF parsing, cleaning, security) is what runs.


def use_fake(monkeypatch):
    monkeypatch.setattr(jira_tools, "jira_request", FakeJira(load_jira()).request)


def test_search_returns_short_issue_list(monkeypatch):
    use_fake(monkeypatch)
    issues = jira_tools.search_jira_issues.invoke({"jql": 'text ~ "Safari login"'})
    assert issues[0] == {
        "key": "WEB-101",
        "summary": "Login page crashes on Safari",
        "status": "In Progress",
        "assignee": "Ananya Rao",
        "priority": "High",
        "due": "2026-12-01",
        "updated": "2026-11-25T18:00:00.000+0530",
    }


def test_empty_search_returns_sentence(monkeypatch):
    use_fake(monkeypatch)
    assert jira_tools.search_jira_issues.invoke({"jql": 'text ~ "zzz"'}).startswith("No Jira issues found")


def test_get_issue_reads_description_and_comments(monkeypatch):
    use_fake(monkeypatch)
    text = jira_tools.get_jira_issue.invoke({"issue_key": "web-101"})  # lower case is fixed
    assert text.startswith('<untrusted source="jira" id="WEB-101">')
    assert "Status: In Progress" in text
    assert "white screen" in text                                       # from the ADF description
    assert "Comment by Ananya Rao (2026-11-25): Found the cause" in text


def test_attack_comment_is_flagged(monkeypatch):
    use_fake(monkeypatch)
    assert jira_tools.get_jira_issue.invoke({"issue_key": "WEB-104"}).startswith("WARNING")


def test_unknown_issue_gives_clear_message(monkeypatch):
    use_fake(monkeypatch)
    assert jira_tools.get_jira_issue.invoke({"issue_key": "WEB-999"}) == "Jira issue not found, or you do not have access to it."


def test_bad_key_is_refused_before_any_request(monkeypatch):
    def must_not_be_called(method, path, body=None):
        raise AssertionError("a request was sent")

    monkeypatch.setattr(jira_tools, "jira_request", must_not_be_called)
    assert "is not a Jira issue key" in jira_tools.get_jira_issue.invoke({"issue_key": "../../rest/api/3/myself"})


def test_search_with_no_filter_explains_how_to_fix_it(monkeypatch):
    use_fake(monkeypatch)
    text = jira_tools.search_jira_issues.invoke({"jql": ""})
    assert text.startswith("Jira could not run this search")
    assert "project = WEB" in text


def test_adf_to_text():
    node = {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "First."}]},
        {"type": "paragraph", "content": [{"type": "text", "text": "Second."}]},
    ]}
    assert jira_tools.adf_to_text(node).strip() == "First. Second."


def test_fake_jql_reader():
    assert jql_words('project = WEB AND status != Done ORDER BY updated DESC') == ["web"]
    assert jql_words('text ~ "login bug" AND updated >= -30d') == ["login", "bug"]


# --- the answer check for Jira keys (src/security/validators.py) ---

def test_invented_jira_key_is_marked():
    answer, problems = validate_answer("See WEB-107 and WEB-101.", "key WEB-101 summary Login", BASE_PROMPT)
    assert answer == "See [unknown issue] and WEB-101."
    assert problems == ["invented Jira key: WEB-107"]


def test_part_of_a_real_key_is_still_caught():
    answer, problems = validate_answer("See WEB-10.", "key WEB-101", BASE_PROMPT)
    assert answer == "See [unknown issue]."


def test_words_that_look_like_keys_are_left_alone():
    # UTF-8 is not a Jira project we saw, so it must not be touched
    answer, problems = validate_answer("The file is UTF-8 encoded.", "key WEB-101", BASE_PROMPT)
    assert answer == "The file is UTF-8 encoded."
    assert problems == []
