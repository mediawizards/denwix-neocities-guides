"""Month-end email: every article link the GitHub automations made this month.

Sources
  * this repo: Neocities, Firebase, Cloudflare, Surge, GitBook (data/history.json per site)
  * mediawizards/denwix-content-automation (public, checked out to ./content): dev.to, GitHub Pages blog,
    whiz.pub, ZyVOP, Telegraph and every other syndication URL, plus Mastodon daily tool posts
  * the bookmarking sites (data/bookmarks.json of the same repo)
  * denwix.com blog posts from the site's RSS feed (best effort)

Body = this month's links grouped by site. Attachment = CSV of ALL links ever made.
Runs on days 28-31 and only sends on the last day of the month (unless --force).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import email.utils
import html
import io
import json
import os
import smtplib
import ssl
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.message import EmailMessage

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from src.targets import TARGETS  # noqa: E402

TO = os.environ["REPORT_TO"]  # secret
SITE_NAMES = {"neocities": "Neocities (denwix.neocities.org)", "firebase": "Firebase (denwix.web.app)",
              "cloudflare": "Cloudflare (denwix-handbook)", "surge": "Surge (denwix.surge.sh)",
              "gitbook": "GitBook (Denwix Explainers)"}
PLATFORM_NAMES = {"devto": "dev.to", "whiz": "whiz.pub", "zyvop": "ZyVOP", "telegraph": "Telegraph",
                  "mastodon": "Mastodon", "bluesky": "Bluesky", "blogger": "Blogger", "wordpress": "WordPress.com",
                  "ghost": "Ghost", "tumblr": "Tumblr", "writeas": "Write.as", "mataroa": "Mataroa", "wix": "Wix", "netlify": "Netlify",
                  "pages": "GitHub Pages blog"}


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def day(s: str) -> str:
    return (s or "")[:10]


def static_sites() -> list[dict]:
    rows = []
    for name, t in TARGETS.items():
        for g in load(os.path.join(t["root"], "data", "history.json")).get("guides", []):
            slug = g.get("slug")
            if not slug:
                continue
            url = f"{t['site']}/guides/{slug}" + ("" if name == "gitbook" else ".html")
            rows.append({"date": g.get("date", ""), "site": SITE_NAMES.get(name, name),
                         "title": g.get("title", slug), "url": url})
    return rows


def content_repo(root: str) -> list[dict]:
    rows, seen = [], set()
    h = load(os.path.join(root, "data", "history.json"))
    pages_base = "https://mediawizards.github.io/denwix-content-automation/posts/"

    def add(date, platform, title, url):
        if url and url.startswith("http") and url not in seen:
            seen.add(url)
            rows.append({"date": day(date), "site": PLATFORM_NAMES.get(platform, platform),
                         "title": title, "url": url})

    for a in h.get("articles", []):
        if a.get("status") not in ("published", "publish_unavailable", "publish_failed") or a.get("dry_run"):
            continue
        when = a.get("published_at") or a.get("created_at", "")
        title = a.get("title", a.get("tool_name", ""))
        for p, u in (a.get("urls") or {}).items():
            add(when, p, title, u)
        for p, d in (a.get("destinations") or {}).items():
            if isinstance(d, dict) and d.get("status") == "published":
                add(when, p, title, d.get("url"))
        for p, d in (a.get("syndication") or {}).items():
            if isinstance(d, dict) and d.get("status") == "published":
                add(d.get("at") or when, p, title, d.get("url") or d.get("post_url"))
        if not a.get("variant_of") and a.get("path") and "devto" in (a.get("urls") or {}):
            name = os.path.basename(a["path"])
            add(when, "pages", title, pages_base + (name[11:] or name) + "/")
    for p in h.get("daily_promos", []):
        if p.get("status") == "published":
            add(p.get("at") or p.get("date"), "mastodon", f"Tool post: {p.get('name', '')}", p.get("post_url"))
    for fname, plat in (("zyvop-published.json", "zyvop"), ("whiz-published.json", "whiz")):
        d = load(os.path.join(root, "data", fname))
        for item in d if isinstance(d, list) else d.get("posts", []) if isinstance(d, dict) else []:
            if isinstance(item, dict):
                add(item.get("at") or item.get("date"), plat, item.get("title", ""), item.get("url"))
    for p in load(os.path.join(root, "data", "bookmarks.json")).get("posts", []):
        if p.get("story"):  # only stories that were seen live
            add(p.get("at"), f"Bookmark: {p['site']}", p.get("title", ""), p["story"])
    cfg = load(os.path.join(root, "config", "settings.json"))
    if isinstance(cfg, dict) and cfg.get("publishing", {}).get("devto", {}).get("account_closed"):
        rows = [r for r in rows if "://dev.to/" not in (r.get("url") or "")]  # closed account: those links are dead
    return rows


def denwix_posts() -> tuple[list[dict], str]:
    try:
        req = urllib.request.Request("https://denwix.com/feed/",
                                     headers={"User-Agent": "DenwixMonthlyReport/1.0 (+https://denwix.com)"})
        xml = urllib.request.urlopen(req, timeout=30).read()
        rows = []
        for it in ET.fromstring(xml).iter("item"):
            pub = it.findtext("pubDate") or ""
            try:
                d = email.utils.parsedate_to_datetime(pub).date().isoformat()
            except (TypeError, ValueError):
                d = ""
            rows.append({"date": d, "site": "denwix.com blog", "title": it.findtext("title") or "",
                         "url": it.findtext("link") or ""})
        return rows, ""
    except Exception as e:  # feed blocked or down: report says so, rest still sends
        return [], f"denwix.com feed could not be read ({type(e).__name__})."


def build(month: str, rows: list[dict], note: str):
    this = sorted([r for r in rows if r["date"].startswith(month)], key=lambda r: (r["site"], r["date"]))
    groups: dict[str, list[dict]] = {}
    for r in this:
        groups.setdefault(r["site"], []).append(r)
    label = dt.date.fromisoformat(month + "-01").strftime("%B %Y")

    text = [f"Denwix article links - {label}", f"This month: {len(this)} links. All time: {len(rows)} (CSV attached).", ""]
    parts = [f"<h2>Denwix article links &ndash; {label}</h2>",
             f"<p><b>{len(this)}</b> new links this month. All {len(rows)} links ever made are in the attached CSV.</p>"]
    for site in sorted(groups):
        items = groups[site]
        text.append(f"== {site} ({len(items)})")
        parts.append(f"<h3>{html.escape(site)} ({len(items)})</h3><ol>")
        for r in items:
            text.append(f"{r['date']}  {r['title']}\n    {r['url']}")
            parts.append(f'<li>{r["date"]} &middot; <a href="{html.escape(r["url"])}">{html.escape(r["title"] or r["url"])}</a></li>')
        parts.append("</ol>")
        text.append("")
    if note:
        text.append(note)
        parts.append(f"<p><i>{html.escape(note)}</i></p>")

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["date", "site", "title", "url"])
    w.writeheader()
    w.writerows(sorted(rows, key=lambda r: (r["date"], r["site"])))
    return f"Denwix article links - {label} ({len(this)} new)", "\n".join(text), "".join(parts), buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", default=os.path.join(REPO, "content"))
    ap.add_argument("--month", help="YYYY-MM (default: current month, UTC)")
    ap.add_argument("--force", action="store_true", help="send even if today is not the last day")
    ap.add_argument("--dry-run", action="store_true", help="print, do not email")
    a = ap.parse_args()

    today = dt.datetime.now(dt.timezone.utc).date()
    if not a.force and (today + dt.timedelta(days=1)).day != 1:
        print(f"{today} is not the last day of the month; nothing to send.")
        return
    month = a.month or today.strftime("%Y-%m")

    rows = static_sites() + content_repo(a.content)
    wp, note = denwix_posts()
    rows += wp
    subject, text, body, csv_text = build(month, rows, note)
    print(subject)
    print(text)
    if a.dry_run:
        return

    msg = EmailMessage()
    user = os.environ["SMTP_USER"]
    msg["From"] = f"Denwix Reports <{user}>"
    msg["To"] = TO
    msg["Subject"] = subject
    msg.set_content(text)
    msg.add_alternative(f"<html><body style='font-family:Arial,sans-serif'>{body}</body></html>", subtype="html")
    msg.add_attachment(csv_text.encode("utf-8"), maintype="text", subtype="csv",
                       filename=f"denwix-all-article-links-{month}.csv")
    # Gmail cuts long emails, so this month's full list is also a page of its own
    msg.add_attachment(f"<meta charset='utf-8'>{body}".encode("utf-8"), maintype="text", subtype="html",
                       filename=f"denwix-links-{month}.html")
    host, port = os.environ.get("SMTP_HOST", "smtp.hostinger.com"), int(os.environ.get("SMTP_PORT", "465"))
    with smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=60) as s:
        s.login(user, os.environ["SMTP_PASS"])
        s.send_message(msg)
    print("Sent to the owner")


if __name__ == "__main__":
    main()
