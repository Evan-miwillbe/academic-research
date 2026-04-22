#!/usr/bin/env python3
"""Search Semantic Scholar API for papers by keyword."""

import argparse
import json
import sys
import urllib.request
import urllib.parse

S2_API = "https://api.semanticscholar.org/graph/v1/paper/search"
S2_GRAPHQL = "https://api.semanticscholar.org/graph/v1/paper/search/bulk"

FIELDS = "title,authors,year,externalIds,abstract,citationCount,venue,publicationDate,tldr,isOpenAccess,openAccessPdf,publicationTypes,journal,url,citationStyles"


def search_semantic_scholar(
    query: str,
    max_results: int = 10,
    year: str | None = None,
    fields_of_study: list[str] | None = None,
) -> list[dict]:
    """Search Semantic Scholar and return list of paper dicts."""
    params = {
        "query": query,
        "limit": max_results,
        "fields": FIELDS,
    }
    if year:
        params["year"] = year
    if fields_of_study:
        params["fieldsOfStudy"] = ",".join(fields_of_study)

    url = f"{S2_API}?{urllib.parse.urlencode(params)}"

    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
    except Exception as e:
        print(json.dumps({"error": f"Semantic Scholar API request failed: {e}"}), file=sys.stderr)
        return []

    papers = []
    for item in data.get("data", []):
        authors = []
        for a in item.get("authors", []):
            name = a.get("name", "")
            if name:
                authors.append(name)

        external_ids = item.get("externalIds", {}) or {}
        doi = external_ids.get("DOI")
        arxiv_id = external_ids.get("ArXiv")
        mag_id = external_ids.get("MAG")
        pubmed_id = external_ids.get("PubMed")

        open_access = item.get("openAccessPdf", {}) or {}
        pdf_url = open_access.get("url", "")
        if not pdf_url and arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

        paper = {
            "source": "semantic_scholar",
            "paper_id": item.get("paperId", ""),
            "title": item.get("title", ""),
            "authors": authors,
            "year": item.get("year"),
            "abstract": item.get("abstract", ""),
            "citation_count": item.get("citationCount", 0),
            "venue": item.get("venue", ""),
            "journal": item.get("journal", {}).get("name", "") if item.get("journal") else "",
            "doi": doi,
            "arxiv_id": arxiv_id,
            "url": item.get("url", f"https://www.semanticscholar.org/paper/{item.get('paperId', '')}"),
            "pdf_url": pdf_url,
            "is_open_access": item.get("isOpenAccess", False),
            "tldr": item.get("tldr", {}).get("text", "") if item.get("tldr") else "",
            "publication_types": item.get("publicationTypes", []),
            "citations": {k.lower(): v for k, v in (item.get("citationStyles", {}) or {}).items() if v},
        }
        papers.append(paper)

    return papers


def main():
    parser = argparse.ArgumentParser(description="Search Semantic Scholar for academic papers")
    parser.add_argument("-q", "--query", required=True, help="Search keywords")
    parser.add_argument("-n", "--max-results", type=int, default=10, help="Max results (default: 10)")
    parser.add_argument("-y", "--year", default=None, help="Year filter, e.g. '2024' or '2020-2024'")
    parser.add_argument("-o", "--output", default="json", choices=["json", "table"], help="Output format")
    parser.add_argument("--with-citations", action="store_true", help="Include pre-formatted citations in table output")
    args = parser.parse_args()

    papers = search_semantic_scholar(
        query=args.query,
        max_results=args.max_results,
        year=args.year,
    )

    if args.output == "json":
        print(json.dumps(papers, indent=2, ensure_ascii=False))
    else:
        print(f"\nSemantic Scholar search results for: '{args.query}'  ({len(papers)} papers)\n")
        print(f"{'#':<4} {'Title':<55} {'Year':<6} {'Cites':<8} {'Authors':<30}")
        print("-" * 110)
        for i, p in enumerate(papers, 1):
            title = p["title"][:53] + ".." if len(p["title"]) > 55 else p["title"]
            authors = ", ".join(p["authors"][:2])[:28]
            print(f"{i:<4} {title:<55} {p['year'] or '':<6} {p['citation_count']:<8} {authors:<30}")
        print()

    if args.with_citations and args.output == "table":
        for i, p in enumerate(papers, 1):
            citations = p.get("citations", {})
            if citations:
                print(f"\n[{i}] {p['title']}")
                for style, text in citations.items():
                    print(f"  {style}: {text}")


if __name__ == "__main__":
    main()
