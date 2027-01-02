import json

from src import content


def test_slugify():
    assert content.slugify("Pick the Right Image Format!") == "pick-the-right-image-format"
    assert content.slugify("  QR / codes  ") == "qr-codes"


def test_parse_json_plain_and_fenced():
    d = content.parse_json('{"title": "x"}')
    assert d["title"] == "x"
    d2 = content.parse_json('```json\n{"title": "y"}\n```')
    assert d2["title"] == "y"


def test_parse_json_embedded():
    d = content.parse_json('here is it {"a": 1} trailing')
    assert d["a"] == 1


TOOL = {"slug": "qr-code-generator", "name": "QR Code Generator",
        "url": "https://denwix.com/qr-code-generator/", "category": "Print",
        "facts": "makes qr codes"}


def good_markdown():
    link = "[QR Code Generator](https://denwix.com/qr-code-generator/)"
    body = ["Intro paragraph one. Short and plain.", "Intro paragraph two."]
    for h in ["Getting started", "Sizing the code", "Testing it", "Bottom line"]:
        body.append(f"## {h}\n\nA short paragraph with a useful tip. Use the {link} here.")
    body.append("| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n| 5 | 6 |")
    body.append(" ".join(["word"] * 420))
    return "\n\n".join(body)


def test_normalize_and_validate_ok():
    data = {"title": "A QR guide", "slug": "a-qr-guide", "description": "x" * 120,
            "kicker": "Print", "meta_line": "A short guide", "lede": "Lede.",
            "card_title": "QR guide", "card_blurb": "blurb", "markdown": good_markdown()}
    art = content.normalize(data, TOOL)
    assert art["slug"] == "a-qr-guide"
    assert content.validate(art) == []


def test_validate_flags_missing_link_and_sections():
    data = {"title": "T", "slug": "t", "description": "x" * 120, "markdown": "## One\n\ntext"}
    art = content.normalize(data, TOOL)
    problems = content.validate(art)
    assert any("link is missing" in p for p in problems)
    assert any("sections" in p for p in problems)


def test_overlap_ratio():
    a = "the quick brown fox jumps over the lazy dog every single morning without fail"
    assert content.overlap_ratio(a, [a]) > 0.9
    assert content.overlap_ratio(a, ["completely different words here that share nothing at all with it"]) < 0.1


def test_markdown_to_html_adds_rel():
    html = content.markdown_to_html("See [x](https://denwix.com/).")
    assert 'rel="noopener"' in html
    assert "<a href=\"https://denwix.com/\"" in html


def test_banned_phrase_flagged():
    data = {"title": "T", "slug": "t", "description": "x" * 120,
            "markdown": good_markdown() + "\n\nThis is a game-changer."}
    art = content.normalize(data, TOOL)
    assert any("remove phrases" in p for p in content.validate(art))


def test_list_right_under_a_paragraph_is_a_list():
    html = content.markdown_to_html("Do this:\n- one\n- two\n\n```\na\n- b\n```")
    assert html.count("<li>") == 2 and "a\n- b" in html


def test_tool_link_is_always_there():
    url = TOOL["url"]
    done = content.ensure_link("## QR code generator\n\nA qr code generator helps.\n", TOOL["name"], url)
    assert done == f"## QR code generator\n\nA [qr code generator]({url}) helps.\n"
    assert content.ensure_link(done, TOOL["name"], url) == done
    assert content.ensure_link("Nothing here.", TOOL["name"], url).endswith(f"[QR Code Generator]({url}).")
