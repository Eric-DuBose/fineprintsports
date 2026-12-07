# Auto-posting to X and Bluesky

GitHub Actions posts the daily graphics (`.github/workflows/post.yml`):

| What | When |
|---|---|
| Standings graphic | As soon as the morning run pushes it |
| Tonight preview | 4:30 PM ET; ~10:30 AM ET when the first game starts before 5 PM |
| Anything, on demand | Actions tab → **Post graphics** → **Run workflow** |

Post text and alt text come from `graphics/captions/D.json` (written by `captions.py`, editable by hand).
Every post is recorded in `graphics/posted/`, so nothing posts twice.

**Test mode is the default.** Until the repository variable `POST_MODE` is `live`, every run only signs in
and prints what it would post. Turn it on at Settings → Secrets and variables → Actions → **Variables** →
New repository variable → `POST_MODE` = `live`. Delete it (or set `dry`) to pause posting.

## Setup checklist (repository secrets)

Settings → Secrets and variables → Actions → **Secrets** → New repository secret.

| Secret | Where it comes from |
|---|---|
| `X_CLIENT_ID` | X developer portal → your app → Keys and tokens → OAuth 2.0 Client ID |
| `X_CLIENT_SECRET` | Same page → Client Secret |
| `X_REFRESH_TOKEN` | Run `python3 social/x_auth.py` once on your own computer (below) |
| `GH_PAT` | A GitHub fine-grained token that can update this repo's secrets (below) |
| `BSKY_HANDLE` | Your Bluesky handle, e.g. `fineprintsports.bsky.social` |
| `BSKY_APP_PASSWORD` | Bluesky → Settings → Privacy and security → App passwords → Add |

A platform whose secrets are missing is simply skipped.

### X sign-in (once)
X portal settings: **Read and write**; type **Web app, automated app or bot**; Callback URI
`http://127.0.0.1:8080/callback`. Then on your computer:

```
git clone https://github.com/Eric-DuBose/fineprintsports && cd fineprintsports
python3 social/x_auth.py
```

Sign in as the account that should post, click **Authorize**, and save the token it prints as `X_REFRESH_TOKEN`.
X replaces that token every time it's used; the workflow saves the new one automatically (that's what `GH_PAT`
is for). If X posting ever says the token is invalid, run `x_auth.py` again.

### GH_PAT (lets the workflow save X's rotating token)
GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token.
Repository access: **Only select repositories** → `fineprintsports`. Permissions → Repository → **Secrets: Read and
write**. Expiration: up to 1 year (set a reminder to renew). Save it as the `GH_PAT` secret.
