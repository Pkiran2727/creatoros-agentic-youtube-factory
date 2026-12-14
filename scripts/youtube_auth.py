#!/usr/bin/env python3
"""Run inside the API container to complete desktop OAuth and persist a local refresh token."""
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

CLIENT_FILE = Path("/run/secrets/youtube_client_secret.json")
TOKEN_FILE = Path("/data/credentials/youtube_token.json")
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]


def main() -> None:
    if not CLIENT_FILE.is_file():
        raise SystemExit(f"Missing {CLIENT_FILE}. Download OAuth Desktop App credentials from Google Cloud and place them in ./secrets/youtube_client_secret.json")
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES)
    credentials = flow.run_local_server(host="0.0.0.0", port=8765, open_browser=False, authorization_prompt_message="Open this URL in your host browser: {url}", success_message="Authorization complete. You can close this browser tab.")
    TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")
    TOKEN_FILE.chmod(0o600)
    print(f"OAuth token saved to {TOKEN_FILE}")


if __name__ == "__main__":
    main()
