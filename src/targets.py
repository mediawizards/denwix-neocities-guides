"""Which site this run builds. SITE_TARGET=neocities (default), firebase, cloudflare, surge, gitbook or gitlab.
Both share data/tools.json and the Groq key; each has its own pages, history and look."""
from __future__ import annotations

import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TARGETS = {
    "neocities": {
        "root": REPO,
        "site": "https://denwix.neocities.org",
        "brand": "Denwix Guides",
        "brand_a": "Denwix", "brand_b": "Guides",
        "host": "Neocities",
        "section": "Guides",
        "back": "&larr; Back to all guides",
    },
    "firebase": {
        "root": os.path.join(REPO, "firebase-site"),
        "site": "https://denwix.web.app",
        "brand": "Denwix Notes",
        "brand_a": "Denwix", "brand_b": "Notes",
        "host": "Firebase",
        "section": "Notes",
        "back": "&larr; Back to all notes",
    },
    # Cloudflare Workers Static Assets (the token has Workers edit, not Pages): denwix-handbook.denwix.workers.dev
    "cloudflare": {
        "root": os.path.join(REPO, "cloudflare-site"),
        "site": "https://denwix-handbook.denwix.workers.dev",
        "brand": "Denwix Handbook",
        "brand_a": "Denwix", "brand_b": "Handbook",
        "host": "Cloudflare",
        "section": "Lessons",
        "back": "&larr; Back to all lessons",
    },
    # surge.sh static hosting: denwix.surge.sh (CNAME file in surge-site/), deployed with the surge CLI
    "surge": {
        "root": os.path.join(REPO, "surge-site"),
        "site": "https://denwix.surge.sh",
        "brand": "Denwix Recipes",
        "brand_a": "Denwix", "brand_b": "Recipes",
        "host": "Surge",
        "section": "Recipes",
        "back": "&larr; Back to all recipes",
    },
    # GitBook docs site fed by Git Sync (GitHub -> GitBook, project directory gitbook-site): markdown, not HTML
    "gitbook": {
        "root": os.path.join(REPO, "gitbook-site"),
        "site": "https://media-wizards-agency.gitbook.io/denwix-explainers",
        "brand": "Denwix Explainers",
        "brand_a": "Denwix", "brand_b": "Explainers",
        "host": "GitBook",
        "section": "Explainers",
        "back": "Back to all explainers",
    },
    # GitLab Pages user site <username>.gitlab.io; the workflow finds the username with GITLAB_TOKEN and
    # sets GITLAB_PAGES_URL, then pushes the built site to that GitLab project whose CI publishes public/
    "gitlab": {
        "root": os.path.join(REPO, "gitlab-site"),
        "site": (os.environ.get("GITLAB_PAGES_URL") or "https://denwix.gitlab.io").rstrip("/"),
        "brand": "Denwix Checklists",
        "brand_a": "Denwix", "brand_b": "Checklists",
        "host": "GitLab Pages",
        "section": "Checklists",
        "back": "&larr; Back to all checklists",
    },
}

NAME = os.environ.get("SITE_TARGET", "neocities").strip().lower() or "neocities"
if NAME not in TARGETS:
    raise SystemExit(f"Unknown SITE_TARGET {NAME!r}; use one of {', '.join(TARGETS)}")
T = TARGETS[NAME]
