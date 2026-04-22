#!/usr/bin/env python3
"""Export bibliography from a paper collection manifest.

Supports GB/T 7714-2015 (default), APA, MLA, Chicago, IEEE, Vancouver.
Outputs markdown, BibTeX, or plain text.
"""

import argparse
import json
import os
import re
import sys

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _SCRIPTS_DIR)
try:
    from citation_formatter import format_gb7714, format_apa, format_mla, format_chicago, format_ieee, format_vancouver
except ImportError:
    format_gb7714 = format_apa = format_mla = format_chicago = format_ieee = format_vancouver = None

FORMATTERS = {
    "gb7714": format_gb7714,
    "gb": format_gb7714,
    "apa": format_apa,
    "mla": format_mla,
    "chicago": format_chicago,
    "ieee": format_ieee,
    "vancouver": format_vancouver,
}


def sanitize_bibtex_key(title: str, year: str, authors: list) -> str:
    """Generate a BibTeX entry key from paper metadata."""
    first_author = authors[0].split()[-1].lower() if authors else "unknown"
    year_str = str(year) if year else "nd"
    # Extract first few meaningful words from title
    words = re.findall(r'[a-zA-Z]+', title)
    word = words[0].lower() if words else "paper"
    return f"{first_author}{year_str}{word}"


def to_bibtex(paper: dict, seq: int = 1) -> str:
    """Convert a paper dict to BibTeX entry."""
    authors = paper.get("authors", ["Unknown"])
    title = paper.get("title", "Untitled")
    year = paper.get("year", "nd")
    doi = paper.get("doi", "")
    url = paper.get("pdf_url", "") or paper.get("url", "")
    journal = paper.get("journal", "") or paper.get("venue", "")
    volume = paper.get("volume", "")
    pages = paper.get("pages", "")
    arxiv_id = paper.get("arxiv_id", "")

    key = sanitize_bibtex_key(title, year, authors)
    author_str = " and ".join(authors)

    if arxiv_id:
        entry_type = "article"
        extra = f"  journal   = {{arXiv preprint arXiv:{arxiv_id}}},\n"
    elif journal:
        entry_type = "article"
        extra = f"  journal   = {{{journal}}},\n"
        if volume:
            extra += f"  volume    = {{{volume}}},\n"
        if pages:
            extra += f"  pages     = {{{pages}}},\n"
    else:
        entry_type = "misc"
        extra = ""

    bibtex = f"@{entry_type}{{{key},\n"
    bibtex += f"  author    = {{{author_str}}},\n"
    bibtex += f"  title     = {{{title}}},\n"
    bibtex += f"  year      = {{{year}}},\n"
    bibtex += extra
    if doi:
        bibtex += f"  doi       = {{{doi}}},\n"
    elif url:
        bibtex += f"  url       = {{{url}}},\n"
    bibtex += "}"
    return bibtex


def main():
    parser = argparse.ArgumentParser(description="Export bibliography from paper collection")
    parser.add_argument("--manifest", required=True, help="Path to manifest.json or paper JSON file")
    parser.add_argument("--style", default="gb7714", choices=list(FORMATTERS.keys()), help="Citation style")
    parser.add_argument("--output-format", default="markdown", choices=["markdown", "bibtex", "txt"], help="Output format")
    parser.add_argument("-o", "--output", default="", help="Output file path")
    args = parser.parse_args()

    # Load manifest
    try:
        with open(args.manifest, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading manifest: {e}", file=sys.stderr)
        sys.exit(1)

    # Extract papers list
    if isinstance(data, list):
        papers = data
    elif "papers" in data:
        papers = data["papers"]
    else:
        # Try to find papers in clusters
        papers = []
        for cname, cdata in data.get("clusters", {}).items():
            papers.extend(cdata.get("papers", []))

    if not papers:
        print("Error: No papers found in manifest.", file=sys.stderr)
        sys.exit(1)

    # Deduplicate by paper_id or title
    seen = set()
    unique_papers = []
    for p in papers:
        pid = p.get("paper_id", "") or p.get("title", "")
        if pid and pid not in seen:
            seen.add(pid)
            unique_papers.append(p)

    # Format output
    if args.output_format == "bibtex":
        output = "\n\n".join(to_bibtex(p, i + 1) for i, p in enumerate(unique_papers))
    elif args.output_format == "txt":
        formatter = FORMATTERS.get(args.style)
        if formatter:
            lines = []
            for i, p in enumerate(unique_papers, 1):
                lines.append(formatter(p, seq=i))
            output = "\n".join(lines)
        else:
            output = "Formatter not available."
    else:  # markdown
        formatter = FORMATTERS.get(args.style)
        if formatter:
            lines = [f"# References\n\n"]
            for i, p in enumerate(unique_papers, 1):
                citation = formatter(p, seq=i)
                lines.append(f"{citation}\n")
            output = "".join(lines)
        else:
            output = "Formatter not available."

    # Write output
    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"Bibliography written to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
