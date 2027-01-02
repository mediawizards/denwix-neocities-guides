"""Turn a Denwix tool fact sheet into an original tutorial guide via GitHub Models,
then render it to HTML that matches the site's style."""
from __future__ import annotations

import json
import logging
import re

import markdown as md_lib

from .targets import NAME as TARGET

log = logging.getLogger("content")

SYSTEM = """You are an experienced web developer who writes short, honest, practical tutorials in plain English.
Rules you never break:
- Describe ONLY what the TOOL FACTS state. Never invent features, numbers, studies, quotes or dates.
- Every tip must be your own, in your own words. Do not copy phrasing from the facts or from anywhere.
- No marketing fluff, no keyword stuffing, no comparisons with named competitor products.
- Write for a real reader: concrete steps, realistic examples, plain everyday words.
- Readability matters: short sentences (mostly under 18 words, none over 25), common words.
- Use ONLY the one ALLOWED LINK, as a natural inline markdown link, once or twice at most.
- SEO: pick one focus keyphrase (2-4 words a person would search) and use it naturally in the title, the
  meta description, the slug, the first paragraph and at least one '## ' subheading, and a few times in
  the body — never stuffed.
Return one valid JSON object and nothing else."""

ANGLES = [
    "a step-by-step beginner tutorial",
    "common mistakes and how to avoid them",
    "a short troubleshooting guide for typical problems",
    "a quick checklist for getting good results",
    "explain the idea first, then show how the tool helps",
    "where this tool fits into a bigger everyday workflow",
]

# Firebase "Denwix Notes" uses a different, problem-first format so it never mirrors the Neocities guides.
ANGLES_NOTES = [
    "a problem-first quick fix note: start from one concrete thing that went wrong, then the fix",
    "a before-and-after note: show a bad example, explain why it fails, then the improved version",
    "a short FAQ note answering the questions people ask most about this job",
    "a cheat sheet note: the key settings or rules in a table, then when to use each one",
    "a five-minute check note: how to test your current result and what to change",
]

# Cloudflare "Denwix Handbook": lesson format, different again from guides (Neocities) and notes (Firebase).
ANGLES_HANDBOOK = [
    "a lesson built around one real scenario: who has the problem, what they try, what finally works",
    "a lesson that explains the key terms first in plain words, then walks through using the tool",
    "a lesson comparing two ways to do the same job, with when each one makes sense",
    "a myths-versus-facts lesson that clears up common wrong beliefs about this task",
    "a lesson written as numbered steps, saying what you should see after each step",
]

# surge.sh "Denwix Recipes": task-recipe format (what you need, steps, expected result), unlike the other three.
ANGLES_RECIPES = [
    "a task recipe: a short 'what you need' list, numbered steps, then what the finished result looks like",
    "a recipe with variations: the basic method first, then two tweaks for different situations",
    "a recipe that warns where it usually goes wrong at each step and how to rescue it",
    "a quick recipe for a busy person: the fastest route first, then optional extra polish",
    "a recipe that starts from a real file or page someone has, and ends with a check that proves it worked",
]

# GitBook "Denwix Explainers": concept-first explainers, different from the other four formats.
ANGLES_EXPLAINERS = [
    "an explainer: what this thing is, how it works under the hood in plain words, then how to use the tool",
    "an explainer that answers 'why does this matter' with one real situation, then the practical steps",
    "an explainer of the key settings or options, what each one changes, and sensible defaults",
    "an explainer that compares the formats or methods involved, with a short table and a recommendation",
    "an explainer of the common terms around this task, each in one plain sentence, then a worked example",
]

# Cloudflare Pages "Denwix Playbook": help with a decision.
ANGLES_PLAYBOOK = [
    "a decision guide: three situations a reader may be in, and the best choice for each one",
    "a 'when to use it and when not to' guide, with honest limits taken from the facts",
    "a guide for one job role (shop owner, teacher, blogger or office worker): where this task turns up in their week",
    "a before-you-publish guide: what to decide first, what to do next, what to check last",
]

# Hugging Face "Denwix Exercises": the reader does a small task. Never claims that we ran a test.
ANGLES_EXERCISES = [
    "a try-it-yourself exercise: a small sample to copy, a task, the steps, then how to check your own answer",
    "three short exercises from easy to hard, each with a hint and a way to check the result",
    "a find-the-mistake exercise: show a faulty sample, ask what is wrong, then explain and fix it",
    "a practice session of ten minutes: what to prepare, what to try, what to notice",
]

# Quarto Pub "Denwix Reference": look-up sheets.
ANGLES_REFERENCE = [
    "a reference sheet: each setting or option in a table with what it does, then notes on the ones people mix up",
    "a glossary sheet: the terms of this task in short entries, then one worked example that uses them",
    "a question-and-answer sheet: short questions as headings, each answered in two or three sentences",
    "a symptom-to-cause sheet: a table of what you see, why it happens and what to change",
]
EXTRA_ANGLES = {"pages": ANGLES_PLAYBOOK, "huggingface": ANGLES_EXERCISES, "quarto": ANGLES_REFERENCE}

BANNED = ["in today's digital", "game-changer", "game changer", "unleash", "delve", "seamless",
          "look no further", "ultimate guide", "cutting-edge", "supercharge", "as an ai"]


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)[:60] or "guide"


def build_prompt(tool: dict, angle: str, avoid_titles: list[str], feedback: str = "") -> str:
    avoid = "\n".join(f"- {t}" for t in avoid_titles[-40:]) or "- (none yet)"
    kp = tool['name'].lower()
    return f"""Write one original tutorial about the free Denwix tool below, from this ANGLE: {angle}

TOOL FACTS (the only source of truth):
name: {tool['name']}
what it does: {tool['facts']}
The facts are short, so the tool may do more than they say. Never write that it cannot do something, never invent
button names, settings or limits, and show an example output only when you are certain it is correct.

ALLOWED LINK (the only URL you may use, as a natural inline markdown link, once or twice):
{tool['name']} -> {tool['url']}

TITLES ALREADY PUBLISHED (yours must cover a clearly different angle, not a reworded copy):
{avoid}

FOCUS KEYPHRASE: choose a 2-4 word phrase a real person would type into Google for this topic
(often "{kp}" or very close). Use it naturally in the title, meta description, slug, first paragraph,
at least one "## " subheading. Put the EXACT keyphrase in the very first sentence of the intro.
Use it about 4-6 times total across the whole guide — natural, never stuffed.

LENGTH: 550-850 words in the markdown body.

STRUCTURE of the markdown body (no H1, the title is separate):
- Start with 1-2 short intro paragraphs (do NOT repeat the lede sentence).
- 4-7 sections with "## " headings. Short paragraphs of 2-4 sentences.
- Include at least one small markdown table built only from the facts (2-3 columns, 3-6 rows).
- Use a numbered or bulleted list where it helps.
- Put the ALLOWED LINK in the section where it is genuinely useful, with natural anchor text.
- End with a short "## Bottom line" paragraph.
- Avoid these phrases: {', '.join(BANNED)}.
{('FIX THESE PROBLEMS FROM YOUR LAST DRAFT: ' + feedback) if feedback else ''}

Return a JSON object with exactly these keys:
{{"title": "clear title 40-60 characters that contains the focus keyphrase, no site name",
  "keyphrase": "the focus keyphrase, 2-4 words, lowercase",
  "slug": "short-kebab-case-slug that contains the keyphrase",
  "description": "meta description 120-156 characters that contains the focus keyphrase",
  "kicker": "one or two word category label",
  "meta_line": "A short guide \u00b7 two lowercase topic words",
  "lede": "one plain sentence that sets up the guide, max 160 characters",
  "card_title": "home-page card title, max 40 characters",
  "card_blurb": "home-page card blurb, max 90 characters",
  "markdown": "the full guide body in markdown"}}"""


def parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    try:
        data = json.loads(text, strict=False)
    except json.JSONDecodeError:
        a, b = text.find("{"), text.rfind("}")
        if a < 0 or b <= a:
            raise ValueError("model reply was not JSON")
        data = json.loads(text[a:b + 1], strict=False)
    if isinstance(data, list) and data:
        data = data[0]
    if not isinstance(data, dict):
        raise ValueError("model JSON is not an object")
    return data


def normalize(data: dict, tool: dict) -> dict:
    body = str(data.get("markdown") or data.get("body") or "").strip()
    body = re.sub(r"^#\s+[^\n]*\n+", "", body)             # drop a stray H1
    body = re.sub(r"!\[[^\]]*\]\(\s*data:[^)]*\)\n?", "", body)  # drop inline data: images
    title = re.sub(r"\s+", " ", str(data.get("title", ""))).strip().strip('"')
    slug = slugify(str(data.get("slug") or title or tool["slug"]))
    kp = str(data.get("keyphrase") or "").strip().lower()[:60] or tool["name"].lower()
    body = ensure_link(body, tool["name"], tool["url"])
    title, body = title.replace("\u2011", "-"), body.replace("\u2011", "-")  # models like the odd non-breaking hyphen
    return {
        "title": title,
        "keyphrase": kp,
        "slug": slug,
        "description": str(data.get("description", "")).strip()[:170],
        "kicker": str(data.get("kicker", tool.get("category", "Guide"))).strip()[:24],
        "meta_line": str(data.get("meta_line", "A short guide")).strip()[:60],
        "lede": str(data.get("lede", "")).strip()[:200],
        "card_title": str(data.get("card_title", title)).strip()[:40],
        "card_blurb": str(data.get("card_blurb", "")).strip()[:90],
        "markdown": body,
        "tool_slug": tool["slug"],
        "tool_url": tool["url"],
    }


def ensure_link(body: str, name: str, url: str) -> str:
    """The tool link is always there: on the first plain mention of the tool in the text, else in a closing line."""
    if f"]({url})" in body:
        return body
    word, code = re.compile(r"(?<![\w\[/-])" + re.escape(name) + r"(?![\w\]/-])", re.I), False
    lines = body.split("\n")
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            code = not code
        elif not code and line.strip() and not line.lstrip().startswith(("#", "|", "!")) and not re.search(r"[`\[<]", line):
            m = word.search(line)
            if m:
                lines[i] = f"{line[:m.start()]}[{m[0]}]({url}){line[m.end():]}"
                return "\n".join(lines)
    return f"{body}\n\nThe tool used here is the [{name}]({url})."


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*", text))


def validate(a: dict) -> list[str]:
    """Return a list of hard problems (empty = good enough to publish)."""
    p = []
    body = a["markdown"]
    if not a["title"]:
        p.append("missing title")
    if not a["slug"]:
        p.append("missing slug")
    if not a["description"] or len(a["description"]) < 80:
        p.append("meta description too short")
    if a["tool_url"] not in body:
        p.append("the allowed tool link is missing from the body")
    h2 = re.findall(r"^##\s+.+$", body, re.M)
    if len(h2) < 3:
        p.append(f"only {len(h2)} '##' sections (need at least 3)")
    w = word_count(body)
    if w < 400:
        p.append(f"too short: {w} words")
    low = body.lower()
    bad = [b for b in BANNED if b in low]
    if bad:
        p.append("remove phrases: " + ", ".join(bad))
    return p


_WORD = re.compile(r"[a-z0-9']+")


def _shingles(text: str, n: int = 8) -> set:
    words = _WORD.findall(text.lower())
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def overlap_ratio(new_text: str, existing_texts: list[str]) -> float:
    """Share of the new text's 8-word phrases that also appear in any existing guide."""
    new = _shingles(new_text)
    if not new:
        return 0.0
    seen: set = set()
    for t in existing_texts:
        seen |= _shingles(t)
    hits = sum(1 for s in new if s in seen)
    return hits / len(new)


_ITEM = re.compile(r"^(?:[-*+]|\d+[.)])\s+")


def space_lists(md: str) -> str:
    """A list right under a paragraph needs an empty line before it, or Python-Markdown prints it as plain text."""
    out, code, prev = [], False, ""
    for line in md.split("\n"):
        if line.lstrip().startswith("```"):
            code = not code
        elif not code and _ITEM.match(line) and prev.strip() and not _ITEM.match(prev) and not prev.startswith((" ", "\t")):
            out.append("")
        out.append(line)
        prev = line
    return "\n".join(out)


def markdown_to_html(md: str) -> str:
    md = space_lists(md)
    html = md_lib.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])
    # add rel=noopener to external links and open denwix in the same tab (internal links are relative)
    html = re.sub(r'<a href="(https?://[^"]+)">', r'<a href="\1" rel="noopener">', html)
    return html


def figure_html(img_path: str, alt: str, caption: str) -> str:
    cap = f'<figcaption class="fig-cap">{caption}</figcaption>' if caption else ""
    return (f'  <figure class="shot">\n    <img src="{img_path}" alt="{alt}" loading="lazy">\n'
            f'    {cap}\n  </figure>')
