# Denwix Guides — Neocities site + daily autopublisher

A small, hand-styled tutorial site hosted on Neocities at
**https://denwix.neocities.org/**, plus a GitHub Actions job that writes one new
tutorial a day with **GitHub Models** (free, runs on the built-in `GITHUB_TOKEN`),
screenshots the relevant Denwix tool, and deploys everything to Neocities. No local
machine is involved and no paid AI key is needed.

## How it works

1. `.github/workflows/daily.yml` runs on a daily cron (06:30 UTC / 11:30 PKT).
2. `src/main.py`:
   - picks the least-recently-used tool from `data/tools.json`;
   - asks GitHub Models (`src/gh_models.py`) for an original tutorial, with quality and
     originality gates in `src/content.py` (8-word phrase overlap < 8% vs existing guides,
     required sections, the tool link present, no banned marketing phrases);
   - captures a screenshot of the tool page with Playwright (`src/screenshot.py`), saved
     as WebP — if it fails, the guide still publishes without an image;
   - renders the page with the shared templates (`src/template.py`) so every page looks
     identical to the hand-written ones;
   - rebuilds `index.html` and `sitemap.xml` from `data/history.json` (`src/site.py`);
   - uploads the new files to Neocities (`src/deploy.py`).
3. The run commits the new guide, image, `history.json`, `index.html` and `sitemap.xml`
   back to the repo.

## Secrets

- `NEOCITIES_API_KEY` — the site's Neocities API key (Settings → API key). Full write
  access; reset it any time from Neocities if it leaks.
- `GITHUB_TOKEN` — automatic; the workflow grants it `models: read`.

## Run it by hand

Actions → **Daily Denwix Guides** → **Run workflow**. Options: `count`, `dry_run`
(build without deploying), `no_shot` (skip the screenshot).

## The site's own pages

`index.html`, `about.html`, `style.css` and `guides/*.html` are the live site. The six
`origin: seed` guides in `history.json` were written by hand; the rest are generated.
