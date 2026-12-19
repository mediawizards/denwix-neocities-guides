"""Load state, pick the next tool, and rebuild index.html + sitemap.xml from history."""
from __future__ import annotations

import json
import os
import re

from . import template
from .targets import NAME as TARGET, REPO, TARGETS, T

ROOT = T["root"]
GUIDES_DIR = os.path.join(ROOT, "guides")
HISTORY = os.path.join(ROOT, "data", "history.json")
TOOLS = os.path.join(REPO, "data", "tools.json")  # shared by every target


def load_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_history() -> dict:
    h = load_json(HISTORY)
    h.setdefault("guides", [])
    h.setdefault("used_tool_slugs", [])
    return h


def load_tools() -> list[dict]:
    return load_json(TOOLS)


def pick_tool(tools: list[dict], history: dict) -> dict:
    """Least-recently-used rotation: an unused tool first, else the one used longest ago."""
    used = history.get("used_tool_slugs", [])
    by_slug = {t["slug"]: t for t in tools}
    for t in tools:
        if t["slug"] not in used:
            return t
    # all used at least once: pick the earliest in the used list that still exists
    for slug in used:
        if slug in by_slug:
            return by_slug[slug]
    return tools[0]


def existing_slugs(history: dict) -> set:
    return {g["slug"] for g in history.get("guides", [])}


def guide_texts() -> list[str]:
    """Plain text of every published guide on EVERY target site, for the originality check
    (so the Firebase notes never repeat the Neocities guides and vice versa)."""
    texts = []
    files = []
    for t in TARGETS.values():
        gdir = os.path.join(t["root"], "guides")
        if os.path.isdir(gdir):
            files += [os.path.join(gdir, n) for n in os.listdir(gdir) if n.endswith(".html")]
    for path in files:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
        m = re.search(r"<main>(.*?)</main>", raw, re.S)
        body = m.group(1) if m else raw
        texts.append(re.sub(r"<[^>]+>", " ", body))
    return texts


def card_list(history: dict) -> list[dict]:
    """Home-page cards, newest guide first."""
    return list(reversed(history.get("guides", [])))


def rebuild_index(history: dict) -> None:
    html = template.render_home(card_list(history))
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)


def rebuild_sitemap(history: dict) -> None:
    slugs = [g["slug"] for g in history.get("guides", [])]
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(template.render_sitemap(slugs))


def all_site_files() -> list[tuple[str, str]]:
    """Every deployable file on the site: pages, styles, feeds and guide images.
    Used for a one-off full refresh (--full-deploy) so hand-edited pages go live too."""
    out: list[tuple[str, str]] = []
    for name in sorted(os.listdir(ROOT)):
        if name.endswith((".html", ".css", ".xml", ".txt")):
            out.append((name, os.path.join(ROOT, name)))
    if os.path.isdir(GUIDES_DIR):
        for name in sorted(os.listdir(GUIDES_DIR)):
            if name.endswith(".html"):
                out.append((f"guides/{name}", os.path.join(GUIDES_DIR, name)))
        img = os.path.join(GUIDES_DIR, "img")
        if os.path.isdir(img):
            for name in sorted(os.listdir(img)):
                out.append((f"guides/img/{name}", os.path.join(img, name)))
    return out
