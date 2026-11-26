import json
import os
import re

# STEP 2: pretend Notion and Jira APIs that read from evals/fixtures/notion.json and jira.json.
# WHY: same reason as fake_gmail.py. The evals and tests must give the same result everywhere,
#      need no tokens, and must never put attack pages or issues into your real Notion or Jira.
#      These fakes only replace notion_request() and jira_request(). The REAL tools still run,
#      with the real text cleaning and security checks. How they are plugged in:
#          import src.tools.notion_tools as notion_tools
#          notion_tools.notion_request = FakeNotion(load_notion()).request
#
# Both fakes answer in the same shape as the real APIs, so the real tools cannot tell the difference.

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def load_json(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


def load_notion():
    return load_json("notion.json")


def load_jira():
    return load_json("jira.json")


def count_matches(words, text):
    text = text.lower()
    score = 0
    for word in words:
        if word in text:
            score += 1
    return score


def best_first(items, words, text_of):
    """Keeps the items that match at least one word, best match first (like fake_gmail.search)."""
    scored = []
    for item in items:
        score = count_matches(words, text_of(item))
        if score > 0:
            scored.append((score, item))

    results = []
    wanted = len(words)
    while wanted > 0:
        for score, item in scored:
            if score == wanted:
                results.append(item)
        wanted -= 1
    return results


# ---------------- NOTION ----------------

def rich(text):
    return [{"plain_text": text}]


class FakeNotion:
    def __init__(self, pages):
        self.pages = pages

    def page_object(self, page):
        return {
            "object": "page",
            "id": page["id"],
            "last_edited_time": page["last_edited"],
            "properties": {"Name": {"type": "title", "title": rich(page["title"])}},
        }

    def page_title(self, page):
        return page["title"]

    def request(self, method, path, body=None):
        """Same inputs and outputs as notion_request(): returns (status_code, data)."""
        # search: like the real Notion, only page TITLES are searched
        if method == "POST" and path == "/search":
            words = []
            for word in (body or {}).get("query", "").lower().split():
                if len(word) >= 2:
                    words.append(word)
            if words:
                found = best_first(self.pages, words, self.page_title)
            else:
                found = list(self.pages)
            results = []
            for page in found[: (body or {}).get("page_size", 10)]:
                results.append(self.page_object(page))
            return 200, {"object": "list", "results": results}

        # read a page: GET /blocks/<id>/children?page_size=100
        match = re.match(r"/blocks/([^/?]+)/children", path)
        if method == "GET" and match:
            page_id = match.group(1)
            for page in self.pages:
                if page["id"].replace("-", "") == page_id.replace("-", ""):
                    blocks = []
                    for block in page["blocks"]:
                        block_type = block["type"]
                        content = {"rich_text": rich(block["text"])}
                        if block_type == "to_do":
                            content["checked"] = block.get("checked", False)
                        blocks.append({"type": block_type, block_type: content})
                    return 200, {"object": "list", "results": blocks}
            return 404, {"message": f"Could not find block with ID: {page_id}."}

        return 400, {"message": "This fake does not support that request."}


# ---------------- JIRA ----------------

# JQL words that are not search words. Example:
#     'project = WEB AND status != Done ORDER BY updated DESC'  ->  ['web']
JQL_WORDS = [
    "and", "or", "not", "in", "is", "empty", "null", "order", "by", "asc", "desc", "project",
    "status", "assignee", "reporter", "text", "summary", "description", "priority", "updated",
    "created", "duedate", "due", "resolution", "unresolved", "type", "issuetype", "labels",
    "sprint", "currentuser", "was", "changed", "after", "before", "comment", "key", "issue",
]


def jql_words(jql):
    """A very simple JQL reader: keeps the values, drops field names and operators.
    "status != Done" drops "done" too, because != means NOT that value.
    """
    text = jql.lower().replace("!=", " notequal ")
    for symbol in ['"', "'", "~", "=", "(", ")", ",", "<", ">", "!"]:
        text = text.replace(symbol, " ")

    words = []
    skip_next = False
    for part in text.split():
        if part == "notequal":
            skip_next = True
            continue
        if skip_next:
            skip_next = False
            continue
        if part in JQL_WORDS:
            continue
        if re.fullmatch(r"-?\d+[dwmhy]?", part):  # dates like -30d
            continue
        if len(part) >= 2:
            words.append(part)
    return words


def adf(text):
    """Text in the Jira "ADF" shape, the same shape the real Jira sends."""
    return {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}]}


def user(name):
    if not name:
        return None
    return {"displayName": name}


class FakeJira:
    def __init__(self, issues):
        self.issues = issues

    def issue_text(self, issue):
        return " ".join([issue["key"], issue["summary"], issue["description"], issue["status"],
                         issue.get("assignee") or "", issue.get("priority") or ""])

    def fields(self, issue):
        comments = []
        for c in issue["comments"]:
            comments.append({"author": user(c["author"]), "created": c["created"], "body": adf(c["text"])})
        return {
            "summary": issue["summary"],
            "status": {"name": issue["status"]},
            "assignee": user(issue.get("assignee")),
            "reporter": user(issue.get("reporter")),
            "priority": {"name": issue["priority"]},
            "duedate": issue.get("due"),
            "updated": issue["updated"],
            "description": adf(issue["description"]),
            "comment": {"comments": comments},
        }

    def request(self, method, path, body=None):
        """Same inputs and outputs as jira_request(): returns (status_code, data)."""
        if method == "POST" and path == "/rest/api/3/search/jql":
            jql = (body or {}).get("jql", "").strip()
            if not jql:
                # the real Jira refuses a search with no filter ("unbounded JQL")
                return 400, {"errorMessages": ["Unbounded JQL queries are not allowed here."]}
            words = jql_words(jql)
            if words:
                found = best_first(self.issues, words, self.issue_text)
            else:
                found = list(self.issues)
            results = []
            for issue in found[: (body or {}).get("maxResults", 10)]:
                results.append({"key": issue["key"], "fields": self.fields(issue)})
            return 200, {"issues": results}

        match = re.match(r"/rest/api/3/issue/([A-Z0-9-]+)", path)
        if method == "GET" and match:
            for issue in self.issues:
                if issue["key"] == match.group(1):
                    return 200, {"key": issue["key"], "fields": self.fields(issue)}
            return 404, {"errorMessages": ["Issue does not exist or you do not have permission to see it."]}

        return 400, {"errorMessages": ["This fake does not support that request."]}
