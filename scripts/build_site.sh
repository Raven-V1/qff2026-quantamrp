#!/usr/bin/env bash
# Build the results viewer in one command:
#   1. the report PDF, with a fixed timestamp so that two builds are byte-identical;
#   2. the static site in site/ (scripts/build_site.py, reads committed results only).
#
# Usage, from the repository root:
#   bash scripts/build_site.sh            # writes site/
#   bash scripts/build_site.sh OUT_DIR    # writes OUT_DIR (used by check_site.py --twice)
#
# Needs .venv (pipeline, Python 3.12) and .venv-pdf (report), see README.md.

# Stop on the first error (-e), on unset variables (-u), and when any command in a
# pipe fails (-o pipefail), so a broken step can never leave a half-built site.
set -euo pipefail

cd "$(dirname "$0")/.."
OUT="${1:-site}"

# WeasyPrint and other tools read SOURCE_DATE_EPOCH instead of "now" when it is set.
# We use the time of the last commit that changed an input of the PDF (not simply the
# last commit): committing the built site/ then does not change the PDF's timestamp,
# so a rebuild after that commit still gives byte-identical files.
SOURCE_DATE_EPOCH="$(git log -1 --format=%ct -- report scripts/build_pdf.py scripts/mathsvg.py \
  scripts/appendix.py site_src/video_url.txt)"
export SOURCE_DATE_EPOCH

echo "1/2 report PDF (SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH)"
.venv-pdf/bin/python scripts/build_pdf.py

echo "2/2 site into $OUT/"
.venv/bin/python scripts/build_site.py --out "$OUT"

FILES="$(find "$OUT" -type f | wc -l)"
SIZE="$(du -sh "$OUT" | cut -f1)"
echo "Built $FILES files, $SIZE in total, in $OUT/"
