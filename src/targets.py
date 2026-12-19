"""Which site this run builds. SITE_TARGET=neocities (default), firebase, cloudflare, surge or render.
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
    # Render static site (repo-connected, Root Directory render-site): Render deploys on every push there
    "render": {
        "root": os.path.join(REPO, "render-site"),
        "site": "https://denwix-answers.onrender.com",
        "brand": "Denwix Answers",
        "brand_a": "Denwix", "brand_b": "Answers",
        "host": "Render",
        "section": "Answers",
        "back": "&larr; Back to all answers",
    },
}

NAME = os.environ.get("SITE_TARGET", "neocities").strip().lower() or "neocities"
if NAME not in TARGETS:
    raise SystemExit(f"Unknown SITE_TARGET {NAME!r}; use one of {', '.join(TARGETS)}")
T = TARGETS[NAME]
