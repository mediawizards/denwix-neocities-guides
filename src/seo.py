"""Yoast-style on-page SEO gate: every guide must earn a green focus-keyphrase score before publish.

Checks mirror the Yoast/Rank Math green rules: focus keyphrase in the SEO title, meta description,
slug, introduction and at least one subheading; a healthy keyphrase density; and sane title/meta
lengths. problems() returns what is not green yet; feedback() tells the model how to fix it.
"""
from __future__ import annotations

import re

from .content import word_count

STOP = {"a", "an", "the", "to", "of", "for", "and", "or", "in", "on", "with", "your", "you", "how"}


def normalize_kp(kp: str) -> str:
    kp = re.sub(r"[^a-z0-9 ]+", " ", (kp or "").lower())
    return re.sub(r"\s+", " ", kp).strip()


def _content_words(kp: str) -> list[str]:
    return [w for w in kp.split() if w not in STOP]


def _has_phrase(text: str, kp: str) -> bool:
    if not kp:
        return False
    pat = r"\b" + r"\W+".join(re.escape(w) for w in kp.split()) + r"\b"
    return re.search(pat, text, re.I) is not None


def _count_phrase(text: str, kp: str) -> int:
    if not kp:
        return 0
    pat = r"\b" + r"\W+".join(re.escape(w) for w in kp.split()) + r"\b"
    return len(re.findall(pat, text, re.I))


def _intro(markdown: str) -> str:
    body = re.sub(r"^#{1,6}\s.*$", "", markdown, flags=re.M)
    for para in body.split("\n\n"):
        if para.strip():
            return para.strip()
    return ""


def _subheadings(markdown: str) -> list[str]:
    return re.findall(r"^##\s+(.+)$", markdown, re.M)


def problems(a: dict) -> list[str]:
    kp = normalize_kp(a.get("keyphrase", ""))
    out = []
    if not kp:
        return ["seo: missing focus keyphrase"]
    if len(kp.split()) > 6:
        out.append("seo: focus keyphrase is too long (use 2-5 words)")

    title = a.get("title", "")
    if not _has_phrase(title, kp):
        out.append(f'seo: focus keyphrase "{kp}" is not in the title')
    tlen = len(title)
    if tlen < 15 or tlen > 60:
        out.append(f"seo: title is {tlen} chars, keep it 15-60")

    desc = a.get("description", "")
    if not _has_phrase(desc, kp):
        out.append(f'seo: focus keyphrase "{kp}" is not in the meta description')
    dlen = len(desc)
    if dlen < 120 or dlen > 160:
        out.append(f"seo: meta description is {dlen} chars, keep it 120-160")

    slug = a.get("slug", "")
    cw = _content_words(kp)
    if cw and not any(w in slug for w in cw):
        out.append(f'seo: slug "{slug}" should contain the keyphrase')

    body = a.get("markdown", "")
    intro = _intro(body).lower()
    if not (_has_phrase(intro, kp) or (cw and all(w in intro for w in cw))):
        out.append("seo: focus keyphrase is not in the introduction (first paragraph)")
    if not any(_has_phrase(h, kp) or (cw and any(w in h.lower() for w in cw)) for h in _subheadings(body)):
        out.append("seo: focus keyphrase (or its words) is not in any subheading")

    occ = _count_phrase(body, kp)
    total = max(1, word_count(body))
    density = occ / total * 100
    if occ == 0:
        out.append("seo: focus keyphrase does not appear in the body text")
    elif density < 0.4:
        out.append(f"seo: keyphrase density is {density:.1f}% (too low; aim 0.5-2.5%)")
    elif density > 3.0:
        out.append(f"seo: keyphrase density is {density:.1f}% (too high; aim 0.5-2.5%)")
    return out


def feedback(a: dict) -> str:
    probs = problems(a)
    if not probs:
        return ""
    kp = normalize_kp(a.get("keyphrase", ""))
    return ("Fix these SEO points (Yoast green rules): " + "; ".join(probs)
            + f'. Keep the focus keyphrase "{kp}" natural: in the title, the meta description, the slug, '
            "the first paragraph and at least one '## ' subheading, and used a few times in the body "
            "(not stuffed). Do not change facts or the tool link.")
