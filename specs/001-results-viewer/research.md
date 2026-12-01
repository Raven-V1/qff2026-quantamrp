# Research: Results viewer for QuantaMRP

All decisions made 2026-12-01. No open NEEDS CLARIFICATION items.

## R1. How pages are produced

- **Decision**: Python writes every page as finished HTML (static site generation in one stdlib
  script). JavaScript only toggles which seed is visible.
- **Rationale**: pages work without JavaScript (spec edge case); numbers are written once, by
  Python, from the source files, so the check script can compare them directly; Carlos reads
  Python more easily than a JS app.
- **Alternatives considered**: a JS app that fetches JSON and renders in the browser (breaks the
  no-JS case, logic split across two languages); a static site generator such as Hugo or Astro
  (new toolchain and dependencies for 16 pages).

## R2. Where the build runs and what is committed

- **Decision**: build on Carlos's laptop or here, commit `site/`, and let Cloudflare Pages serve
  it with no build command and `site` as the output directory.
- **Rationale**: the PDF build needs `.venv-pdf` (WeasyPrint, pandoc), which would make a
  Cloudflare build slow and fragile; a committed site is exactly what was checked.
- **Alternatives considered**: building on Cloudflare (needs Python plus the PDF toolchain in
  their build image); GitHub Actions deploying with an API token (adds a secret to manage).
- **To verify at setup**: Cloudflare's build configuration page says to leave the build command
  blank when there is no build step. If the dashboard insists on a command, use `exit 0`, or set
  the project root directory to `site`.

## R3. Determinism of the PDF

- **Decision**: `build_site.sh` sets `SOURCE_DATE_EPOCH` to the commit time of HEAD before running
  `scripts/build_pdf.py`.
- **Rationale**: tested 2026-12-01: without it, two builds gave different SHA-256 values
  (embedded timestamps); with `SOURCE_DATE_EPOCH=1764633600`, two builds were byte-identical
  (39 pages, 0.8 MB).
- **Alternatives considered**: leaving the PDF out of the determinism check (weakens SC-005).

## R4. Colors and contrast on the dark background

- **Decision**: Belvenar dark variant (Gray 100 background, white text). Text links use Blue 40
  `#78A9FF` (7.68:1) and text emphasis uses Purple 40 `#A56EFF` (5.41:1). Blue 60 `#0F62FE` and
  Purple 60 `#8A3FFC` are used for graphics only (route lines, chart series), where 3:1 is enough.
  Valid / invalid states use the reserved semantic colors (Green 50, Red 60) and always carry a
  text label too.
- **Rationale**: computed contrast on `#161616`: Blue 60 3.62:1, Purple 60 3.62:1, below the
  4.5:1 needed for body text.
- **Alternatives considered**: light variant (the Belvenar default for screens is dark; Carlos
  chose the Belvenar style).

## R5. Fonts

- **Decision**: self-host IBM Plex Sans, Sans Condensed and Mono (woff2, Latin subset, weights
  300, 400, 600 and Mono 400) from the npm packages `@ibm/plex-sans` 2.0.0,
  `@ibm/plex-sans-condensed` 3.0.0 and `@ibm/plex-mono` 2.5.0 (OFL 1.1), with `OFL.txt` included.
- **Rationale**: constitution V forbids runtime calls to other sites; no Google Fonts request
  means no third party sees visitors.
- **Alternatives considered**: Google Fonts link from the Belvenar HTML guide (third-party
  request); system fonts only (loses the Belvenar look).

## R6. Drawing the route graphs

- **Decision**: inline SVG written by Python from `results/scenarios/<mission>.graphml` (node x/y,
  role, edge terrain and length). Terrain shown by line pattern plus a text legend, not by color
  alone; the selected route drawn on top in Blue 60 with arrowheads; start and goal labelled.
- **Rationale**: the GraphML already holds coordinates and the "Constructed scenario" note; SVG
  scales to phone width; no drawing library needed.
- **Alternatives considered**: reusing `report/figures/scenario_*.svg` (no route overlays per
  planner); a JS graph library (dependency, needs JS).

## R7. Source links

- **Decision**: every source link points to
  `https://github.com/Raven-V1/qff2026-quantamrp/blob/f457919/<path>` (the test results commit).
- **Rationale**: a commit-pinned link always shows the exact file the number came from;
  `git diff f457919 HEAD -- results/test results/scenarios` was empty on 2026-12-01.
- **Alternatives considered**: links to `main` (could drift if files ever change).

## R8. Video

- **Decision**: a plain link to the unlisted YouTube video (no embedded player); until the video
  exists, the link is absent and no placeholder text is shown.
- **Rationale**: an embed loads YouTube scripts on every visit (constitution V: no runtime calls);
  a link costs nothing.
- **Alternatives considered**: `youtube-nocookie.com` embed (still a third-party load).

## R9. Checks

- **Decision**: `scripts/check_site.py` re-reads every source file and every
  `site/data/**/*.json` and HTML page and fails on: any number that differs from its source after
  the documented rounding; a graph page without the scenario label; a cost without the charge
  proxy label; any file of 25 MiB or more; any `/home/`, `C:\Users` or em dash in the site; any
  link to a repository path that does not exist at `f457919`. With `--twice` it builds into two
  temporary folders and compares the build manifests.
- **Rationale**: SC-001, SC-005 and SC-006 must be checked automatically, not by eye.
- **Alternatives considered**: browser end-to-end tests (Playwright; heavy dependency for a
  static site).
