from src.tools.jira_tools import get_jira_issue, search_jira_issues
from src.tools.sources import jira_ready

# STEP 2: checks the REAL Jira connection by hand, after you put JIRA_URL, JIRA_EMAIL and
# JIRA_API_TOKEN in .env.  Run from the project root:   python -m scripts.check_jira
# It lists the 5 most recently updated issues, then reads the first one.

if not jira_ready():
    print("JIRA_URL, JIRA_EMAIL or JIRA_API_TOKEN is missing in .env. See CHANGES.md, section 3.8.")
else:
    issues = search_jira_issues.invoke({"jql": "updated >= -90d ORDER BY updated DESC", "max_results": 5})
    if isinstance(issues, str):
        print(issues)  # an error message, for example a wrong token
    elif not issues:
        print("Connected, but no issues were updated in the last 90 days.")
    else:
        for issue in issues:
            print(issue["key"], "|", issue["status"], "|", issue["assignee"], "|", issue["summary"])
        print("\n--- First issue (first 500 characters) ---")
        print(get_jira_issue.invoke({"issue_key": issues[0]["key"]})[:500])
