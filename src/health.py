"""Self-check helpers for the workflows (run in GitHub Actions only).

  python -m src.health live            # newest post of $SITE_TARGET must be reachable on the live site
  python -m src.health alert-open "why"  # open (or comment on) one GitHub issue so the owner gets an email
  python -m src.health alert-close     # close that issue after a good run
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import requests

from .targets import NAME, T

LABEL = "autopublish-alert"


def _newest_url() -> tuple[str, str]:
    with open(os.path.join(T["root"], "data", "history.json"), encoding="utf-8") as f:
        guides = json.load(f).get("guides", [])
    if not guides:
        return T["site"] + "/", ""
    slug = guides[-1]["slug"]
    if NAME == "gitbook":
        return T["site"] + "/", slug  # GitBook paths carry the topic, so look for the slug on the home page
    return f"{T['site']}/guides/{slug}.html", slug


def live(wait_minutes: int = 10) -> int:
    url, slug = _newest_url()
    deadline = time.time() + wait_minutes * 60
    last = ""
    while True:
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "denwix-autopublisher-healthcheck"})
            ok = r.status_code == 200 and (NAME != "gitbook" or slug in r.text)
            last = f"HTTP {r.status_code}"
            if ok:
                print(f"live OK: {url} ({slug or 'home'})")
                return 0
        except requests.RequestException as exc:
            last = exc.__class__.__name__
        if time.time() > deadline:
            print(f"::error::{T['brand']}: newest post not live at {url} ({last})")
            return 1
        time.sleep(30)


def _gh(*args: str) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=False).stdout.strip()


def _title() -> str:
    return f"Autopublish problem: {T['brand']} ({NAME})"


def alert_open(why: str) -> int:
    run = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}" \
          f"/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
    hint = {
        "gitbook": "Agar post repo mein hai lekin site par nahi: GitBook > Git Sync check karein (Synced hona chahiye).",
        "surge": "Agar deploy fail hua: SURGE_LOGIN / SURGE_PASSWORD secrets check karein.",
        "firebase": "Agar deploy fail hua: FIREBASE_SERVICE_ACCOUNT secret check karein.",
        "cloudflare": "Agar deploy fail hua: CLOUDFLARE_API_TOKEN check karein.",
        "neocities": "Agar upload fail hua: NEOCITIES_API_KEY check karein.",
        "gitlab": "Agar push ya pipeline fail hui: GITLAB_TOKEN (scope api) check karein, ya GitLab par phone verification maang raha ho to kar dein.",
    }.get(NAME, "")
    body = (f"{why}\n\nRun: {run}\n\nAgar sab AI providers fail hue: GROQ_API_KEY badlein, ya backup ke liye "
            f"GEMINI_API_KEY / OPENROUTER_API_KEY secret daal dein.\n{hint}\n\n"
            "Agla kamyab run is issue ko khud band kar dega.")
    _gh("label", "create", LABEL, "--color", "d93f0b", "--force")
    num = _gh("issue", "list", "--label", LABEL, "--state", "open", "--search", _title() + " in:title",
              "--json", "number", "-q", ".[0].number")
    if num:
        _gh("issue", "comment", num, "--body", body)
    else:
        _gh("issue", "create", "--title", _title(), "--label", LABEL, "--body", body)
    return 0


def alert_close() -> int:
    num = _gh("issue", "list", "--label", LABEL, "--state", "open", "--search", _title() + " in:title",
              "--json", "number", "-q", ".[0].number")
    if num:
        _gh("issue", "close", num, "--comment", "Theek ho gaya: aaj ka run kamyab raha.")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "live":
        sys.exit(live())
    if cmd == "alert-open":
        sys.exit(alert_open(sys.argv[2] if len(sys.argv) > 2 else "Run failed"))
    if cmd == "alert-close":
        sys.exit(alert_close())
    sys.exit("usage: python -m src.health live|alert-open WHY|alert-close")
