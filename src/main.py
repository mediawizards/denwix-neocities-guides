"""Daily run: write a new tutorial with Groq, screenshot the tool, build the page
and deploy it to Neocities. Designed to run in GitHub Actions. Nothing runs on a local PC.

  python -m src.main                 # one guide, screenshot, deploy
  python -m src.main --count 1 --dry-run   # build locally, do not deploy
  python -m src.main --no-shot       # skip the screenshot
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import random
import sys

from . import content, deploy, readability_check, seo, site, template
from .gh_models import ChainLLM, LLMError, make_llm
from .screenshot import capture

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("main")

MAX_TRIES = 4
MAX_OVERLAP = 0.08


def unique_slug(slug: str, taken: set) -> str:
    if slug not in taken:
        return slug
    i = 2
    while f"{slug}-{i}" in taken:
        i += 1
    return f"{slug}-{i}"


def generate_one(llm: ChainLLM, tool: dict, history: dict) -> dict | None:
    avoid = [g["title"] for g in history["guides"]]
    existing = site.guide_texts()
    angle = random.choice({"firebase": content.ANGLES_NOTES, "cloudflare": content.ANGLES_HANDBOOK, "surge": content.ANGLES_RECIPES, "gitbook": content.ANGLES_EXPLAINERS, **content.EXTRA_ANGLES}.get(site.TARGET, content.ANGLES))
    feedback = ""
    best: dict | None = None
    best_score = 1 << 30
    for attempt in range(1, MAX_TRIES + 1):
        try:
            raw = llm.complete(content.SYSTEM, content.build_prompt(tool, angle, avoid, feedback))
            art = content.normalize(content.parse_json(raw), tool)
        except LLMError as exc:
            if "Every AI provider failed" in str(exc):
                raise  # nothing answers right now: stop, the workflow's later retry run tries again
            feedback = f"your last reply was not valid JSON ({str(exc)[:80]}); return ONE valid JSON object"
            log.warning("Draft %d parse problem: %s", attempt, exc)
            continue
        except ValueError as exc:
            feedback = f"your last reply was not valid JSON ({str(exc)[:80]}); return ONE valid JSON object"
            log.warning("Draft %d parse problem: %s", attempt, exc)
            continue
        problems = content.validate(art)
        ratio = content.overlap_ratio(art["markdown"], existing)
        if ratio > MAX_OVERLAP:
            problems.append(f"too similar to an existing guide ({ratio:.0%}); use different wording and examples")
        # readability gate: same five formulas as denwix.com/readability-score-checker
        rscore = readability_check.score(art["markdown"])
        rprobs = readability_check.problems(rscore)
        # on-page SEO gate: Yoast-style focus-keyphrase rules
        sprobs = seo.problems(art)
        problems += rprobs + sprobs
        if not problems:
            log.info("Draft %d passed (readability %s, SEO green)", attempt,
                     f"{rscore['ease']:.0f}" if rscore else "skipped")
            return art
        # keep the cleanest attempt so we never publish the worst draft
        if len(problems) < best_score:
            best, best_score = art, len(problems)
        parts = [p for p in problems if not p.startswith(("readability:", "seo:"))]
        feedback = "; ".join(parts)
        for extra in (readability_check.feedback(rscore), seo.feedback(art)):
            if extra:
                feedback = (feedback + "\n" + extra) if feedback else extra
        log.warning("Draft %d needs work: %s", attempt, "; ".join(problems))
    return best  # publish the cleanest effort rather than nothing


def build_and_record(art: dict, history: dict, do_shot: bool) -> dict:
    name = next((t["name"] for t in site.load_tools() if t["slug"] == art["tool_slug"]), art["tool_slug"].replace("-", " "))
    art["markdown"] = content.ensure_link(art["markdown"], name, art["tool_url"])  # the best draft may still miss it
    taken = site.existing_slugs(history)
    art["slug"] = unique_slug(art["slug"], taken)
    meta = {k: art[k] for k in ("slug", "title", "description", "kicker", "meta_line", "lede")}
    meta["keyphrase"] = art.get("keyphrase", "")
    meta["date"] = dt.date.today().isoformat()

    uploads = []
    if do_shot:
        img_rel = f"guides/img/{art['slug']}.webp"
        img_abs = os.path.join(site.ROOT, img_rel)
        tool = next((t for t in site.load_tools() if t["slug"] == art["tool_slug"]), None)
        shot = capture(art["tool_url"], img_abs) if tool else None
        if shot:
            meta["figure_html"] = content.figure_html(f"/{img_rel}",
                                                       f"The {art['tool_slug'].replace('-', ' ')} tool on Denwix",
                                                       "The Denwix tool this guide refers to.")
            meta["og_image"] = f"{template.SITE}/{img_rel}"
            uploads.append((img_rel, img_abs))

    if site.TARGET == "gitbook":
        page = site.render_md_guide(meta, art, shot=bool(meta.get("figure_html")))
        guide_rel = f"guides/{art['slug']}.md"
    else:
        body_html = content.markdown_to_html(art["markdown"])
        page = template.render_guide(meta, body_html)
        guide_rel = f"guides/{art['slug']}.html"
    guide_abs = os.path.join(site.ROOT, guide_rel)
    os.makedirs(os.path.dirname(guide_abs), exist_ok=True)
    with open(guide_abs, "w", encoding="utf-8") as f:
        f.write(page)
    uploads.insert(0, (guide_rel, guide_abs))

    history["guides"].append({
        "slug": art["slug"], "title": art["title"],
        "card_title": art["card_title"] or art["title"][:40],
        "card_blurb": art["card_blurb"] or art["description"][:90],
        "tool_slug": art["tool_slug"], "date": dt.date.today().isoformat(), "origin": "auto",
    })
    used = history["used_tool_slugs"]
    if art["tool_slug"] in used:
        used.remove(art["tool_slug"])
    used.append(art["tool_slug"])
    return {"uploads": uploads, "title": art["title"], "slug": art["slug"]}


EVERY_DAYS = 3  # owner 2026-12-26: one guide every 3 days per site, so hosts do not see it as spam


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-shot", action="store_true")
    ap.add_argument("--full-deploy", action="store_true",
                    help="re-upload every site file (one-off refresh of hand-edited pages)")
    ap.add_argument("--rebuild-only", action="store_true",
                    help="no new guide: just rebuild home/archive/topic pages + sitemap and deploy them")
    ap.add_argument("--skip-if-done-today", action="store_true",
                    help="scheduled runs: do nothing if a post went out in the last EVERY_DAYS days")
    args = ap.parse_args(argv)

    history = site.load_history()
    since = (dt.date.today() - dt.timedelta(days=EVERY_DAYS)).isoformat()
    if args.skip_if_done_today and any(g.get("date", "") > since for g in history["guides"]):
        log.info("A post went out in the last %d days; nothing to do", EVERY_DAYS)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                out.write("skipped=true\n")
        return 0
    tools = site.load_tools()
    # heartbeat: a daily file change keeps the scheduled workflow from auto-disabling after inactivity
    with open(os.path.join(site.ROOT, "data", "last_run.txt"), "w", encoding="utf-8") as _hb:
        _hb.write(dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") + " run started\n")
    llm = make_llm()
    all_uploads: list[tuple[str, str]] = []
    made = 0

    for _ in range(0 if args.rebuild_only else max(1, args.count)):
        tool = site.pick_tool(tools, history)
        log.info("Writing a guide about: %s", tool["name"])
        try:
            art = generate_one(llm, tool, history)
        except Exception as exc:  # noqa: BLE001
            log.error("Generation failed for %s: %s", tool["name"], exc)
            # rotate the tool to the back so the next run tries a different one
            used = history["used_tool_slugs"]
            if tool["slug"] in used:
                used.remove(tool["slug"])
            used.append(tool["slug"])
            continue
        if not art:
            continue
        result = build_and_record(art, history, do_shot=not args.no_shot)
        all_uploads += result["uploads"]
        made += 1
        log.info("Built guide: %s (%s)", result["title"], result["slug"])

    if made == 0 and not args.rebuild_only:
        log.error("No guide produced this run")
        return 1

    listing = site.rebuild_index(history)  # home + archive + topic pages
    site.rebuild_sitemap(history)
    all_uploads += [(rel, os.path.join(site.ROOT, rel)) for rel in listing + ["sitemap.xml"]]

    if args.full_deploy:
        extra = site.all_site_files()
        have = {d for d, _ in all_uploads}
        all_uploads += [(d, a) for d, a in extra if d not in have]
        log.info("Full deploy: %d site files queued", len(all_uploads))

    if args.dry_run:
        log.info("Dry run: built %d guide(s), skipping deploy", made)
    elif site.TARGET in ("firebase", "cloudflare", "surge", "gitbook", "pages", "huggingface", "quarto"):
        # these deploy the whole site folder in the workflow step after this script
        log.info("Built %d file(s); %s deploy runs in the next workflow step", len(all_uploads), site.TARGET)
    else:
        deploy.upload(all_uploads)
        log.info("Deployed %d file(s) to Neocities", len(all_uploads))

    site.save_json(site.HISTORY, history)
    log.info("Done. %d guide(s) this run.", made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
