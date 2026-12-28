#!/usr/bin/env bash
# Render a .pptx, .docx, .xlsx or .pdf file to one PNG per page plus a contact sheet, so you can look at it.
#
# Usage: render_preview.sh FILE [OUTPUT_DIR]   (default OUTPUT_DIR: FILE without its suffix, plus -preview)
# Needs: LibreOffice (soffice), pdftoppm from poppler-utils, python3 with Pillow.
# Exit codes: 0 rendered, 1 rendering failed, 2 usage error or missing tool.
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || ! -f "${1:-}" ]]; then
  echo "usage: render_preview.sh FILE [OUTPUT_DIR]" >&2
  exit 2
fi
file="$1"
out="${2:-${file%.*}-preview}"
for tool in soffice pdftoppm python3; do
  command -v "${tool}" >/dev/null || { echo "missing tool: ${tool}" >&2; exit 2; }
done

mkdir -p -- "${out}"
rm -f -- "${out}"/page-*.png "${out}/contact-sheet.png"
work="$(mktemp -d)"
trap 'rm -rf -- "${work}"' EXIT

case "${file,,}" in
  *.pdf) cp -- "${file}" "${work}/input.pdf" ;;
  *)
    cp -- "${file}" "${work}/input.${file##*.}"
    # A private profile lets several renders run at the same time.
    timeout 180 soffice "-env:UserInstallation=file://${work}/profile" --headless --convert-to pdf \
      --outdir "${work}" "${work}/input.${file##*.}" >/dev/null 2>&1 || true
    ;;
esac
[[ -s "${work}/input.pdf" ]] || { echo "could not convert ${file} to PDF" >&2; exit 1; }

pdftoppm -r 80 -png "${work}/input.pdf" "${out}/page"
python3 - "${out}" <<'PY'
import sys
from pathlib import Path

from PIL import Image

folder = Path(sys.argv[1])
pages = [Image.open(p).convert("RGB") for p in sorted(folder.glob("page-*.png"))]
wide = pages[0].width > pages[0].height
columns = min(len(pages), 3 if wide else 4)
width = 640 if wide else 420
thumbs = [p.resize((width, round(p.height * width / p.width))) for p in pages]
height, gap = max(t.height for t in thumbs), 16
rows = -(-len(thumbs) // columns)
sheet = Image.new("RGB", (columns * (width + gap) + gap, rows * (height + gap) + gap), "#8A8F98")
for index, thumb in enumerate(thumbs):
    sheet.paste(thumb, (gap + index % columns * (width + gap), gap + index // columns * (height + gap)))
sheet.save(folder / "contact-sheet.png")
print(f"{len(pages)} page(s): {folder / 'contact-sheet.png'}")
PY
