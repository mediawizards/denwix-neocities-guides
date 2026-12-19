"""Upload files to Neocities with the site's API key (GitHub secret NEOCITIES_API_KEY).
The key gives full write access; it is only ever read from the environment, never committed."""
from __future__ import annotations

import logging
import os
import time

import requests

log = logging.getLogger("deploy")

UPLOAD_URL = "https://neocities.org/api/upload"


class DeployError(RuntimeError):
    pass


def api_key() -> str:
    k = os.environ.get("NEOCITIES_API_KEY", "").strip()
    if not k:
        raise DeployError("NEOCITIES_API_KEY is not set (add it as a GitHub Actions secret)")
    return k


def upload(files: list[tuple[str, str]], key: str | None = None, tries: int = 4) -> dict:
    """Upload with retries: Neocities sometimes times out on connect, which used to fail the whole run."""
    for i in range(1, tries + 1):
        try:
            return _upload_once(files, key)
        except (requests.ConnectionError, requests.Timeout) as exc:
            if i == tries:
                raise
            log.warning("Neocities upload attempt %d failed (%s); retrying in %ds", i, exc.__class__.__name__, 30 * i)
            time.sleep(30 * i)


def _upload_once(files: list[tuple[str, str]], key: str | None = None) -> dict:
    """files: list of (dest_path_on_site, local_absolute_path). dest_path may include folders."""
    key = key or api_key()
    opened = []
    form = []
    try:
        for dest, local in files:
            fh = open(local, "rb")
            opened.append(fh)
            form.append((dest, (os.path.basename(dest), fh)))
        r = requests.post(UPLOAD_URL, headers={"Authorization": f"Bearer {key}"}, files=form, timeout=120)
    finally:
        for fh in opened:
            fh.close()
    if r.status_code != 200:
        raise DeployError(f"Neocities upload failed: {r.status_code} {r.text[:300]}")
    data = r.json()
    if data.get("result") != "success":
        raise DeployError(f"Neocities upload not successful: {data}")
    log.info("Uploaded %d file(s) to Neocities", len(files))
    return data
