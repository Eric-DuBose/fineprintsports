"""One-time X sign-in. Run this on YOUR computer (not in GitHub): it needs a browser.

    python3 social/x_auth.py

What it does:
  1. Asks for the app's Client ID and Client Secret (from the X developer portal, Keys and tokens tab).
  2. Opens X in your browser so you can approve the app for the account that will post.
  3. Catches X's reply on http://127.0.0.1:8080/callback (the Callback URI set in the portal) and,
     within X's 30-second window, trades it for a long-lived refresh token.
  4. Prints the refresh token for you to save as the repo secret X_REFRESH_TOKEN.
     If the GitHub CLI (gh) is installed and signed in, it offers to save it for you.

Uses only the Python standard library. Nothing is written to disk.
"""
import base64, getpass, hashlib, http.server, json, os, secrets, shutil, subprocess, sys
import urllib.parse, urllib.request, webbrowser

REDIRECT = "http://127.0.0.1:8080/callback"
SCOPES = "tweet.read tweet.write users.read media.write offline.access"
REPO = "Eric-DuBose/fineprintsports"


def main():
    cid = os.environ.get("X_CLIENT_ID") or input("X Client ID: ").strip()
    sec = os.environ.get("X_CLIENT_SECRET") or getpass.getpass("X Client Secret (hidden): ").strip()
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = "https://x.com/i/oauth2/authorize?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": cid, "redirect_uri": REDIRECT, "scope": SCOPES,
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256"})

    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            msg = "Done. You can close this tab and go back to the terminal." if "code" in q else \
                  f"X returned an error: {q.get('error', ['unknown'])[0]}"
            self.wfile.write(f"<h2 style='font-family:sans-serif'>{msg}</h2>".encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 8080), Handler)
    print("\nOpening X in your browser. Sign in as the account that should post, then click Authorize.")
    print("If the browser doesn't open, paste this link into it:\n" + url + "\n")
    webbrowser.open(url)
    while "code" not in got and "error" not in got:
        srv.handle_request()
    if got.get("state") != state or "code" not in got:
        sys.exit(f"Sign-in did not complete: {got}")

    req = urllib.request.Request(
        "https://api.x.com/2/oauth2/token", method="POST",
        data=urllib.parse.urlencode({"grant_type": "authorization_code", "code": got["code"],
                                     "redirect_uri": REDIRECT, "code_verifier": verifier}).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode()})
    try:
        tok = json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        sys.exit(f"Token exchange failed ({e.code}): {e.read().decode()[:400]}")
    rt = tok.get("refresh_token")
    if not rt:
        sys.exit(f"X did not return a refresh token (scopes granted: {tok.get('scope')})")

    me = json.load(urllib.request.urlopen(urllib.request.Request(
        "https://api.x.com/2/users/me", headers={"Authorization": f"Bearer {tok['access_token']}"}), timeout=30))
    print(f"\nSigned in as @{me['data']['username']}. Scopes: {tok.get('scope')}")

    if shutil.which("gh") and input(f"Save it to {REPO} as X_REFRESH_TOKEN with the GitHub CLI? [y/N] ").lower() == "y":
        subprocess.run(["gh", "secret", "set", "X_REFRESH_TOKEN", "--repo", REPO], input=rt.encode(), check=True)
        print("Saved. You're done.")
    else:
        print("\nSave this as a repository secret named X_REFRESH_TOKEN:")
        print(f"  https://github.com/{REPO}/settings/secrets/actions\n")
        print(rt + "\n")
        print("It's a password for posting to this X account: paste it only into GitHub, nowhere else.")


if __name__ == "__main__":
    main()
