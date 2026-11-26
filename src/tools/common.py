import re

# CHANGE: the text cleanup from read_email moved here as clean_text().
# WHY: Notion pages and Jira issues need the same cleanup (remove tracking links, collapse
#      spaces, cut length to save tokens). With one shared function, every source is cleaned
#      the same way, and a fix here fixes all of them.
#      Example:
#          clean_text("Hi\n\n  see https://track.x.com/abc?id=1   thanks")
#          -> "Hi see [link] thanks"

MAX_TOOL_TEXT = 1500  # characters, to save tokens


def clean_text(text, max_length=MAX_TOOL_TEXT):
    text = re.sub(r"https?://\S+", "[link]", text)  # remove long tracking URLs
    text = re.sub(r"\s+", " ", text).strip()        # collapse blank space
    return text[:max_length]                        # cut to save tokens
