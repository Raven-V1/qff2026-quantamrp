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
- **Update 2026-12-01**: the timestamp and the commit printed in report section 12 are now taken
  from the last commit that changed an input of the PDF (`PDF_INPUTS` in `scripts/build_pdf.py`),
  not from HEAD. Otherwise committing the built `site/` changed HEAD and therefore the PDF, so a
  rebuild never matched the committed site.

## R4. Colors and contrast

- **Superseded 2026-12-01 (after the MVP review)**: the site now follows Carlos's Carbon direction
  (see R10): Carbon white theme for the page body, Gray 100 for header, hero bands and footer.
  Text links: Blue 60 `#0F62FE` on white (4.95:1), Blue 40 `#78A9FF` on Gray 100 (7.68:1). Status
  tags use Carbon's Green / Red / Yellow 10 to 20 backgrounds with 70 to 80 text and always carry
  an icon and a word. The text below is the earlier decision, kept for the record.
- **Earlier decision**: Belvenar dark variant (Gray 100 background, white text). Text links use Blue 40
  `#78A9FF` (7.68:1) and text emphasis uses Purple 40 `#A56EFF` (5.41:1). Blue 60 `#0F62FE` and
  Purple 60 `#8A3FFC` are used for graphics only (route lines, chart series), where 3:1 is enough.
  Valid / invalid states use the reserved semantic colors (Green 50, Red 60) and always carry a
  text label too.
- **Rationale**: computed contrast on `#161616`: Blue 60 3.62:1, Purple 60 3.62:1, below the
  4.5:1 needed for body text.
- **Alternatives considered**: light variant (the Belvenar default for screens is dark; Carlos
  chose the Belvenar style).

## R5. Fonts

- **Decision**: self-host IBM Plex Sans (400, 600, 700, plus the arrow block) and Plex Mono 400
  (woff2, Latin 1 subset) from the npm packages `@ibm/plex-sans` 2.0.0 and `@ibm/plex-mono` 2.5.0
  (OFL 1.1), with `OFL.txt` included. Headings use Plex Sans Bold, as in Carlos's Carbon decks
  (updated 2026-12-01; Sans Light and Sans Condensed were dropped with the Belvenar dark style).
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

## R10. Carbon look and the Belvenar logo (added 2026-12-01, after the MVP review)

- **Decision**: apply the Carbon direction Carlos uses for his other material since Nov 10, 2026:
  Carbon structure and tokens, white body with Gray 100 (`g100`) header, hero bands and footer,
  IBM Blue 60 as primary action colour, Sky `#78A9FF` and Turquoise `#47DBD9` only in the
  three-square motif, Carbon icons from npm `@carbon/icons` 11.92.0 (Apache 2.0, inlined as SVG
  with `fill="currentColor"` and `aria-hidden`), Plex Sans Bold headings, Plex Mono for eyebrows,
  labels and numbers. Not allowed: gradients, glows, shadows, stock photos, and a single coloured
  accent line on one border of a tile. The only logo is the Belvenar Analytics logo (raven on a
  chess rook, from Carlos's Drive, in `site_src/brand/`); the viewer is not part of the IBM Z UACJ
  Chapter or the Ambassador program, so no Chapter, YBY, IBM Z, UACJ or IIT logos.
- **Rationale**: one visual language across Carlos's work; the Belvenar brand marks this as his own
  portfolio project.
- **Alternatives considered**: `@carbon/styles` compiled CSS (hundreds of KB for a few
  components; a hand-written 10 KB stylesheet with Carbon tokens does the job); `@carbon/react`
  (needs a JS build and breaks the no-JS case of R1).

## R11. Readable mission names (added 2026-12-01)

- **Decision**: `build_site.py` derives a name, a route phrase and a description for each mission
  from its scenario graph. Grid missions: "Grid 23, mission 1" from the id (layout seed 23,
  attempt 1 as in the scenario file), the start, stop and goal named by their position on the grid
  ("west side", "north-east corner"), and the number of edges, terrains and blocked edges. The
  showcase uses its title and story copied word for word from `configs/scenarios/showcase.yaml`
  (approved by Carlos on Nov 27, 2026), in `site_src/text/mission_stories.json`; `check_site.py`
  checks that the story is still in that file at `f457919`. The id stays visible next to the name.
- **Rationale**: readable without inventing anything; every word traces to a committed file.
- **Alternatives considered**: hand-written names for the 8 grid missions (would be invented
  places with nothing behind them in the scenario files).
