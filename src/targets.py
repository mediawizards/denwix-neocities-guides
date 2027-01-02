"""Which site this run builds. SITE_TARGET=neocities (default), firebase, cloudflare, surge, gitbook, pages, huggingface or quarto.
Both share data/tools.json and the Groq key; each has its own pages, history and look."""
from __future__ import annotations

import json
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
    # Three sites of extra-sites.yml (owner 2027-01-03), sent by src/hosts.py. "site" is only the expected address:
    # the real one is written to <root>/data/host.json when the site is made.
    "pages": {
        "root": os.path.join(REPO, "pages-site"),
        "site": "https://denwix-playbook.pages.dev",
        "project": "denwix-playbook",
        "brand": "Denwix Playbook",
        "brand_a": "Denwix", "brand_b": "Playbook",
        "host": "Cloudflare Pages",
        "section": "Plays",
        "back": "&larr; Back to all plays",
    },
    "huggingface": {
        "root": os.path.join(REPO, "huggingface-site"),
        "site": "https://denwix-denwix-exercises.static.hf.space",
        "project": "denwix-exercises",
        "brand": "Denwix Exercises",
        "brand_a": "Denwix", "brand_b": "Exercises",
        "host": "Hugging Face",
        "section": "Exercises",
        "back": "&larr; Back to all exercises",
    },
    "quarto": {
        "root": os.path.join(REPO, "quarto-site"),
        "site": "https://denwix.quarto.pub/reference-sheets",
        "project": "reference-sheets",
        "brand": "Denwix Reference",
        "brand_a": "Denwix", "brand_b": "Reference",
        "host": "Quarto Pub",
        "section": "Sheets",
        "back": "&larr; Back to all sheets",
    },
}
for _t in TARGETS.values():
    _f = os.path.join(_t["root"], "data", "host.json")
    if os.path.exists(_f):
        with open(_f, encoding="utf-8") as _h:
            _t["site"] = json.load(_h)["url"]

NAME = os.environ.get("SITE_TARGET", "neocities").strip().lower() or "neocities"
if NAME not in TARGETS:
    raise SystemExit(f"Unknown SITE_TARGET {NAME!r}; use one of {', '.join(TARGETS)}")
T = TARGETS[NAME]
