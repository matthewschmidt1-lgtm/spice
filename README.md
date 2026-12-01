# The Spice

See the flavor. Imagine the aroma. Discover the world.

A static editorial site: six spices told in nine chapters each, a world map, a twenty-spice
library, flavor discovery, a cooking index and four long-form stories.

## How it is put together

- `content/*.json` holds every word, map point, recipe and image credit. `content/SCHEMA.md`
  explains each field and the editorial rules (accuracy, labelled legends, no health claims,
  verified Wikimedia Commons images only).
- `build.py` (Python 3, no installs) turns that content into the HTML pages in this folder.
- `assets/` holds the one stylesheet and three scripts (page behaviour, maps, search and filters).
- The homepage's Spice of the Week and Weekend Table are all built into the page; `assets/spice.js`
  shows one of each by week number, changing on Mondays. The recipes in the rotation are listed in
  `WEEKEND` in `build.py` (only recipes with an honest photograph of the dish).
- The Spice Passport ("Keep in my passport" on spices, field notes, stories and recipes) lives in the
  visitor's own browser storage. Nothing is sent anywhere; without storage the buttons stay hidden.

To change anything: edit the JSON, then run

    python3 build.py

and commit the result. The generated HTML is committed, so the host only serves files.

## Adding a spice

1. Write `content/<slug>.json` to the schema, with every image verified on Wikimedia Commons.
2. Add the slug to `ORDER` at the top of `build.py` and remove its entry from `content/library.json`.
3. Run `python3 build.py`.

## Deploying on Railway

Connect the repository. Nothing else is needed: `railway.json` starts `npx serve`, and
`serve.json` sets clean URLs and headers. There are no secrets and no database.

## What loads from elsewhere

- Photographs and botanical plates are served by Wikimedia Commons (credits on `/credits`).
- Fonts from Google Fonts; d3, topojson and the Natural Earth country outlines from jsDelivr.
