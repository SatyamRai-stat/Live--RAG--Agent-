import os
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Read-only: we can read emails but never send or delete
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
TOKEN_FILE = "token.json"


def get_gmail_service():
    creds = None

    # token.json is created after your first login
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    # if there is no valid login, refresh it or ask the user to log in
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            # FIX CHANGE: refreshing can fail, so it is now inside try/except.
            # WHY: Google stops accepting an old refresh token (after 7 days while the app is
            #      in "Testing" mode, or when you remove the app's access). Before, refresh()
            #      raised  RefreshError: invalid_grant  and the app stayed broken until you
            #      deleted token.json by hand. Now the dead token is deleted here and the normal
            #      browser login below runs, the same as the very first time. Example output:
            #          Gmail login expired (invalid_grant). Opening the browser to log in again...
            try:
                creds.refresh(Request())
            except RefreshError as e:
                print(f"Gmail login expired ({str(e)[:60]}). Opening the browser to log in again...")
                os.remove(TOKEN_FILE)
                creds = None

        if not creds or not creds.valid:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)
