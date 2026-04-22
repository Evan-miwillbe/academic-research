#!/usr/bin/env python3
"""Search arXiv API for papers by keyword or category."""

import argparse
import json
import sys
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

ARXIV_API = "http://export.arxiv.org/api/query"

CATEGORY_MAP = {
    "cs": "cs.AI",
    "cs.AI": "cs.AI",
    "cs.CL": "cs.CL",
    "cs.CV": "cs.CV",
    "cs.LG": "cs.LG",
    "cs.ML": "cs.ML",
    "cs.SE": "cs.SE",
    "cs.CR": "cs.CR",
    "cs.HC": "cs.HC",
    "cs.IR": "cs.IR",
    "cs.NE": "cs.NE",
    "cs.RO": "cs.RO",
    "eess": "eess.SP",
    "stat": "stat.ML",
    "math": "math.OC",
    "physics": "physics.data-an",
    "q-bio": "q-bio.QM",
    "q-fin": "q-fin.ST",
}


def build_query(keywords: str, categories: list[str] | None = None, days: int = 0) -> str:
    parts = []
    if keywords:
        parts.append(f"all:{keywords}")
    if categories:
        cat_parts = [f"cat:{c}" for c in categories]
        parts.append(" OR ".join(cat_parts))
    q = " AND ".join(parts) if len(parts) > 1 else (parts[0] if parts else "all")
    return q


def search_arxiv(
    query: str = "",
    categories: list[str] | None = None,
    max_results: int = 10,
    days: int = 0,
    sort_by: str = "relevance",
    sort_order: str = "descending",
) -> list[dict]:
    """Search arXiv and return list of paper dicts."""
    q = build_query(query, categories)

    sort_key_map = {"relevance": "relevance", "date": "lastUpdatedDate"}
    sb = sort_key_map.get(sort_by, "relevance")
    so = "descending" if sort_order == "descending" else "ascending"

    params = {
        "search_query": q,
        "start": 0,
        "max_results": max_results,
        "sortBy": sb,
        "sortOrder": so,
    }

    url = f"{ARXIV_API}?{urllib.parse.urlencode(params)}"

    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0 (python-urllib)")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    except Exception as e:
        print(json.dumps({"error": f"arXiv API request failed: {e}"}), file=sys.stderr)
        return []

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }

    root = ET.fromstring(data)
    entries = root.findall("atom:entry", ns)

    papers = []
    for entry in entries:
        arxiv_id_raw = entry.find("atom:id", ns).text
        arxiv_id = arxiv_id_raw.split("/abs/")[-1] if "/abs/" in arxiv_id_raw else arxiv_id_raw

        title = entry.find("atom:title", ns).text
        title = " ".join(title.split())  # normalize whitespace

        summary = entry.find("atom:summary", ns).text
        summary = " ".join(summary.split())

        published = entry.find("atom:published", ns).text
        updated = entry.find("atom:updated", ns).text

        authors = []
        for author in entry.findall("atom:author", ns):
            name = author.find("atom:name", ns).text
            authors.append(name)

        categories = []
        for cat in entry.findall("atom:category", ns):
            categories.append(cat.get("term", ""))

        # DOI
        doi_el = entry.find("arxiv:doi", ns)
        doi = doi_el.text if doi_el is not None else None

        # Journal ref
        jr_el = entry.find("arxiv:journal_ref", ns)
        journal_ref = jr_el.text if jr_el is not None else None

        # Primary category
        pc_el = entry.find("arxiv:primary_category", ns)
        primary_category = pc_el.get("term", "") if pc_el is not None else ""

        # PDF link
        pdf_link = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        abs_link = f"https://arxiv.org/abs/{arxiv_id}"

        paper = {
            "source": "arxiv",
            "arxiv_id": arxiv_id,
            "title": title,
            "authors": authors,
            "abstract": summary,
            "published": published[:10],
            "updated": updated[:10],
            "categories": categories,
            "primary_category": primary_category,
            "doi": doi,
            "journal_ref": journal_ref,
            "pdf_url": pdf_link,
            "abs_url": abs_link,
        }
        papers.append(paper)

    return papers


def main():
    parser = argparse.ArgumentParser(description="Search arXiv for academic papers")
    parser.add_argument("-q", "--query", default="", help="Search keywords")
    parser.add_argument("-c", "--categories", default="", help="arXiv categories, comma-separated")
    parser.add_argument("-n", "--max-results", type=int, default=10, help="Max results (default: 10)")
    parser.add_argument("-d", "--days", type=int, default=0, help="Filter papers from last N days")
    parser.add_argument("-s", "--sort", default="relevance", choices=["relevance", "date"])
    parser.add_argument("-o", "--output", default="json", choices=["json", "table"], help="Output format")
    args = parser.parse_args()

    cats = [c.strip() for c in args.categories.split(",") if c.strip()] if args.categories else None

    papers = search_arxiv(
        query=args.query,
        categories=cats,
        max_results=args.max_results,
        days=args.days,
        sort_by=args.sort,
    )

    if args.output == "json":
        print(json.dumps(papers, indent=2, ensure_ascii=False))
    else:
        print(f"\narXiv search results for: '{args.query}'  ({len(papers)} papers)\n")
        print(f"{'#':<4} {'Title':<60} {'Year':<6} {'Authors':<30}")
        print("-" * 110)
        for i, p in enumerate(papers, 1):
            title = p["title"][:58] + ".." if len(p["title"]) > 60 else p["title"]
            authors = ", ".join(p["authors"][:2])[:28]
            year = p["published"][:4]
            print(f"{i:<4} {title:<60} {year:<6} {authors:<30}")
        print()


if __name__ == "__main__":
    main()
