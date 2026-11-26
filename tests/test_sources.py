import src.tools.sources as sources

# WHY: a source without its key must be switched off, so the agent never calls a tool
# that can only fail.


def tool_names(tools):
    names = []
    for t in tools:
        names.append(t.name)
    return names


def test_only_gmail_when_no_keys(monkeypatch):
    monkeypatch.setattr(sources, "NOTION_TOKEN", None)
    monkeypatch.setattr(sources, "JIRA_URL", None)
    assert tool_names(sources.available_tools()) == ["search_emails", "read_email"]
    assert "Notion off" in sources.source_status()


def test_notion_on_with_token(monkeypatch):
    monkeypatch.setattr(sources, "NOTION_TOKEN", "ntn_test")
    monkeypatch.setattr(sources, "JIRA_URL", None)
    assert "search_notion" in tool_names(sources.available_tools())
    assert "search_jira_issues" not in tool_names(sources.available_tools())


def test_jira_needs_all_three_settings(monkeypatch):
    monkeypatch.setattr(sources, "NOTION_TOKEN", None)
    monkeypatch.setattr(sources, "JIRA_URL", "https://x.atlassian.net")
    monkeypatch.setattr(sources, "JIRA_EMAIL", "me@x.com")
    monkeypatch.setattr(sources, "JIRA_API_TOKEN", None)
    assert not sources.jira_ready()

    monkeypatch.setattr(sources, "JIRA_API_TOKEN", "token")
    assert "get_jira_issue" in tool_names(sources.available_tools())
    assert "Jira on" in sources.source_status()
