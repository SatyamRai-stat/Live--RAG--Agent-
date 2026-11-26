from src.tools.notion_tools import read_notion_page, search_notion
from src.tools.sources import notion_ready

# STEP 2: checks the REAL Notion connection by hand, after you put NOTION_TOKEN in .env.
# Run from the project root:   python -m scripts.check_notion
# It lists your newest pages that are shared with the integration, then reads the first one.

if not notion_ready():
    print("NOTION_TOKEN is not set in .env. See CHANGES.md, section 3.7, for how to get one.")
else:
    pages = search_notion.invoke({"query": "", "max_results": 5})
    if isinstance(pages, str):
        print(pages)  # an error message, for example a wrong token
    elif not pages:
        print("Connected, but no pages found. Share a page with the integration: page menu ... -> Connections.")
    else:
        for page in pages:
            print(page["id"], "|", page["title"], "|", page["last_edited"])
        print("\n--- First page (first 500 characters) ---")
        print(read_notion_page.invoke({"page_id": pages[0]["id"]})[:500])
