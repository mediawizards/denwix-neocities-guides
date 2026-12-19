"""Readability gate: the same five formulas as https://denwix.com/readability-score-checker/.

score.mjs is a straight copy of the site's text-kit.js, run with Node, so a guide scores here
exactly what it scores when pasted into the Denwix tool. On GitHub-hosted runners Node is
preinstalled; if Node is missing the gate is skipped gracefully (score() returns None).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parent / "readability" / "score.mjs"
CFG = {"min_ease": 60, "max_ease": 90, "max_avg_sentence_words": 20,
       "long_sentence_words": 25, "max_long_sentences": 3}


def plain_text(markdown: str) -> str:
    """Prose only: what a reader reads as sentences. Code, tables, images, headings and captions left out."""
    t = re.sub(r"```.*?```", " ", markdown, flags=re.S)
    t = re.sub(r"^\s*\|.*$", "", t, flags=re.M)                 # tables
    t = re.sub(r"^\s*#{1,6}\s.*$", "", t, flags=re.M)            # headings
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)                  # images
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)               # links -> text
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", t, flags=re.M)     # list markers
    t = re.sub(r"[*_]{1,3}", "", t)
    t = re.sub(r"^\s*(?:-{3,}|>)\s*", "", t, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def score(markdown: str) -> dict | None:
    """Scores from the site's script, or None when Node is not installed (gate then skipped)."""
    node = shutil.which("node")
    if not node:
        return None
    try:
        out = subprocess.run([node, str(SCRIPT), str(CFG["long_sentence_words"])], input=plain_text(markdown),
                             capture_output=True, text=True, encoding="utf-8", timeout=60, check=True).stdout
        return json.loads(out)
    except (subprocess.SubprocessError, ValueError):
        return None


def problems(result: dict | None) -> list[str]:
    """What keeps the text out of a good score; empty list = good enough."""
    if result is None:
        return []
    if not result.get("ok"):
        return ["readability: no full sentences found"]
    out = []
    ease, wps, long = result["ease"], result["wps"], result["long"]
    if ease < CFG["min_ease"]:
        why = (f"average sentence is {wps:.0f} words" if wps > CFG["max_avg_sentence_words"]
               else f"{result.get('poly_pct', 0):.0f}% of words have 3+ syllables")
        out.append(f"readability: Flesch Reading Ease {ease:.0f} ({result['band']}), needs {CFG['min_ease']}+; {why}")
    elif wps > CFG["max_avg_sentence_words"]:
        out.append(f"readability: average sentence is {wps:.0f} words, keep it {CFG['max_avg_sentence_words']} or less")
    if ease > CFG["max_ease"] or (ease >= 80 and wps < 9):
        out.append(f"readability: score {ease:.0f} with {wps:.0f}-word sentences reads chopped; join some short sentences")
    if len(long) > CFG["max_long_sentences"]:
        out.append(f"readability: {len(long)} sentences run past {CFG['long_sentence_words']} words "
                   f"(max {CFG['max_long_sentences']})")
    return out


def feedback(result: dict | None) -> str:
    """Instructions for the model: the problems plus the longest sentences to split."""
    probs = problems(result)
    if not probs:
        return ""
    lines = ["; ".join(probs),
             "Fix by splitting long sentences and using plain, short words; keep every fact, section, "
             "table, link and the tool link. Sentences to split:"]
    for item in (result or {}).get("long", [])[:6]:
        lines.append(f'- ({item["words"]} words) "{item["text"][:220]}"')
    return "\n".join(lines)
