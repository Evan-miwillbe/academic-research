#!/usr/bin/env python3
"""Search OpenAlex API for papers by keyword (250M+ works, free, no API key)."""

import argparse
import json
import os
import sys
import urllib.request
import urllib.parse

# Add sibling scripts to path for citation_formatter
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _SCRIPTS_DIR)
try:
    from citation_formatter import format_all_styles
except ImportError:
    format_all_styles = None

OPENALEX_API = "https://api.openalex.org/works"


def search_openalex(
    query: str,
    max_results: int = 10,
    sort: str = "relevance",
    page: int = 1,
    from_publication_date: str | None = None,
) -> list[dict]:
    """Search OpenAlex and return list of paper dicts."""
    params = {
        "search": query,
        "per_page": max_results,
        "page": page,
    }

    sort_map = {
        "relevance": "relevance",
        "cites": "cited_by_count:desc",
        "date": "publication_date:desc",
    }
    sort_val = sort_map.get(sort, "relevance")
    if sort_val != "relevance":
        params["sort"] = sort_val

    if from_publication_date:
        params["from_publication_date"] = from_publication_date

    url = f"{OPENALEX_API}?{urllib.parse.urlencode(params)}"

    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0 (mailto:research@example.com)")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
    except Exception as e:
        print(json.dumps({"error": f"OpenAlex API request failed: {e}"}), file=sys.stderr)
        return []

    papers = []
    for item in data.get("results", []):
        authors = []
        for a in item.get("authorships", []):
            name = a.get("author", {}).get("display_name", "")
            if name:
                authors.append(name)

        concepts = []
        for c in item.get("concepts", []):
            if c.get("score", 0) > 0.5:
                concepts.append(c.get("display_name", ""))

        doi = item.get("doi")
        doi_url = doi if doi else ""

        oapdf = item.get("open_access", {}).get("oa_url", "")
        pdf_url = ""
        for loc in item.get("locations", []):
            if loc.get("pdf_url"):
                pdf_url = loc["pdf_url"]
                break
        if not pdf_url and oapdf:
            pdf_url = oapdf

        # Rebuild abstract from inverted index
        abstract_raw = item.get("abstract_inverted_index", "")
        abstract = ""
        if isinstance(abstract_raw, dict):
            tokens = [(int(v), k) for k, vals in abstract_raw.items() if isinstance(vals, list) for v in vals]
            tokens.sort()
            abstract = " ".join(t[1] for t in tokens)

        paper = {
            "source": "openalex",
            "openalex_id": item.get("id", ""),
            "title": item.get("title", ""),
            "authors": authors,
            "year": item.get("publication_year"),
            "publication_date": item.get("publication_date", ""),
            "abstract": abstract,
            "citation_count": item.get("cited_by_count", 0),
            "doi": doi_url,
            "url": item.get("primary_location", {}).get("source", {}).get("url", "") if item.get("primary_location") else "",
            "pdf_url": pdf_url,
            "is_oa": item.get("open_access", {}).get("is_oa", False),
            "concepts": concepts,
            "type": item.get("type", ""),
            "host_venue": item.get("primary_location", {}).get("source", {}).get("display_name", "") if item.get("primary_location") else "",
        }

        # Generate citations locally
        if format_all_styles:
            paper["citations"] = format_all_styles(paper)

        papers.append(paper)

    return papers


def main():
    parser = argparse.ArgumentParser(description="Search OpenAlex for academic papers")
    parser.add_argument("-q", "--query", required=True, help="Search keywords")
    parser.add_argument("-n", "--max-results", type=int, default=10, help="Max results (default: 10)")
    parser.add_argument("-s", "--sort", default="relevance", choices=["relevance", "cites", "date"])
    parser.add_argument("-p", "--page", type=int, default=1, help="Page number")
    parser.add_argument("-o", "--output", default="json", choices=["json", "table"], help="Output format")
    args = parser.parse_args()

    papers = search_openalex(
        query=args.query,
        max_results=args.max_results,
        sort=args.sort,
        page=args.page,
    )

    if args.output == "json":
        print(json.dumps(papers, indent=2, ensure_ascii=False))
    else:
        print(f"\nOpenAlex search results for: '{args.query}'  ({len(papers)} papers)\n")
        print(f"{'#':<4} {'Title':<55} {'Year':<6} {'Cites':<8} {'OA':<4} {'Authors':<25}")
        print("-" * 110)
        for i, p in enumerate(papers, 1):
            title = p["title"][:53] + ".." if len(p["title"]) > 55 else p["title"]
            authors = ", ".join(p["authors"][:2])[:23]
            print(f"{i:<4} {title:<55} {p['year'] or '':<6} {p['citation_count']:<8} {'Y' if p['is_oa'] else 'N':<4} {authors:<25}")
        print()


if __name__ == "__main__":
    main()
