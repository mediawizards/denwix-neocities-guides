# Denwix Guides — Neocities site + daily autopublisher

A small, hand-styled tutorial site hosted on Neocities at
**https://denwix.neocities.org/**, plus a GitHub Actions job that writes one new
tutorial a day with **Groq** (free, OpenAI-compatible, fast),
screenshots the relevant Denwix tool, and deploys everything to Neocities. No local
machine is involved and no paid AI key is needed.

## How it works

1. `.github/workflows/daily.yml` runs on a daily cron (06:30 UTC / 11:30 PKT).
2. `src/main.py`:
   - picks the least-recently-used tool from `data/tools.json`;
   - asks Groq (`src/gh_models.py`, Llama 3.3 70B) for an original tutorial, with quality, readability and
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
- `GROQ_API_KEY` — a free Groq key from https://console.groq.com/keys.

## Run it by hand

Actions → **Daily Denwix Guides** → **Run workflow**. Options: `count`, `dry_run`
(build without deploying), `no_shot` (skip the screenshot).

## The site's own pages

`index.html`, `about.html`, `style.css` and `guides/*.html` are the live site. The six
`origin: seed` guides in `history.json` were written by hand; the rest are generated.

## Second site: Denwix Notes on Firebase (https://denwix.web.app)

`.github/workflows/firebase.yml` runs the same pipeline with `SITE_TARGET=firebase`
(`src/targets.py`): pages live in `firebase-site/`, with their own `data/history.json`,
an orange accent and a problem-first "quick fix" note format (`content.ANGLES_NOTES`).
The originality check compares every new draft against BOTH sites. Deploy is
`firebase-tools deploy --only hosting` using secret `FIREBASE_SERVICE_ACCOUNT`
(JSON key of a service account on Firebase project `denwix`).

## Third site: Denwix Handbook on Cloudflare (https://denwix-handbook.denwix.workers.dev)

`.github/workflows/cloudflare.yml` with `SITE_TARGET=cloudflare`: pages in `cloudflare-site/`, own
history, its own stylesheet (dark indigo header, serif headings, numbered lesson rows) and a "lesson"
format (`content.ANGLES_HANDBOOK`). Deployed as Workers Static Assets with `wrangler deploy`
(`cloudflare-site/wrangler.jsonc`), secrets `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`.
The token has Workers edit but not Pages, hence workers.dev rather than pages.dev.

## Fourth site: Denwix Recipes on Surge (https://denwix.surge.sh)

`.github/workflows/surge.yml` with `SITE_TARGET=surge`: pages in `surge-site/`, own history, a teal
stylesheet and a "task recipe" format (`content.ANGLES_RECIPES`); tools are picked starting from the
middle of `tools.json`. Deployed with `npx surge ./dist denwix.surge.sh`. Secrets: `SURGE_LOGIN`
(account email) plus `SURGE_TOKEN`, or `SURGE_PASSWORD` instead, in which case the run gets a token from
`https://surge.surge.sh/token` and masks it.

## Fifth site: Denwix Explainers on GitBook (https://media-wizards-agency.gitbook.io/denwix-explainers/)

`.github/workflows/gitbook.yml` with `SITE_TARGET=gitbook`: writes markdown (not HTML) into `gitbook-site/`
(`guides/*.md`, `README.md` home, `SUMMARY.md` sidebar grouped by topic, `.gitbook.yaml`), explainer format
(`content.ANGLES_EXPLAINERS`). GitBook Git Sync (GitHub -> GitBook, project directory `gitbook-site`) publishes
each commit. No secret.

## Sixth site: Denwix Checklists on GitLab Pages (https://<gitlab-username>.gitlab.io)

`.github/workflows/gitlab.yml` with `SITE_TARGET=gitlab`: pages in `gitlab-site/` (static files use `__SITE_URL__`,
replaced at deploy), checklist format (`content.ANGLES_CHECKLISTS`). One secret, `GITLAB_TOKEN` (personal access
token, scope `api`). The job reads the username, creates the public project `<username>.gitlab.io` if missing and
force-pushes `public/` plus a tiny `.gitlab-ci.yml` whose `pages` job publishes it.
