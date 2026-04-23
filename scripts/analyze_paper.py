#!/usr/bin/env python3
"""Generate structured analysis notes for a paper. Outputs markdown with frontmatter.

Integrates best practices from pdf-paper-to-md and pdf_paper_skill:
- Two-layer structure: text layer (prose, formulas, tables) + visual layer (figures)
- Formulas in fenced code blocks (not LaTeX) for tokenizer friendliness
- Tables always as markdown tables, never images
- Implementation checklist with gotchas from ablations/footnotes
- Figure index at the end for agent navigation
- Verification checklist before output
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


def sanitize_filename(name: str, max_len: int = 100) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name[:max_len]


# ---------- PDF text extraction ----------

def extract_text_from_pdf(pdf_path: str, max_pages: int = 30) -> str:
    if not HAS_PYMUPDF:
        return ""
    doc = fitz.open(pdf_path)
    texts = []
    for i in range(min(max_pages, doc.page_count)):
        texts.append(doc[i].get_text())
    doc.close()
    return "\n".join(texts)


def extract_metadata_from_text(text: str) -> dict:
    lines = text.split("\n")
    title = ""
    abstract = ""

    for line in lines[:20]:
        line = line.strip()
        if line and len(line) > 10:
            title = line
            break

    in_abstract = False
    abstract_lines = []
    for line in lines:
        stripped = line.strip().lower()
        if stripped.startswith("abstract"):
            in_abstract = True
            continue
        if in_abstract:
            if stripped.startswith("1 ") or stripped.startswith("introduction") or stripped.startswith("i. introduction"):
                break
            abstract_lines.append(line.strip())

    abstract = " ".join(abstract_lines)
    word_count = len(text.split())

    return {
        "title": title,
        "abstract": abstract[:2000],
        "word_count": word_count,
        "pages_approx": word_count // 250,
    }


# ---------- Prep manifest detection ----------

def load_prep_manifest(pdf_path: str) -> dict | None:
    """If a prep/ directory exists next to the PDF, load its manifest.json."""
    pdf_dir = os.path.dirname(os.path.abspath(pdf_path))
    pdf_stem = os.path.splitext(os.path.basename(pdf_path))[0]

    candidates = [
        os.path.join(pdf_dir, f"{pdf_stem}_prep"),
        os.path.join(pdf_dir, "prep"),
    ]
    for c in candidates:
        manifest_path = os.path.join(c, "manifest.json")
        if os.path.exists(manifest_path):
            with open(manifest_path, "r", encoding="utf-8") as f:
                return json.load(f)
    return None


# ---------- Note generation ----------

def generate_note_template(
    title: str,
    abstract: str,
    pdf_path: str,
    arxiv_id: str = "",
    source: str = "",
    metadata: dict | None = None,
    prep_manifest: dict | None = None,
) -> tuple[str, str]:
    now = datetime.now().strftime("%Y-%m-%d")
    safe_title = sanitize_filename(title) if title else (arxiv_id or "unknown_paper")
    filename = f"{now}_{safe_title}.md"

    frontmatter = [
        "---",
        f"title: '{title}'" if title else "title: ''",
        f"date: {now}",
        f"arxiv_id: {arxiv_id}" if arxiv_id else "",
        f"source: {source}" if source else "",
        f"pdf_path: {pdf_path}" if pdf_path else "",
        "tags: [paper, to-analyze]",
        "status: draft",
        "---",
        "",
    ]

    prep_info = ""
    if prep_manifest:
        n_figs = len(prep_manifest.get("figures", []))
        n_tabs = len(prep_manifest.get("tables", []))
        n_algos = len(prep_manifest.get("algorithms", []))
        prep_info = (
            f"> **Prep manifest**: {prep_manifest.get('page_count', '?')} pages, "
            f"{n_figs} figures, {n_tabs} tables, {n_algos} algorithms detected.\n"
            f"> **Rasterized pages**: see `pages/` directory next to this PDF.\n"
        )

    sections = [
        "# Paper Analysis: " + (title or "Untitled"),
        "",
        "## Core Info",
        "",
        f"- **arXiv ID**: {arxiv_id or 'N/A'}",
        f"- **Source**: {source or 'N/A'}",
        f"- **Date Analyzed**: {now}",
        f"- **PDF**: {pdf_path or 'N/A'}",
        prep_info,
        "---",
        "",
        "## 0. TL;DR",
        "",
        "<!-- TODO: 200-400 words. Problem -> Idea -> Key result numbers -> Cost/overhead. -->",
        "",
        "**Problem.** ",
        "",
        "**Idea.** ",
        "",
        "**Results.** ",
        "",
        "**Cost.** ",
        "",
        "---",
        "",
        "## 1. Notation",
        "",
        "<!-- TODO: Symbol | Meaning table for every symbol used below. -->",
        "",
        "| Symbol | Meaning |",
        "|---|---|",
        "| | |",
        "",
        "---",
        "",
        "## 2. Research Problem",
        "",
        "*What problem does this paper address? Why does it matter? What prior work fails to do.*",
        "",
        "- Problem: ",
        "- Motivation: ",
        "- Gap in existing work: ",
        "",
        "---",
        "",
        "## 3. Method Overview",
        "",
        "*Describe the core methodology/approach.*",
        "",
        "**Key formulas** (in code blocks, not LaTeX):",
        "",
        "```",
        "<!-- TODO: copy key equations as monospace text -->",
        "```",
        "",
        "**Pseudocode** (copy verbatim, do not paraphrase):",
        "",
        "```python",
        "<!-- TODO: paste paper's Algorithm/pseudocode verbatim -->",
        "```",
        "",
        "- Architecture/Framework: ",
        "- Key innovations: ",
        "",
        "---",
        "",
        "## 4. Experimental Setup",
        "",
        "<!-- TODO: datasets, baselines, metrics, hyperparameters, eval protocol. -->",
        "",
        "- Datasets: ",
        "- Baselines: ",
        "- Metrics: ",
        "",
        "---",
        "",
        "## 5. Results",
        "",
        "<!-- TODO: convert every table to a markdown table. Bold best-per-row. Add delta column. -->",
        "",
        "**Table 1**: <!-- caption -->",
        "",
        "| Method | Metric A | Metric B | Delta |",
        "|---|---:|---:|---:|",
        "| Baseline | | | |",
        "| **Ours** | | | |",
        "",
        "---",
        "",
        "## 6. Figures",
        "",
        "<!-- TODO: for each figure, write dense prose with: -->",
        "<!-- 1) Structure (panels, layout) -->",
        "<!-- 2) Axes (labels, ranges, scale) -->",
        "<!-- 3) Series (colors, markers) -->",
        "<!-- 4) Key numbers (peaks, gaps, crossovers) -->",
        "<!-- 5) Qualitative pattern -->",
        "<!-- 6) What it demonstrates -->",
        "",
    ]

    if prep_manifest:
        for fig in prep_manifest.get("figures", []):
            sections.extend([
                f"**Figure {fig['number']} ({fig['caption']})**",
                "",
                f"*Text description of Figure {fig['number']}*:",
                "<!-- TODO: verbose description -->",
                "",
            ])
    else:
        sections.append("*Text description of Figure 1*: <!-- TODO -->")
        sections.append("")

    sections.extend([
        "---",
        "",
        "## 7. Ablations",
        "",
        "<!-- TODO: preserve every row - ablations are the source of gotchas. -->",
        "",
        "",
        "---",
        "",
        "## 8. Deep Analysis",
        "",
        "### Strengths",
        "",
        "- ",
        "",
        "### Limitations",
        "",
        "- ",
        "",
        "### Comparison with Related Work",
        "",
        "- ",
        "",
        "---",
        "",
        "## 9. Scoring (0-10)",
        "",
        "| Dimension | Score | Notes |",
        "|-----------|-------|-------|",
        "| Innovation | /10 | |",
        "| Technical Quality | /10 | |",
        "| Experiment Thoroughness | /10 | |",
        "| Writing Quality | /10 | |",
        "| Practical Value | /10 | |",
        "",
        "---",
        "",
        "## 10. Implementation Checklist (methods paper only)",
        "",
        "<!-- TODO: concrete steps for an agent to implement this method. -->",
        "",
        "If you're implementing this method in an existing codebase, do this:",
        "",
        "1. **<Concrete step>** - parameters, defaults, where in the model.",
        "2. **<Next step>** ...",
        "",
        "**Gotchas to avoid:**",
        "- <specific thing from an ablation or footnote>",
        "",
        "---",
        "",
        "## 11. Verification Checklist",
        "",
        "- [ ] Can I understand every figure from its text description alone?",
        "- [ ] Are all key numerical results in the text?",
        "- [ ] Are all formulas in monospace code blocks (not LaTeX)?",
        "- [ ] Is every table a markdown table (not an image)?",
        "- [ ] Is every algorithm verbatim with comments preserved?",
        "- [ ] Does the TL;DR cover: problem, idea, key results, cost?",
        "- [ ] Is there an implementation checklist (if methods paper)?",
        "",
        "---",
        "",
        "## 12. Related Papers",
        "",
        "- ",
        "",
        "## 13. Notes",
        "",
        "*Free-form notes and thoughts.*",
        "",
    ])

    return filename, "\n".join(frontmatter + sections)


def main():
    parser = argparse.ArgumentParser(description="Generate structured analysis notes for a paper")
    parser.add_argument("--pdf", required=True, help="Path to the PDF file")
    parser.add_argument("--arxiv-id", default="", help="arXiv paper ID")
    parser.add_argument("--source", default="", help="Source identifier")
    parser.add_argument("--title", default="", help="Paper title (optional)")
    parser.add_argument("-o", "--output-dir", default="./papers", help="Output directory")
    parser.add_argument("--max-pages", type=int, default=30, help="Max pages to extract text from")
    args = parser.parse_args()

    if not os.path.exists(args.pdf):
        print(json.dumps({"error": f"PDF file not found: {args.pdf}"}), file=sys.stderr)
        sys.exit(1)

    text = ""
    if HAS_PYMUPDF:
        text = extract_text_from_pdf(args.pdf, max_pages=args.max_pages)

    meta = extract_metadata_from_text(text) if text else {}
    title = args.title or meta.get("title", "")
    abstract = meta.get("abstract", "")

    prep = load_prep_manifest(args.pdf)

    filename, content = generate_note_template(
        title=title,
        abstract=abstract,
        pdf_path=args.pdf,
        arxiv_id=args.arxiv_id,
        source=args.source,
        metadata=meta,
        prep_manifest=prep,
    )

    os.makedirs(args.output_dir, exist_ok=True)
    filepath = os.path.join(args.output_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    result = {
        "status": "generated",
        "output": filepath,
        "filename": filename,
        "title": title,
        "pdf_source": args.pdf,
        "text_extracted_pages": min(args.max_pages, meta.get("pages_approx", 0)) if text else 0,
        "prep_manifest_found": prep is not None,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
