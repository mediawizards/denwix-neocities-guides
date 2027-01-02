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
    # the Cloudflare handbook walks the list from the end, so on any day the three sites cover different tools
    # and the Surge recipes start from the middle of the list
    if TARGET == "cloudflare":
        order = list(reversed(tools))
    elif TARGET == "surge":
        order = tools[len(tools) // 2:] + tools[:len(tools) // 2]
    elif TARGET == "gitbook":  # GitBook explainers start three quarters of the way in
        k = len(tools) * 3 // 4
        order = tools[k:] + tools[:k]
    elif TARGET in ("pages", "huggingface", "quarto"):  # each starts at its own place, so the sites differ on any day
        k = int(len(tools) * {"pages": 0.15, "huggingface": 0.35, "quarto": 0.62}[TARGET])
        order = tools[k:] + tools[:k]
    else:
        order = tools
    for t in order:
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
            files += [os.path.join(gdir, n) for n in os.listdir(gdir) if n.endswith((".html", ".md"))]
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


def _topic_slug(name: str) -> str:
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", name.lower())).strip("-") or "other"


def topics_of(history: dict) -> tuple[list[dict], dict]:
    """Group guides by their tool's category. Returns (topic list sorted by size, slug -> guides newest first)."""
    cat = {t["slug"]: t.get("category") or "Other" for t in load_tools()}
    groups: dict = {}
    names: dict = {}
    for g in card_list(history):
        name = cat.get(g.get("tool_slug"), "Other")
        ts = _topic_slug(name)
        names[ts] = name
        groups.setdefault(ts, []).append(g)
    topics = [{"slug": ts, "name": names[ts], "count": len(v)} for ts, v in groups.items()]
    topics.sort(key=lambda t: (-t["count"], t["name"]))
    return topics, groups


def _write(rel: str, text: str) -> str:
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return rel


def list_pages(history: dict) -> list[tuple[str, str, str, str, str, list, int, int]]:
    """Every archive/topic listing page: (base, kicker, heading, lede, description, cards, page, pages)."""
    sec = template.T["section"].lower()
    brand = template.BRAND
    allg = card_list(history)
    topics, groups = topics_of(history)
    out = []

    def paged(base, kicker, heading, lede, desc, guides):
        per = template.PER_PAGE
        pages = max(1, -(-len(guides) // per))
        for p in range(1, pages + 1):
            out.append((base, kicker, heading, lede, desc, guides[(p - 1) * per:p * per], p, pages))

    paged("archive", "Archive", f"All {sec}",
          f"Every {sec[:-1]} on {brand}, newest first.",
          f"The full list of {len(allg)} {sec} on {brand}, newest first, with short summaries.", allg)
    for t in topics:
        low = t["name"] if t["name"].isupper() else t["name"].lower()  # keep "SEO", lower "Images"
        paged(f"topics/{t['slug']}", "Topic", f"{t['name']} {sec}",
              f"{t['count']} {sec} about {low} tools and tasks, newest first.",
              f"{t['name']} {sec} on {brand}: {t['count']} short, practical {sec} about "
              f"{low} tasks, newest first.", groups[t["slug"]])
    return out


def render_md_guide(meta: dict, art: dict, shot: bool) -> str:
    """GitBook page: front matter description, H1, lede, optional screenshot, the article markdown."""
    desc = meta["description"].replace('"', "'")
    img = (f"\n![The {art['tool_slug'].replace('-', ' ')} tool on Denwix](img/{art['slug']}.webp)\n"
           if shot else "")
    return (f'---\ndescription: "{desc}"\n---\n\n# {meta["title"]}\n\n{meta["lede"]}\n{img}\n'
            f'{art["markdown"].strip()}\n')


_MD_FOOTER = ("\n---\n\nTools referenced live at [denwix.com](https://denwix.com/). Follow Denwix on "
              "[Facebook](https://facebook.com/denwix), "
              "[Bluesky](https://bsky.app/profile/denwix.bsky.social), "
              "[Tumblr](https://denwix.tumblr.com/), [Telegram](https://t.me/mediainfotainment1) and "
              "[Discord](https://discord.gg/7phNGrStdx).\n")


def rebuild_gitbook(history: dict) -> list[str]:
    """README.md (home) + SUMMARY.md (sidebar grouped by topic) for the GitBook space."""
    topics, groups = topics_of(history)
    latest = card_list(history)[:10]
    lines = ["# Denwix Explainers", "",
             "Plain-language explainers for everyday web jobs: what a thing is, how it works, and how to "
             "do it with a free browser tool from [Denwix](https://denwix.com/free-tools/). No sign-up, "
             "nothing to install.", "", "## Latest explainers", ""]
    lines += [f"* [{g['title']}](guides/{g['slug']}.md) - {g['card_blurb']}" for g in latest]
    readme = "\n".join(lines) + "\n" + _MD_FOOTER
    summ = ["# Table of contents", "", "* [Denwix Explainers](README.md)", ""]
    for t in topics:
        summ += [f"## {t['name']}", ""]
        summ += [f"* [{g['title']}](guides/{g['slug']}.md)" for g in groups[t["slug"]]]
        summ.append("")
    return [_write("README.md", readme), _write("SUMMARY.md", "\n".join(summ))]


def rebuild_index(history: dict) -> list[str]:
    """Write the home page plus every archive/topic page. Returns their site-relative paths."""
    if TARGET == "gitbook":
        return rebuild_gitbook(history)
    topics, _ = topics_of(history)
    allg = card_list(history)
    written = [_write("index.html", template.render_home(allg, topics, len(allg)))]
    for base, kicker, heading, lede, desc, cards, page, pages in list_pages(history):
        html = template.render_list(base, kicker, heading, lede, desc, cards, page, pages, topics)
        written.append(_write(template.page_url(base, page).lstrip("/"), html))
    return written


def write_fixed_pages() -> None:
    """about.html, 404.html and robots.txt of the sites that src/hosts.py sends."""
    _write("about.html", template.render_about())
    _write("404.html", template.render_404())
    _write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {template.SITE}/sitemap.xml\n")


def rebuild_sitemap(history: dict) -> None:
    if TARGET == "gitbook":  # GitBook builds its own sitemap
        return
    slugs = [g["slug"] for g in history.get("guides", [])]
    pages = [template.page_url(b, p).lstrip("/") for b, *_rest, p, _n in list_pages(history)]
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(template.render_sitemap(slugs, pages))


def all_site_files() -> list[tuple[str, str]]:
    """Every deployable file on the site: pages, styles, feeds and guide images.
    Used for a one-off full refresh (--full-deploy) so hand-edited pages go live too."""
    out: list[tuple[str, str]] = []
    for name in sorted(os.listdir(ROOT)):
        if name.endswith((".html", ".css", ".xml", ".txt")):
            out.append((name, os.path.join(ROOT, name)))
    tdir = os.path.join(ROOT, "topics")
    if os.path.isdir(tdir):
        for name in sorted(os.listdir(tdir)):
            if name.endswith(".html"):
                out.append((f"topics/{name}", os.path.join(tdir, name)))
    if os.path.isdir(GUIDES_DIR):
        for name in sorted(os.listdir(GUIDES_DIR)):
            if name.endswith(".html"):
                out.append((f"guides/{name}", os.path.join(GUIDES_DIR, name)))
        img = os.path.join(GUIDES_DIR, "img")
        if os.path.isdir(img):
            for name in sorted(os.listdir(img)):
                out.append((f"guides/img/{name}", os.path.join(img, name)))
    return out
