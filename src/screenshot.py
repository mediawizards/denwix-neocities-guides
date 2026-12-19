"""Capture a screenshot of a Denwix tool page. Runs inside GitHub Actions (Playwright +
Chromium); never on the owner's machine. Any failure returns None so a guide still publishes."""
from __future__ import annotations

import io
import logging
import os

log = logging.getLogger("screenshot")

# Normal desktop browser; this is Denwix's own public site.
VIEWPORT = {"width": 1280, "height": 900}
# Prefer the real tool area; fall back to the top of the page.
SELECTORS = ["main form", "main [class*='tool']", "main section", "main"]


def capture(url: str, out_path: str, max_width: int = 1000) -> str | None:
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:  # noqa: BLE001
        log.warning("Playwright not available: %s", exc)
        return None
    png: bytes | None = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            page = browser.new_context(viewport=VIEWPORT, device_scale_factor=1).new_page()
            page.goto(url, wait_until="networkidle", timeout=45000)
            page.wait_for_timeout(1200)
            # dismiss a cookie banner if present so it is not in the shot
            for label in ("Reject all", "Accept all", "Reject", "Accept"):
                try:
                    btn = page.get_by_role("button", name=label)
                    if btn.count():
                        btn.first.click(timeout=1500)
                        page.wait_for_timeout(400)
                        break
                except Exception:  # noqa: BLE001
                    pass
            target = None
            for sel in SELECTORS:
                try:
                    el = page.query_selector(sel)
                    if el and el.bounding_box():
                        target = el
                        break
                except Exception:  # noqa: BLE001
                    pass
            if target is not None:
                png = target.screenshot(type="png")
            else:
                png = page.screenshot(type="png", clip={"x": 0, "y": 0, "width": VIEWPORT["width"], "height": 760})
            browser.close()
    except Exception as exc:  # noqa: BLE001
        log.warning("Screenshot failed for %s: %s", url, exc)
        return None
    if not png:
        return None
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(png)).convert("RGB")
        if im.width > max_width:
            h = round(im.height * max_width / im.width)
            im = im.resize((max_width, h), Image.LANCZOS)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        im.save(out_path, "WEBP", quality=82, method=6)
        return out_path
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not encode screenshot: %s", exc)
        return None
