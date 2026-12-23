# OK Ramen

Map of ramen shops in Japan for travelers, with guides. English and Korean. Live at [okramen.net](https://okramen.net).

This README is the only development document for the site.

## Stack

Python 3.10, Flask, Jinja, vanilla JavaScript, Google Maps. No database for content: Markdown is compiled to JSON. Runs on Cloud Run.

## Run locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python script/build_data.py
gunicorn --bind 127.0.0.1:8080 app:app
```

Open http://localhost:8080. The map needs `GOOGLE_MAPS_API_KEY`; other pages work without it. Restart the server after a content change: pages are cached at startup.

## Test

```bash
python script/build_data.py && pytest -q
```

Five tests fail on `main` as of 2026-12-23: `test_guide_index_renders_cached_guides`, `test_non_ramen_slug`, `test_card_guide_redirect`, `test_guide_detail_has_social_meta` and `test_social_card_page`.

## Layout

```text
app/
  __init__.py            app, routes, startup cache, sitemap
  content/               <id>_en.md, <id>_ko.md
  content/guides/        guide articles
  ramen_service.py       loads shops and related shops
  guide_service.py       loads and renders guides
  ramen_md.py            shop Markdown parser
  ramen_practical.py     quick visit fields and style labels
  ramen_hubs.py          area pages and finder
  seo_service.py         titles and descriptions
  legacy_redirects.py    old URLs to 301
  a8_affiliate.py  agoda_partners.py  amazon_affiliate.py
  reactions.py           like button
  family_sites.py        links between the OK sites
  static/  templates/
script/                  build, writing, images
visitkit/                anonymous visit log
tests/
```

## Pages

| Path | Content |
|---|---|
| `/` | Map, filters, list |
| `/ramen/<id>` | Shop page. The id ends in `_en` or `_ko` |
| `/guide`, `/guide/<id>` | Guides |
| `/area/<slug>`, `/finder` | Area pages, ramen finder |
| `/compare` | Compare up to three shops |
| `/api/ramens` | Map data (noindex) |
| `/api/reactions/<slug>` | Like counts |
| `/social/<slug>.jpg` | Share images |
| `/sitemap.xml`, `/robots.txt`, `/ads.txt` | Crawlers |

## Content format

Shop:

```yaml
---
shop_name: Afuri Harajuku
title: ...
lang: en
date: '2026-03-28'
address: 3-63-1 Sendagaya, Shibuya City, Tokyo 151-0051, Japan
lat: 35.6715
lng: 139.7032
categories: [Shio, Premium]
thumbnail: /static/images/afuri_harajuku.jpg
summary: ...
one_liner: ...
what_to_order: ...
good_for: ...
youtube_id: ...         # optional
seo_title: ...          # optional, cut at 60 characters
seo_description: ...    # optional, cut at 160 characters
---
```

A guide needs `lang`, `title`, `date` and `summary`. Start the body at H2.

- Categories: Tonkotsu, Shoyu, Miso, Shio, Tsukemen, Chicken, Vegan, Local Gem, Premium, Late Night, Solo Friendly.
- Ids are lower case with `_`. The image has the same name as the id.
- A shop needs a real address and coordinates.

`script/content_quality.py` checks length, at least three H2 headings, banned phrases, the language of the text and whether the page is about ramen.

## Editing rules

- Markdown in `app/content` is the source. Run `python script/build_data.py` after editing it.
- Do not change `date`. Change `updated` only when the body really changed.
- Do not change URLs, canonical, robots or hreflang without a redirect plan.
- Keep language versions of a page in step.
- Do not invent prices, opening hours, visits or authors. Link to the official source instead.
- Never commit `.env`, key files, databases or logs. Check `git status` before every commit.

## Settings

Put local values in `.env`.

| Name | Use |
|---|---|
| `GOOGLE_MAPS_API_KEY` | Browser map |
| `GOOGLE_PLACES_API_KEY` | Shop lookup and photos |
| `GCP_PROJECT`, `GCP_LOCATION` | Image generation |
| `AFFILIATE_OKRAMEN_ENABLED`, `AMAZON_OKRAMEN_ENABLED` | Affiliate boxes on or off |
| `AGODA_PARTNERS_CID`, `AMAZON_JP_TAG` | Affiliate accounts |
| `RAMEN_MAX_WORKERS`, `GUIDE_MAX_WORKERS`, `CONTENT_LIMIT` | Limits for the writing scripts |
| `STORE_BACKEND`, `FIRESTORE_COLLECTION`, `FIRESTORE_PROJECT` | Visit log storage (SQLite locally, Firestore in production) |
| `VISITLOG_SECRET` or `SESSION_SECRET` | Signs visit-log requests |
| `REACTIONS_COLLECTION` | Firestore collection for the like button |
| `SITE_URL`, `PORT` | Canonical base URL, server port (8080) |

## Scripts

| Script | Use |
|---|---|
| `build_data.py`, `build_sitemap.py` | Markdown to JSON, sitemap |
| `ramen_generator.py`, `guide_generator.py` | Write new pages |
| `fill_missing_pairs.py` | Write the missing language version |
| `fetch_images.py`, `generate_images.py`, `optimize_images.py` | Photos and illustrations |
| `rewrite_ramen_practical.py`, `rewrite_ai_gsc.py` | Rewrite existing pages |
| `gsc_cleanup_plan.py`, `shrink_gsc.py` | Plan and apply page removal |

The writing scripts import `site_llm` from a shared folder next to the repository. It is not part of this repository, so a plain clone can run, build and test the site but cannot generate articles.

## Deploy

Merging to `main` does not deploy. A deploy uploads the local folder with Cloud Build:

```bash
./deploy.sh --deploy-only
```

The build makes the data, the sitemap and the image, then updates Cloud Run. It does not run the tests, so run them first. Secrets come from Secret Manager. `Dockerfile` and `cloudbuild.yaml` are kept out of this repository by `.gitignore`, so deploy from the maintainer's folder, on an up-to-date `main` with no unfinished files.

## After a deploy

1. Open `/`, one shop, one guide, `/sitemap.xml` and `/robots.txt`.
2. Resubmit the sitemap in Search Console. Do not use the Indexing API; it is not for this type of page.

## License

All rights reserved.
