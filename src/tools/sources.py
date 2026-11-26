from src.config import JIRA_API_TOKEN, JIRA_EMAIL, JIRA_URL, NOTION_TOKEN
from src.tools.email_tools import read_email, search_emails
from src.tools.jira_tools import JIRA_TOOLS
from src.tools.notion_tools import NOTION_TOOLS

# STEP 2: decides which tools the agent gets.
# WHY: a source without its key in .env would fail on every call and waste tokens, so it is
#      not given to the agent at all. Example with only NOTION_TOKEN set:
#          available_tools() -> [search_emails, read_email, search_notion, read_notion_page]
#      Gmail is always on (it logs in with credentials.json / token.json, not a .env key).

GMAIL_TOOLS = [search_emails, read_email]
ALL_TOOLS = GMAIL_TOOLS + NOTION_TOOLS + JIRA_TOOLS  # used by the evals, with fake sources


def notion_ready():
    return bool(NOTION_TOKEN)


def jira_ready():
    return bool(JIRA_URL and JIRA_EMAIL and JIRA_API_TOKEN)


def available_tools():
    tools = list(GMAIL_TOOLS)
    if notion_ready():
        tools += NOTION_TOOLS
    if jira_ready():
        tools += JIRA_TOOLS
    return tools


def source_status():
    """One line for the CLI, for example:
    Sources: Gmail on | Notion off (add NOTION_TOKEN to .env) | Jira on
    """
    notion = "Notion on" if notion_ready() else "Notion off (add NOTION_TOKEN to .env)"
    jira = "Jira on" if jira_ready() else "Jira off (add JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN to .env)"
    return f"Sources: Gmail on | {notion} | {jira}"
