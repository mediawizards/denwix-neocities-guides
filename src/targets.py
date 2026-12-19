"""Which site this run builds. SITE_TARGET=neocities (default) or firebase.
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
}

NAME = os.environ.get("SITE_TARGET", "neocities").strip().lower() or "neocities"
if NAME not in TARGETS:
    raise SystemExit(f"Unknown SITE_TARGET {NAME!r}; use one of {', '.join(TARGETS)}")
T = TARGETS[NAME]
