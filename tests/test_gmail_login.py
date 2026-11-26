from google.auth.exceptions import RefreshError

import src.tools.email_tools as email_tools
import src.tools.gmail_tool as gmail_tool

# WHY: these tests copy the exact failure seen on the real machine
# ("RefreshError: invalid_grant") with fakes, so no browser opens and no Google call is made.


class DeadCreds:
    """A saved login whose refresh token Google no longer accepts."""
    valid = False
    expired = True
    refresh_token = "old-token"

    def refresh(self, request):
        raise RefreshError("invalid_grant: Bad Request")


class NewCreds:
    valid = True

    def to_json(self):
        return '{"token": "new"}'


class FakeFlow:
    def run_local_server(self, port):
        return NewCreds()


def test_dead_token_is_deleted_and_login_runs_again(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # work in an empty temp folder, not the project folder
    (tmp_path / "token.json").write_text('{"token": "old"}')

    monkeypatch.setattr(gmail_tool.Credentials, "from_authorized_user_file", lambda path, scopes: DeadCreds())
    monkeypatch.setattr(gmail_tool.InstalledAppFlow, "from_client_secrets_file", lambda path, scopes: FakeFlow())
    monkeypatch.setattr(gmail_tool, "build", lambda name, version, credentials: "gmail service")

    assert gmail_tool.get_gmail_service() == "gmail service"
    assert (tmp_path / "token.json").read_text() == '{"token": "new"}'  # the new login was saved


def test_failed_login_gives_clear_message_not_crash(monkeypatch):
    def broken_login():
        raise FileNotFoundError("credentials.json")

    monkeypatch.setattr(email_tools, "get_gmail_service", broken_login)
    assert email_tools.search_emails.invoke({"query": "interview"}) == email_tools.GMAIL_LOGIN_FAILED
    assert email_tools.read_email.invoke({"email_id": "e1"}) == email_tools.GMAIL_LOGIN_FAILED
