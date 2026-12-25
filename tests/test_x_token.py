"""X sign-in: the newest token first, the repository copy as fallback, and a flag for the retry when both are used up."""
import os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "social"))
import post


class R:
    def __init__(self, ok): self.status_code = 200 if ok else 400; self.text = "x"
    def json(self): return {"access_token": "acc", "refresh_token": "next"}


@pytest.fixture
def x(monkeypatch, tmp_path):
    tried = []
    def go(good, repo="old", fresh="new"):
        for k, v in {"X_CLIENT_ID": "i", "X_CLIENT_SECRET": "s", "CAN_SAVE_TOKEN": "1", "X_REFRESH_TOKEN": repo, "X_REFRESH_TOKEN_FRESH": fresh,
                     "NEW_REFRESH_FILE": str(tmp_path / "rt"), "RUNNER_TEMP": str(tmp_path)}.items(): monkeypatch.setenv(k, v)
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)   # the rules for a posting run are in test_safeguards.py
        monkeypatch.setattr(post, "_X_ACCESS", None)
        monkeypatch.setattr(post.requests, "post", lambda u, auth, data, timeout: tried.append(data["refresh_token"]) or R(data["refresh_token"] == good))
        return post.x_token(), tried, tmp_path
    return go


def test_fresh_first(x):
    (at, err), tried, d = x("new")
    assert at == "acc" and tried == ["new"] and (d / "rt").read_text() == "next" and not (d / "x_signin_failed").exists()


def test_falls_back_to_repo_copy(x):
    (at, err), tried, _ = x("old")
    assert at == "acc" and tried == ["new", "old"]


def test_works_without_the_environment_copy(x):
    (at, err), tried, _ = x("old", fresh="")
    assert at == "acc" and tried == ["old"]


def test_both_used_flags_the_retry(x):
    (at, err), _, d = x("none")
    assert at is None and err.startswith("token refresh failed") and (d / "x_signin_failed").exists()
