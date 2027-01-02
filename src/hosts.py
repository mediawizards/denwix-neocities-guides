"""Cloudflare Pages, Hugging Face (static Space) and Quarto Pub: find or make the site, then send the whole folder.

  python -m src.hosts prepare [--dry-run]   # before writing: is the key there? which address does the site have?
  python -m src.hosts build                 # public files only -> <root>/dist, links checked
  python -m src.hosts deploy                # send dist (Cloudflare Pages is sent by wrangler in the workflow)

The address of a site is stored in <root>/data/host.json the first time, and targets.py reads it from there.
Keys come from GitHub Secrets and are never printed."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import time
from urllib.parse import quote, urlparse

import requests

from .targets import NAME, T

ROOT = T["root"]
HOST_FILE = os.path.join(ROOT, "data", "host.json")
DIST = os.path.join(ROOT, "dist")
TIMEOUT = 60
PROJECT = T.get("project", "")
CF = "https://api.cloudflare.com/client/v4"
QUARTO = "https://quartopub.com/api/v1"
PUBLIC = (".html", ".css", ".xml", ".txt", ".webp", ".ico", ".svg")


class NotReady(RuntimeError):
    """The owner still has to do something (no key yet, or the key lacks a right)."""


def env(name: str) -> str:
    return os.environ.get(name, "").strip()


def call(method: str, url: str, token: str, **kw) -> requests.Response:
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json", **kw.pop("headers", {})}
    return requests.request(method, url, headers=headers, timeout=TIMEOUT, **kw)


def need(resp: requests.Response, what: str) -> requests.Response:
    if resp.status_code in (401, 403):
        raise NotReady(f"{what}: the key was refused (HTTP {resp.status_code})")
    if not resp.ok:
        raise RuntimeError(f"{what}: HTTP {resp.status_code} {re.sub(r'\s+', ' ', resp.text)[:200]}")
    return resp


def load_host() -> dict:
    if os.path.exists(HOST_FILE):
        with open(HOST_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


# ------------------------------------------------------------------ find or make the site
def prepare_pages() -> dict:
    token, account = env("CLOUDFLARE_API_TOKEN"), env("CLOUDFLARE_ACCOUNT_ID")
    if not token or not account:
        raise NotReady("secrets CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID are needed")
    base = f"{CF}/accounts/{account}/pages/projects"
    resp = call("GET", f"{base}/{PROJECT}", token)
    if resp.status_code == 404:
        resp = call("POST", base, token, json={"name": PROJECT, "production_branch": "main"})
    d = need(resp, "Cloudflare Pages (the token needs the right 'Cloudflare Pages: Edit')").json()["result"]
    return {"id": d["name"], "url": f"https://{d['subdomain']}"}


def prepare_huggingface() -> dict:
    token = env("HF_TOKEN")
    if not token:
        raise NotReady("secret HF_TOKEN is not set")
    user = need(call("GET", "https://huggingface.co/api/whoami-v2", token), "Hugging Face").json()["name"]
    resp = call("POST", "https://huggingface.co/api/repos/create", token,
                json={"type": "space", "name": PROJECT, "sdk": "static", "private": False})
    if resp.status_code != 409:  # 409 = the Space is already there
        need(resp, "Hugging Face, new Space (the token needs the 'write' role)")
    host = re.sub(r"[^a-z0-9]+", "-", f"{user}-{PROJECT}".lower()).strip("-")
    return {"id": f"{user}/{PROJECT}", "url": f"https://{host}.static.hf.space"}


def prepare_quarto() -> dict:
    token, host = env("QUARTO_PUB_AUTH_TOKEN"), load_host()
    if not token:
        raise NotReady("secret QUARTO_PUB_AUTH_TOKEN is not set")
    if host.get("id"):
        return host
    d = need(call("POST", f"{QUARTO}/sites", token, data={"type": "site", "title": T["brand"], "slug": PROJECT}),
             "Quarto Pub, new site").json()
    m = re.match(r"https://quartopub\.com/sites/([^/]+)/(.*)", d["url"])
    return {"id": d["id"], "url": (f"https://{m[1]}.quarto.pub/{m[2]}" if m else d["url"]).rstrip("/")}


PREPARE = {"pages": prepare_pages, "huggingface": prepare_huggingface, "quarto": prepare_quarto}


def output(**kv) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.writelines(f"{k}={v}\n" for k, v in kv.items())


def prepare(dry: bool = False) -> int:
    if dry:
        output(ready="true")
        return 0
    try:
        host = PREPARE[NAME]()
    except NotReady as exc:
        print(f"::warning::{T['brand']}: waiting for the owner. {exc}")
        output(ready="false")
        return 0 if "--schedule" in sys.argv else 1
    if host != load_host():
        with open(HOST_FILE, "w", encoding="utf-8") as f:
            json.dump(host, f, indent=2)
            f.write("\n")
    print(f"{T['brand']}: {host['url']}")
    output(ready="true")
    return 0


# ------------------------------------------------------------------ public files
def with_prefix(html: str, prefix: str) -> str:
    """Quarto Pub serves the site from a sub-folder, so "/style.css" has to become "/<site>/style.css"."""
    return re.sub(r'(\b(?:href|src)=")/(?!/)', rf"\g<1>{prefix}/", html) if prefix else html


def without_html(text: str, base: str) -> str:
    """Cloudflare Pages sends /a.html on to /a, so links, canonicals and the sitemap name /a directly."""
    return re.sub(rf'((?:{re.escape(base)}|(?<="))/[^"<>\s]*?)\.html(?=["<#?])', r"\1", text)


def broken_links(dist: str, prefix: str) -> list[str]:
    bad = []
    for folder, _, names in os.walk(dist):
        for n in names:
            if not n.endswith(".html"):
                continue
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                page = f.read()
            for link in re.findall(r'\b(?:href|src)="(/(?!/)[^"#?]*)', page):
                rel = link[len(prefix):] if link.startswith(prefix + "/") else ("?" if prefix else link)
                rel = rel.lstrip("/") or "index.html"
                if not any(os.path.isfile(os.path.join(dist, rel + end)) for end in ("", ".html")):
                    bad.append(f"{n} -> {link}")
    return sorted(set(bad))


def build() -> int:
    from . import site  # needs the history, so only here
    site.write_fixed_pages()
    shutil.rmtree(DIST, ignore_errors=True)
    prefix = urlparse(T["site"]).path.rstrip("/")
    count = 0
    for folder, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ("data", "dist") and not d.startswith(".")]
        for n in names:
            if not n.endswith(PUBLIC):
                continue
            src = os.path.join(folder, n)
            dst = os.path.join(DIST, os.path.relpath(src, ROOT))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if n.endswith((".html", ".xml")):
                with open(src, encoding="utf-8") as f:
                    text = with_prefix(f.read(), prefix)
                with open(dst, "w", encoding="utf-8") as g:
                    g.write(without_html(text, T["site"]) if NAME == "pages" else text)
            else:
                shutil.copyfile(src, dst)
            count += 1
    if NAME == "huggingface":
        with open(os.path.join(DIST, "README.md"), "w", encoding="utf-8") as f:
            f.write(space_card())
    bad = broken_links(DIST, prefix)
    if bad:
        print("::error::links to missing files: " + "; ".join(bad[:10]))
        return 1
    print(f"{count} public files ready, all local links work")
    return 0


def space_card() -> str:
    return ("---\ntitle: Denwix Exercises\nemoji: 📝\ncolorFrom: yellow\ncolorTo: red\nsdk: static\npinned: false\n"
            "short_description: Short try-it-yourself exercises for everyday web jobs\n---\n\n"
            "# Denwix Exercises\n\nShort exercises for images, text, SEO tags, security and data formats. "
            "Each one has a small task, the steps, and a way to check your answer.\n")


# ------------------------------------------------------------------ send
def dist_files() -> list[str]:
    out = []
    for folder, _, names in os.walk(DIST):
        out += [os.path.relpath(os.path.join(folder, n), DIST).replace(os.sep, "/") for n in names]
    return sorted(out)


def deploy_huggingface() -> None:
    from huggingface_hub import HfApi
    HfApi(token=env("HF_TOKEN")).upload_folder(
        repo_id=load_host()["id"], repo_type="space", folder_path=DIST, commit_message="Update the exercises",
        delete_patterns=["*.html", "*.css", "*.xml", "*.txt", "*.webp"])


def deploy_quarto() -> None:
    """The same four calls as `quarto publish quarto-pub --no-render`."""
    token, host = env("QUARTO_PUB_AUTH_TOKEN"), load_host()
    files, size = {}, 0
    for rel in dist_files():
        with open(os.path.join(DIST, rel), "rb") as f:
            data = f.read()
        size += len(data)
        files[f"/{rel}"] = hashlib.sha1(data).hexdigest()
    made = need(call("POST", f"{QUARTO}/sites/{host['id']}/deploys", token, json={"size": size, "files": files}), "Quarto Pub deploy").json()

    def wait(*states: str) -> dict:
        for _ in range(120):
            d = need(call("GET", f"{QUARTO}/deploys/{made['id']}", token), "Quarto Pub deploy state").json()
            if d["state"] in states:
                return d
            time.sleep(2)
        raise RuntimeError(f"Quarto Pub: the deploy stayed on '{d['state']}'")

    first = wait("prepared", "ready")
    by_hash = {h: p for p, h in files.items()}
    for h in first.get("required") or []:
        rel = by_hash[h].lstrip("/")
        with open(os.path.join(DIST, rel), "rb") as f:
            need(call("PUT", f"{QUARTO}/deploys/{made['id']}/files/{quote(rel)}", token, data=f.read()), f"Quarto Pub file {rel}")
    wait("ready")
    need(call("PUT", f"{QUARTO}/update-account-site", token), "Quarto Pub account page")


def deploy() -> int:
    {"huggingface": deploy_huggingface, "quarto": deploy_quarto}[NAME]()
    print(f"{T['brand']}: {len(dist_files())} files sent")
    return 0


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"prepare": lambda: prepare("--dry-run" in sys.argv), "build": build, "deploy": deploy}[step]())
