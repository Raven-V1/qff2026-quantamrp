# Quickstart: build, check and publish the results viewer

## Prerequisites

- The repository at `~/dev/qff2026-quantamrp` with `.venv` (pipeline) and `.venv-pdf` (report),
  as described in the README.
- No BorealTC data is needed: the site reads committed results only.

## Build

```bash
cd ~/dev/qff2026-quantamrp
bash scripts/build_site.sh        # PDF with a fixed timestamp, then the site into site/
```

Expected: `site/` holds about 16 HTML pages, `site/report/QuantaMRP_Challenge01_report.pdf`,
`site/build-manifest.json`; the script prints the number of files and the total size.

## Check

```bash
.venv/bin/python -m unittest discover tests      # all tests, old and new, must pass
.venv/bin/python scripts/check_site.py           # numbers, labels, sizes, paths, em dashes
.venv/bin/python scripts/check_site.py --twice   # builds twice, manifests must be identical
```

Expected: every check prints PASS and the script exits 0.

## Look at it locally

```bash
python3 -m http.server 8000 --directory site
# open http://localhost:8000 ; also try a phone-width window and JavaScript turned off
```

Validation scenarios (from the spec):

1. Open mission `grid3x3_s37_m1`: the graph shows the label, switching seeds changes only the
   QAOA rows. (US1)
2. Open `grid3x3_s23_m0`: the distance reference shows "No feasible route returned"; the exact
   solver's route D A B E F I is invalid under the primary reference with `over_budget_reference`.
   (US1, scenario 2 and 3)
3. On the landing page, follow each headline number's link: each opens the file on GitHub at
   commit `f457919`. (US2)
4. Prediction page: sandy loam carries WEAK. (US3)
5. QAOA page, `grid3x3_s23_m0` seed 11: 13 qubits, depth 85, 104 two-qubit gates, 41
   evaluations, 22 valid shots of 4096. (US4)
6. Worked example: labelled VALIDATION, optimum I H E D A, 1056.1 A·s against a budget of 1161.
   (US5)

## Publish (manual gates)

1. The repository must be public first (FR-012):
   `gh repo edit Raven-V1/qff2026-quantamrp --visibility public --accept-visibility-change-consequences`
2. Cloudflare dashboard: Workers & Pages, Create, Pages, Connect to Git, choose
   `Raven-V1/qff2026-quantamrp`, production branch `main`, framework preset None, build command
   empty, build output directory `site`. Save and deploy.
3. Open the `*.pages.dev` address and repeat scenarios 1 to 6.
4. Later pushes to `main` redeploy automatically.
