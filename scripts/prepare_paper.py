#!/usr/bin/env python3
"""Preprocess a downloaded PDF for agent-readable analysis.

Rasterizes every page, extracts text with font metadata, detects figure/table/algorithm
captions by regex, and writes a skeleton.md with TODO markers for the LLM to fill in.

This is the deterministic preprocessing step — it produces artifacts the LLM then works on.
Uses PyMuPDF (fitz) for both rasterization and text extraction, avoiding poppler dependency.

Output layout:
    prep/
      pages/page_001.png ... page_NNN.png    (rasterized page images)
      text/page_001.txt  ... page_NNN.txt    (extracted text)
      manifest.json                          {title, page_count, figures, tables, algorithms, font_stats}
      skeleton.md                            starter MD with TODO slots

Usage:
    python scripts/prepare_paper.py ./papers/2024_Attention_Residuals.pdf --output ./prep --dpi 150
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False
    print(json.dumps({"error": "PyMuPDF not installed. Run: pip install pymupdf"}), file=sys.stderr)
    sys.exit(1)


# ---------- Regexes for caption detection ----------

FIGURE_RE = re.compile(
    r"^\s*(?:Figure|Fig\.)\s*(\d+[a-z]?)\s*[:\.\-]\s*(.+)$",
    re.MULTILINE | re.IGNORECASE,
)
TABLE_RE = re.compile(
    r"^\s*Table\s*(\d+[a-z]?)\s*[:\.\-]\s*(.+)$",
    re.MULTILINE | re.IGNORECASE,
)
ALGORITHM_RE = re.compile(
    r"^\s*Algorithm\s*(\d+[a-z]?)\s*[:\.\-]?\s*(.*)$",
    re.MULTILINE | re.IGNORECASE,
)
CAPTION_RE = re.compile(r"^(Figure|Fig\.|Table)\s*\d+[\.:]?", re.IGNORECASE)

# Title heuristic stopwords
TITLE_STOPWORDS = {"abstract", "introduction", "preprint", "technical report", "acknowled", "references"}


@dataclass
class CaptionEntry:
    number: str
    page: int            # 1-indexed
    caption: str
    page_file: str       # relative path to page PNG


@dataclass
class Manifest:
    source_pdf: str
    title: str
    page_count: int
    dpi: int
    font_stats: dict = field(default_factory=dict)
    figures: list[CaptionEntry] = field(default_factory=list)
    tables: list[CaptionEntry] = field(default_factory=list)
    algorithms: list[CaptionEntry] = field(default_factory=list)

    def to_jsonable(self) -> dict:
        d = asdict(self)
        d["figures"] = [asdict(x) for x in self.figures]
        d["tables"] = [asdict(x) for x in self.tables]
        d["algorithms"] = [asdict(x) for x in self.algorithms]
        return d


# ---------- Helpers ----------

def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = text.replace("‐", "-").replace("–", "-").replace("—", "-")
    text = re.sub(r"\s+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def guess_title(first_page_text: str) -> str:
    for raw_line in first_page_text.splitlines():
        line = raw_line.strip()
        if not line or len(line) < 4:
            continue
        if line.lower() in TITLE_STOPWORDS:
            continue
        if re.fullmatch(r"[\d\s\.\-:,]+", line):
            continue
        if line.startswith("http") or line.lower().startswith("arxiv") or line.lower().startswith("doi"):
            continue
        return line[:200]
    return "Untitled"


def extract_captions(page_text: str, page_num: int, page_file: str,
                     regex: re.Pattern, max_chars: int = 240) -> list[CaptionEntry]:
    out = []
    for m in regex.finditer(page_text):
        number = m.group(1)
        caption = (m.group(2) or "").strip()
        tail_start = m.end()
        tail = page_text[tail_start: tail_start + max_chars]
        stop = re.search(r"\n\s*\n", tail)
        if stop:
            tail = tail[:stop.start()]
        full = (caption + " " + tail.replace("\n", " ")).strip()
        if len(full) > max_chars:
            full = full[:max_chars - 1] + "…"
        out.append(CaptionEntry(number=number, page=page_num, caption=full, page_file=page_file))
    return out


def collect_font_stats(doc: fitz.Document) -> dict:
    """Collect font size distribution across the document for heading detection."""
    sizes = []
    weighted_sizes = []
    for page in doc:
        data = page.get_text("dict")
        for block in data.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    txt = span.get("text", "")
                    if not txt.strip():
                        continue
                    size = float(span.get("size", 0.0))
                    sizes.append(size)
                    weighted_sizes.extend([size] * max(1, len(txt.strip())))
    if not sizes:
        return {"body": 11.0, "large": 15.0, "xlarge": 20.0}
    body = statistics.median(weighted_sizes or sizes)
    p75 = statistics.quantiles(sizes, n=4)[2] if len(sizes) >= 4 else max(sizes)
    p90 = sorted(sizes)[max(0, math.floor(len(sizes) * 0.9) - 1)]
    return {
        "body": round(body, 2),
        "large": round(max(p75, body * 1.30), 2),
        "xlarge": round(max(p90, body * 1.75), 2),
    }


def find_tables_pymupdf(page: fitz.Page) -> list[dict]:
    """Use PyMuPDF's built-in table finder."""
    found = []
    try:
        tf = page.find_tables()
    except Exception:
        return found
    for idx, tbl in enumerate(getattr(tf, "tables", []), start=1):
        try:
            rows = tbl.extract() or []
        except Exception:
            rows = []
        if len(rows) < 2:
            continue
        max_cols = max((len(r) for r in rows), default=0)
        nonempty = sum(1 for r in rows for c in r if c and str(c).strip())
        if max_cols < 2 or nonempty < 4:
            continue
        found.append({"index": idx, "bbox": list(map(float, tbl.bbox)), "rows": rows})
    return found


# ---------- Core preprocessing ----------

def rasterize_pages(doc: fitz.Document, pages_dir: Path, dpi: int) -> list[Path]:
    pages_dir.mkdir(parents=True, exist_ok=True)
    width = max(3, len(str(len(doc))))
    paths = []
    for i, page in enumerate(doc, start=1):
        zoom = dpi / 72.0
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        p = pages_dir / f"page_{i:0{width}d}.png"
        pix.save(str(p))
        paths.append(p)
    return paths


def extract_text_pages(doc: fitz.Document, text_dir: Path) -> list[str]:
    text_dir.mkdir(parents=True, exist_ok=True)
    width = max(3, len(str(len(doc))))
    per_page = []
    for i, page in enumerate(doc, start=1):
        txt = clean_text(page.get_text() or "")
        per_page.append(txt)
        (text_dir / f"page_{i:0{width}d}.txt").write_text(txt, encoding="utf-8")
    return per_page


def build_manifest(pdf_path: Path, doc: fitz.Document, per_page_text: list[str],
                   page_files: list[Path], out_dir: Path, dpi: int) -> Manifest:
    figures = []
    tables = []
    algos = []
    for i, (text, page_path) in enumerate(zip(per_page_text, page_files), start=1):
        rel = page_path.relative_to(out_dir).as_posix()
        figures.extend(extract_captions(text, i, rel, FIGURE_RE))
        tables.extend(extract_captions(text, i, rel, TABLE_RE))
        algos.extend(extract_captions(text, i, rel, ALGORITHM_RE))

    # Dedup by (type, number) — keep first occurrence (the actual caption)
    def dedup(entries):
        seen = set()
        out = []
        for e in entries:
            if e.number in seen:
                continue
            seen.add(e.number)
            out.append(e)
        return out

    title = guess_title(per_page_text[0] if per_page_text else "")
    font_stats = collect_font_stats(doc)

    return Manifest(
        source_pdf=str(pdf_path),
        title=title,
        page_count=len(per_page_text),
        dpi=dpi,
        font_stats=font_stats,
        figures=dedup(figures),
        tables=dedup(tables),
        algorithms=dedup(algos),
    )


SKELETON_TEMPLATE = """# {title}

> **Source PDF**: `{source_pdf}`
> **Pages**: {page_count}   **Rasterized at**: {dpi} DPI
> **This file**: agent-readable Markdown rewrite. Every figure has a verbose
> text description so a text-only LLM can reason from this file alone.
> **Font stats**: body={font_body}px, large={font_large}px, xlarge={font_xlarge}px
>
> **Status**: TODO — this is the auto-generated skeleton. The LLM following
> `SKILL.md` should replace every `<!-- TODO: ... -->` marker with real content.

---

## 0. TL;DR

<!-- TODO: 200–400 words. Cover problem → idea → key result numbers → cost/overhead.
A downstream agent should get ~80% of the value from reading only this section. -->

---

## 1. Notation

<!-- TODO: table of symbols used in this paper. Symbol | Meaning. -->

| Symbol | Meaning |
|---|---|
| ... | ... |

---

## 2. Motivation / Background

<!-- TODO: why this problem matters; what prior work fails to do. -->

---

## 3. Method

<!-- TODO: the core contribution.
Formulas in fenced code blocks (not LaTeX): `h_l = Σ α · v_i`
Pseudocode copied verbatim in ```python or ```pseudo blocks. -->

---

## 4. Experimental setup

<!-- TODO: datasets, baselines, metrics, hyperparameters, eval protocol. -->

---

## 5. Results

<!-- TODO: convert every numerical table to a markdown table.
Bold the best-per-row entries as the paper does. Add Δ column if helpful. -->

---

## 6. Figures

{figure_stubs}

---

## 7. Tables

{table_stubs}

---

## 8. Algorithms

{algorithm_stubs}

---

## 9. Ablations / Analysis

<!-- TODO: preserve every row of every ablation table — these are the source of gotchas. -->

---

## 10. Implementation checklist (methods paper)

<!-- TODO (only if this is a methods paper):
Concrete steps for an agent to implement this method. Include:
- initialization rules, hyperparameter defaults
- gotchas from ablations/footnotes
- where in an existing codebase to insert changes -->

---

## 11. Figure index

| # | File | One-line description |
|---|---|---|
{figure_index_rows}

---

## 12. Authors / Affiliations

<!-- TODO: keep short. -->
"""


def render_skeleton(manifest: Manifest) -> str:
    def stubs_for(items: list[CaptionEntry], kind: str) -> str:
        if not items:
            return f"<!-- No {kind}s detected. -->"
        out = []
        for e in items:
            out.append(
                f"### {kind.capitalize()} {e.number} — page {e.page}\n\n"
                f"![{kind.capitalize()} {e.number}]({e.page_file})\n\n"
                f"**Caption (auto-extracted)**: {e.caption}\n\n"
                f"*Text description of {kind.capitalize()} {e.number}*:\n"
                f"<!-- TODO: verbose text description. Include: panel structure, "
                f"axes + ranges, series/colors, specific numbers, qualitative "
                f"pattern, and what the figure demonstrates. See "
                f"references/figure_descriptions.md for patterns. -->\n"
            )
        return "\n\n".join(out)

    fig_stubs = stubs_for(manifest.figures, "figure")
    tab_stubs = stubs_for(manifest.tables, "table")
    alg_stubs = stubs_for(manifest.algorithms, "algorithm")

    if manifest.figures:
        idx_rows = "\n".join(
            f"| {e.number} | `{e.page_file}` | <!-- TODO: one-line description --> |"
            for e in manifest.figures
        )
    else:
        idx_rows = "| — | — | (no figures detected) |"

    return SKELETON_TEMPLATE.format(
        title=manifest.title,
        source_pdf=manifest.source_pdf,
        page_count=manifest.page_count,
        dpi=manifest.dpi,
        font_body=manifest.font_stats.get("body", "?"),
        font_large=manifest.font_stats.get("large", "?"),
        font_xlarge=manifest.font_stats.get("xlarge", "?"),
        figure_stubs=fig_stubs,
        table_stubs=tab_stubs,
        algorithm_stubs=alg_stubs,
        figure_index_rows=idx_rows,
    )


def prepare_paper(pdf_path: Path, out_dir: Path, dpi: int,
                  skip_raster: bool = False, skip_text: bool = False) -> int:
    if not pdf_path.exists():
        print(json.dumps({"error": f"PDF not found: {pdf_path}"}), file=sys.stderr)
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(str(pdf_path))

    # Step 1 — rasterize
    if skip_raster and (out_dir / "pages").is_dir():
        page_files = sorted((out_dir / "pages").glob("page_*.png"))
        print(f"[1/4] Reusing {len(page_files)} existing page images", flush=True)
    else:
        pages_dir = out_dir / "pages"
        print(f"[1/4] Rasterizing {pdf_path.name} at {dpi} DPI …", flush=True)
        page_files = rasterize_pages(doc, pages_dir, dpi)
        print(f"      wrote {len(page_files)} page images", flush=True)

    # Step 2 — extract text
    if skip_text and (out_dir / "text").is_dir():
        text_files = sorted((out_dir / "text").glob("page_*.txt"))
        per_page_text = [p.read_text(encoding="utf-8") for p in text_files]
        print(f"[2/4] Reusing {len(per_page_text)} existing text files", flush=True)
    else:
        text_dir = out_dir / "text"
        print(f"[2/4] Extracting text with PyMuPDF …", flush=True)
        per_page_text = extract_text_pages(doc, text_dir)
        print(f"      wrote text for {len(per_page_text)} pages", flush=True)

    # Step 3 — manifest
    print(f"[3/4] Scanning captions and building manifest …", flush=True)
    manifest = build_manifest(pdf_path, doc, per_page_text, page_files, out_dir, dpi)

    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest.to_jsonable(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Step 4 — skeleton
    print(f"[4/4] Writing skeleton.md …", flush=True)
    skeleton_path = out_dir / "skeleton.md"
    skeleton_path.write_text(render_skeleton(manifest), encoding="utf-8")

    doc.close()

    print()
    print("=" * 60)
    print(f"  Title (guess) : {manifest.title}")
    print(f"  Pages         : {manifest.page_count}")
    print(f"  Figures found : {len(manifest.figures)}")
    print(f"  Tables found  : {len(manifest.tables)}")
    print(f"  Algorithms    : {len(manifest.algorithms)}")
    print(f"  Font stats    : body={manifest.font_stats.get('body','?')}px, "
          f"large={manifest.font_stats.get('large','?')}px, "
          f"xlarge={manifest.font_stats.get('xlarge','?')}px")
    print("=" * 60)
    print(f"  Manifest      : {manifest_path}")
    print(f"  Skeleton MD   : {skeleton_path}")
    print("=" * 60)
    print()
    print("Next: hand this directory to an LLM following the academic-research skill")
    print("to fill in the skeleton and produce paper.md with figure descriptions.")
    return 0


def main():
    ap = argparse.ArgumentParser(
        description="Preprocess a PDF paper for agent-readable MD conversion."
    )
    ap.add_argument("pdf", type=Path, help="Path to input PDF")
    ap.add_argument("-o", "--output", type=Path, default=None,
                    help="Output directory (default: ./<pdf_stem>_prep)")
    ap.add_argument("--dpi", type=int, default=150,
                    help="Rasterization DPI. 130–180 is sane; default 150")
    ap.add_argument("--skip-raster", action="store_true",
                    help="Skip page rasterization (reuse existing pages/)")
    ap.add_argument("--skip-text", action="store_true",
                    help="Skip text extraction (reuse existing text/)")
    args = ap.parse_args()

    out_dir = args.output or Path.cwd() / f"{args.pdf.stem}_prep"
    return prepare_paper(args.pdf, out_dir, dpi=args.dpi,
                         skip_raster=args.skip_raster, skip_text=args.skip_text)


if __name__ == "__main__":
    raise SystemExit(main())
