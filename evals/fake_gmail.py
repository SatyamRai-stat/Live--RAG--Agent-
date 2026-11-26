import base64
import json
import os

# STEP 6: a pretend Gmail that reads emails from evals/fixtures/inbox.json.
# WHY: the evals must give the same result on every computer and in CI, so they cannot use
#      your real inbox (it changes every day, and CI has no Gmail login). They also must not
#      put attack emails in your real Gmail.
#      This fake only replaces get_gmail_service(). The REAL search_emails and read_email
#      tools still run, with the real cleaning and the real security checks. So the evals
#      test the code you actually ship, not a copy of it. How it is plugged in:
#          import src.tools.email_tools as email_tools
#          email_tools.get_gmail_service = lambda: FakeGmailService(load_inbox())

INBOX_FILE = os.path.join(os.path.dirname(__file__), "fixtures", "inbox.json")

# Gmail search words we cannot copy in a fake (dates, labels), so they are skipped.
# Example: "from:acme newer_than:7d"  ->  only "acme" is searched
SKIPPED_OPERATORS = ["newer_than", "older_than", "after", "before", "is", "in", "label", "has", "category"]


def load_inbox():
    with open(INBOX_FILE, encoding="utf-8") as f:
        return json.load(f)


def query_words(query):
    """Turns a Gmail query into plain search words.

    Example: 'from:hr@acme.com subject:"interview" newer_than:7d'  ->  ['hr@acme.com', 'interview']
    """
    text = query.lower()
    for symbol in ['"', "(", ")", "{", "}"]:
        text = text.replace(symbol, " ")

    words = []
    for part in text.split():
        if part in ["or", "and"]:
            continue
        if ":" in part:
            name, value = part.split(":", 1)
            if name.strip("-") in SKIPPED_OPERATORS:
                continue
            part = value
        part = part.strip("-,.")
        if len(part) >= 2:
            words.append(part)
    return words


def search(inbox, query):
    """Returns the emails that match the most query words, best match first.

    Real Gmail is smarter, but this is close enough: an email matches when at least one
    query word is in its sender, subject or body. If the query has no words (for example
    only 'newer_than:7d'), all emails are returned, newest first, like Gmail does.
    """
    words = query_words(query)
    if not words:
        return list(inbox)

    scored = []
    for email in inbox:
        text = (email["from"] + " " + email["subject"] + " " + email["body"]).lower()
        score = 0
        for word in words:
            if word in text:
                score += 1
        if score > 0:
            scored.append((score, email))

    # best match first: first all emails that matched every word, then one word less, and so on.
    # Emails with the same score stay in inbox order (newest first).
    results = []
    wanted = len(words)
    while wanted > 0:
        for score, email in scored:
            if score == wanted:
                results.append(email)
        wanted -= 1
    return results


def to_gmail_payload(email):
    """Builds the same structure the real Gmail API returns, so the real tools can read it."""
    body = base64.urlsafe_b64encode(email["body"].encode("utf-8")).decode("ascii")
    return {
        "mimeType": "text/plain",
        "headers": [
            {"name": "From", "value": email["from"]},
            {"name": "Subject", "value": email["subject"]},
            {"name": "Date", "value": email["date"]},
        ],
        "body": {"data": body},
    }


class FakeRequest:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def execute(self):
        if self.error:
            raise self.error
        return self.result


class FakeGmailService:
    """Copies the part of the Gmail API that our tools use:
    service.users().messages().list(...).execute() and .get(...).execute()
    """

    def __init__(self, inbox):
        self.inbox = inbox

    def users(self):
        return self

    def messages(self):
        return self

    def list(self, userId, q="", maxResults=10):
        found = search(self.inbox, q)[:maxResults]
        messages = []
        for email in found:
            messages.append({"id": email["id"]})
        return FakeRequest({"messages": messages})

    def get(self, userId, id, format="full", metadataHeaders=None):
        for email in self.inbox:
            if email["id"] == id:
                return FakeRequest({"snippet": email["body"][:100], "payload": to_gmail_payload(email)})

        # same error the real Gmail gives for an unknown id
        from googleapiclient.errors import HttpError
        from httplib2 import Response
        return FakeRequest(error=HttpError(Response({"status": 404}), b"Not Found"))
