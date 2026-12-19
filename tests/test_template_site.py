from src import template, site


def test_render_guide_structure():
    meta = {"slug": "x", "title": "Title Here", "description": "d", "kicker": "K",
            "meta_line": "A short guide", "lede": "Lede."}
    html = template.render_guide(meta, "<h2>Sec</h2><p>body</p>")
    assert "<!DOCTYPE html>" in html
    assert "<title>Title Here</title>" in html
    assert 'href="/style.css"' in html
    assert 'canonical" href="https://denwix.neocities.org/guides/x.html"' in html
    assert "Back to all guides" in html


def test_render_guide_with_figure():
    meta = {"slug": "x", "title": "T", "description": "d", "kicker": "K",
            "meta_line": "m", "lede": "l", "figure_html": '<figure class="shot">img</figure>'}
    html = template.render_guide(meta, "<p>b</p>")
    assert 'figure class="shot"' in html


def test_render_home_cards():
    guides = [{"slug": "a", "card_title": "A", "card_blurb": "blurb a"},
              {"slug": "b", "card_title": "B", "card_blurb": "blurb b"}]
    html = template.render_home(guides)
    assert '/guides/a.html' in html and '/guides/b.html' in html
    assert "Denwix" in html


def test_render_sitemap():
    xml = template.render_sitemap(["a", "b"])
    assert xml.startswith("<?xml")
    assert "https://denwix.neocities.org/guides/a.html" in xml
    assert "https://denwix.neocities.org/about.html" in xml


def test_pick_tool_rotation():
    tools = [{"slug": "t1"}, {"slug": "t2"}, {"slug": "t3"}]
    # t1,t2 used; t3 unused -> pick t3
    assert site.pick_tool(tools, {"used_tool_slugs": ["t1", "t2"]})["slug"] == "t3"
    # all used -> pick the earliest used (t1)
    assert site.pick_tool(tools, {"used_tool_slugs": ["t1", "t2", "t3"]})["slug"] == "t1"
