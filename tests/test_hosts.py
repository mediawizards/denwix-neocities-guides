"""The three sites of extra-sites.yml: each is built in its own process, because SITE_TARGET is read at import."""
import json
import os
import shutil
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BUILD = """
import sys
from src import content, hosts, main, site
art = {"slug": "qr-code-size", "title": "QR code size", "description": "d" * 130, "kicker": "k", "meta_line": "m", "lede": "l",
       "keyphrase": "qr code size", "card_title": "QR", "card_blurb": "b", "tool_slug": site.load_tools()[0]["slug"],
       "tool_url": "https://denwix.com/x/", "markdown": "Text with [a tool](https://denwix.com/x/).\\n\\n## One\\n\\nMore."}
h = site.load_history()
main.build_and_record(art, h, do_shot=False)
site.rebuild_index(h); site.rebuild_sitemap(h)
sys.exit(hosts.build())
"""


@pytest.mark.parametrize("name", ["pages", "huggingface", "quarto"])
def test_site_builds_with_working_links(name, tmp_path):
    for part in ("src", "data", f"{name}-site"):
        shutil.copytree(os.path.join(REPO, part), tmp_path / part, ignore=shutil.ignore_patterns("__pycache__", "dist"))
    run = subprocess.run([sys.executable, "-c", BUILD], cwd=tmp_path, env={**os.environ, "SITE_TARGET": name, "PYTHONUTF8": "1"},
                         capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    dist = tmp_path / f"{name}-site" / "dist"
    page = (dist / "guides" / "qr-code-size.html").read_text(encoding="utf-8")
    assert 'href="https://denwix.com/x/" rel="noopener"' in page and "nofollow" not in page
    assert "Written by hand" not in page and not (dist / "data").exists()
    assert (dist / "404.html").exists() and (dist / "about.html").exists() and (dist / "robots.txt").exists()
    sitemap = (dist / "sitemap.xml").read_text(encoding="utf-8")
    if name == "pages":
        assert ".html" not in sitemap and 'pages.dev/guides/qr-code-size"' in page and 'href="/about"' in page
    if name == "quarto":
        assert 'href="/reference-sheets/style.css"' in page and 'href="/reference-sheets/"' in page
    assert (dist / "README.md").exists() == (name == "huggingface")


def test_missing_key_waits_quietly_on_schedule(tmp_path):
    out = tmp_path / "out"
    env = {k: v for k, v in os.environ.items() if k != "HF_TOKEN"}
    env.update(SITE_TARGET="huggingface", GITHUB_OUTPUT=str(out))
    for args, code in ((["--schedule"], 0), ([], 1)):
        run = subprocess.run([sys.executable, "-m", "src.hosts", "prepare", *args], cwd=REPO, env=env, capture_output=True, text=True)
        assert run.returncode == code and "HF_TOKEN" in run.stdout
    assert out.read_text() == "ready=false\nready=false\n"


def test_quarto_sends_only_the_files_it_asks_for(monkeypatch, tmp_path):
    from src import hosts
    (tmp_path / "a.html").write_text("A"); (tmp_path / "b.css").write_text("B")
    (tmp_path / "host.json").write_text(json.dumps({"id": "s1", "url": "https://u.quarto.pub/x"}))
    monkeypatch.setattr(hosts, "DIST", str(tmp_path)); monkeypatch.setattr(hosts, "HOST_FILE", str(tmp_path / "host.json"))
    monkeypatch.setattr(hosts.time, "sleep", lambda s: None)
    calls, states = [], iter(["new", "prepared", "ready"])

    class Resp:
        ok, status_code, text = True, 200, ""

        def __init__(self, data=None):
            self.data = data

        def json(self):
            return self.data

    def call(method, url, token, **kw):
        calls.append((method, url.removeprefix(hosts.QUARTO), kw))
        if method == "POST":
            return Resp({"id": "d1"})
        if method == "GET":
            want = [h for f, h in calls[0][2]["json"]["files"].items() if f == "/a.html"]
            return Resp({"state": next(states), "required": want})
        return Resp()

    monkeypatch.setattr(hosts, "call", call)
    hosts.deploy_quarto()
    puts = [(u, kw.get("data")) for m, u, kw in calls if m == "PUT"]
    assert puts == [("/deploys/d1/files/a.html", b"A"), ("/update-account-site", None)]
