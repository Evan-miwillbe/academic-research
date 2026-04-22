#!/usr/bin/env python3
"""Exploratory paper collection for multi-agent-research.

Workflow: seed search → citation graph traversal → method clustering → diversity sampling.
Not "top N by score" — purposefully finds different schools of thought, foundational works, and emerging directions.

Output: structured directory at papers/<collection_id>/ ready for multi-agent-research consumption.
"""

import argparse
import json
import os
import sys
import time
import hashlib
import urllib.request
import urllib.parse
from datetime import datetime

# Add sibling scripts to path for search_semantic_scholar
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _SCRIPTS_DIR)
try:
    from citation_formatter import format_gb7714, format_apa, format_all_styles
except ImportError:
    format_gb7714 = None
    format_apa = None
    format_all_styles = None

S2_API = "https://api.semanticscholar.org/graph/v1/paper/search"
S2_GRAPH = "https://api.semanticscholar.org/graph/v1/paper"
S2_FIELDS = "title,authors,year,abstract,citationCount,venue,externalIds,openAccessPdf,isOpenAccess,publicationDate,tldr,publicationTypes,journal,fieldsOfStudy"
S2_CITATION_FIELDS = "citingPaper.{},{},citingPaper.citationCount".format(
    "title,authors,year,abstract,citationCount,venue,externalIds,openAccessPdf,isOpenAccess,publicationDate,tldr,publicationTypes,journal,fieldsOfStudy"
).replace(",,", ",")

# Semantic Scholar graph API endpoints
S2_REFERENCES = "https://api.semanticscholar.org/graph/v1/paper/{pid}/references?fields=citedPaper.{},citedPaper.citationCount,citedPaper.externalIds,citedPaper.abstract,citedPaper.publicationTypes&limit={}"
S2_CITATIONS = "https://api.semanticscholar.org/graph/v1/paper/{pid}/citations?fields=citingPaper.{},citingPaper.citationCount,citingPaper.externalIds,citingPaper.abstract,citingPaper.publicationTypes&limit={}"


def s2_search(query, limit=20, year=None):
    """Search Semantic Scholar and return papers."""
    params = {
        "query": query,
        "limit": min(limit, 100),
        "fields": S2_FIELDS,
    }
    if year:
        params["year"] = year
    url = f"{S2_API}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
    except Exception as e:
        print(f"[batch] S2 search failed: {e}", file=sys.stderr)
        return []
    return data.get("data", [])


def s2_get_paper(paper_id):
    """Get paper details by paperId."""
    url = f"{S2_GRAPH}/{paper_id}?fields={S2_FIELDS}"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())
    except Exception:
        return None


def s2_get_references(paper_id, limit=50):
    """Get papers this paper references (upstream / foundational)."""
    url = S2_REFERENCES.format(paper_id, limit)
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return []
    results = []
    for item in data.get("data", []):
        cited = item.get("citedPaper", {})
        if cited and cited.get("paperId"):
            results.append(cited)
    return results


def s2_get_citations(paper_id, limit=50):
    """Get papers that cite this paper (downstream / derivative work)."""
    url = S2_CITATIONS.format(paper_id, limit)
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return []
    results = []
    for item in data.get("data", []):
        citing = item.get("citingPaper", {})
        if citing and citing.get("paperId"):
            results.append(citing)
    return results


def paper_key(paper):
    """Unique key for a paper (paperId or title hash)."""
    pid = paper.get("paperId", "")
    if pid:
        return pid
    title = paper.get("title", "")
    return hashlib.md5(title.lower().encode()).hexdigest()


def normalize_paper(paper):
    """Normalize a paper dict to our standard format."""
    authors = []
    for a in paper.get("authors", []):
        name = a.get("name", "")
        if name:
            authors.append(name)

    external_ids = paper.get("externalIds", {}) or {}
    doi = external_ids.get("DOI")
    arxiv_id = external_ids.get("ArXiv")

    open_access = paper.get("openAccessPdf", {}) or {}
    pdf_url = open_access.get("url", "")
    if not pdf_url and arxiv_id:
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

    paper_meta = {
        "paper_id": paper.get("paperId", ""),
        "title": paper.get("title", ""),
        "authors": authors,
        "year": paper.get("year"),
        "abstract": paper.get("abstract", ""),
        "citation_count": paper.get("citationCount", 0),
        "venue": paper.get("venue", ""),
        "doi": doi,
        "arxiv_id": arxiv_id,
        "pdf_url": pdf_url,
        "is_open_access": paper.get("isOpenAccess", False),
        "fields_of_study": paper.get("fieldsOfStudy", []),
        "publication_types": paper.get("publicationTypes", []),
        "tldr": paper.get("tldr", {}).get("text", "") if paper.get("tldr") else "",
    }

    # Generate citations if available
    if paper.get("citationStyles"):
        paper_meta["citations"] = {k.lower(): v for k, v in paper["citationStyles"].items() if v}
        paper_meta["citations"]["source"] = "s2_api"
    elif format_all_styles:
        paper_meta["citations"] = format_all_styles(paper_meta)
        paper_meta["citations"]["source"] = "generated"

    return paper_meta


def cluster_by_method(papers):
    """Simple clustering by publication type + year + fields of study.
    Returns dict of cluster_name → list of papers.
    """
    clusters = {}
    for p in papers:
        pub_types = p.get("publication_types", []) or []
        fields = [f.lower() for f in (p.get("fields_of_study", []) or [])]
        abstract = (p.get("abstract", "") or "").lower()

        # Determine cluster label
        if "Survey" in pub_types or "Review" in pub_types:
            label = "Surveys & Reviews"
        elif p.get("citation_count", 0) > 200:
            label = "Foundational (200+ cites)"
        elif p.get("citation_count", 0) > 50:
            label = "Established (50-200 cites)"
        elif p.get("year", 0) and p["year"] >= 2024:
            label = "Emerging (2024+)"
        elif fields:
            # Use first field of study as cluster label
            label = fields[0].title() + " Research"
        elif "experiment" in abstract or "experimental" in abstract:
            label = "Experimental Studies"
        elif "theory" in abstract or "theoretical" in abstract:
            label = "Theoretical"
        elif "meta-analysis" in abstract or "meta analysis" in abstract:
            label = "Meta-analysis"
        else:
            label = "Other"

        if label not in clusters:
            clusters[label] = []
        clusters[label].append(p)
    return clusters


def diversity_sample(clusters, max_per_cluster=5, total_target=20):
    """Select papers from each cluster for diversity, not just by score."""
    selected = []
    # Sort clusters by diversity of approaches
    cluster_names = list(clusters.keys())

    # Round-robin from each cluster
    max_rounds = max_per_cluster
    for rnd in range(max_rounds):
        for cname in cluster_names:
            papers = clusters[cname]
            if rnd < len(papers):
                selected.append(papers[rnd])
                if len(selected) >= total_target:
                    return selected
    return selected[:total_target]


def build_citation_map(seed_papers, depth=1, ref_limit=30, cite_limit=20):
    """Build citation graph from seed papers.
    Returns all discovered papers + citation edges.
    """
    all_papers = {}
    edges = []

    for seed in seed_papers:
        pk = paper_key(seed)
        if pk in all_papers:
            continue
        all_papers[pk] = seed
        pid = seed.get("paperId", "")
        if not pid:
            continue

        if depth >= 1:
            print(f"  [batch] Exploring references of: {seed.get('title', '')[:60]}...")
            refs = s2_get_references(pid, limit=ref_limit)
            for r in refs:
                rk = paper_key(r)
                if rk not in all_papers:
                    all_papers[rk] = r
                edges.append({"from": pk, "to": rk, "type": "references"})
            time.sleep(0.5)  # rate limit

            print(f"  [batch] Exploring citations of: {seed.get('title', '')[:60]}...")
            cites = s2_get_citations(pid, limit=cite_limit)
            for c in cites:
                ck = paper_key(c)
                if ck not in all_papers:
                    all_papers[ck] = c
                edges.append({"from": ck, "to": pk, "type": "cited_by"})
            time.sleep(0.5)

    return list(all_papers.values()), edges


def download_papers(papers, output_dir):
    """Download PDFs for papers that have arxiv_id or open access PDF."""
    downloaded = []
    for i, p in enumerate(papers):
        pdf_url = p.get("pdf_url", "")
        arxiv_id = p.get("arxiv_id", "")

        if not pdf_url and arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

        if not pdf_url:
            print(f"  [batch] [{i+1}/{len(papers)}] No PDF available: {p.get('title', '')[:60]}...")
            continue

        # Derive filename
        title = p.get("title", "untitled")
        safe_name = title.replace("/", "_").replace("\\", "_").replace(":", "_").replace("?", "_")[:100]
        year = str(p.get("year", "????"))
        filename = f"{year}_{safe_name}.pdf"
        filepath = os.path.join(output_dir, "pdfs", filename)

        if os.path.exists(filepath):
            print(f"  [batch] [{i+1}/{len(papers)}] Already exists: {filename}")
            p["local_pdf"] = filepath
            downloaded.append(p)
            continue

        try:
            req = urllib.request.Request(pdf_url)
            req.add_header("User-Agent", "AcademicResearchSkill/1.0")
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, "wb") as f:
                f.write(data)
            print(f"  [batch] [{i+1}/{len(papers)}] Downloaded: {filename}")
            p["local_pdf"] = filepath
            downloaded.append(p)
        except Exception as e:
            print(f"  [batch] [{i+1}/{len(papers)}] Failed: {p.get('title', '')[:60]}... ({e})")

        time.sleep(0.3)

    return downloaded


def write_collection_manifest(papers, edges, collection_dir, query):
    """Write collection manifest for multi-agent-research consumption."""
    manifest = {
        "collection_query": query,
        "collected_at": datetime.now().isoformat(),
        "total_discovered": len(papers),
        "clusters": {},
        "citation_edges": len(edges),
        "papers": [],
    }

    # Cluster and sample
    normalized = [normalize_paper(p) for p in papers]
    clusters = cluster_by_method(normalized)

    for cname, cpapers in clusters.items():
        manifest["clusters"][cname] = {
            "count": len(cpapers),
            "papers": []
        }
        for p in cpapers:
            entry = {
                "paper_id": p.get("paper_id", ""),
                "title": p.get("title", ""),
                "authors": p.get("authors", []),
                "year": p.get("year"),
                "citation_count": p.get("citation_count", 0),
                "arxiv_id": p.get("arxiv_id"),
                "doi": p.get("doi"),
                "pdf_url": p.get("pdf_url", ""),
                "local_pdf": p.get("local_pdf", ""),
                "cluster": cname,
                "abstract_snippet": (p.get("abstract", "") or "")[:300],
                "citations": p.get("citations", {}),
            }
            manifest["clusters"][cname]["papers"].append(entry)
            manifest["papers"].append(entry)

    manifest_path = os.path.join(collection_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    # Write readable index
    index_path = os.path.join(collection_dir, "INDEX.md")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(f"# Paper Collection: {query}\n\n")
        f.write(f"Collected: {manifest['collected_at']}\n")
        f.write(f"Total papers: {manifest['total_discovered']}\n")
        f.write(f"Citation edges: {manifest['citation_edges']}\n")
        f.write(f"Clusters: {', '.join(manifest['clusters'].keys())}\n\n")
        f.write("## Clusters\n\n")
        for cname, cdata in manifest["clusters"].items():
            f.write(f"### {cname} ({cdata['count']} papers)\n\n")
            for j, p in enumerate(cdata["papers"], 1):
                f.write(f"{j}. **{p['title']}** ({p['year']})\n")
                f.write(f"   - Authors: {', '.join(p['authors'][:3])}\n")
                f.write(f"   - Citations: {p['citation_count']}\n")

                # Citation entries
                citations = p.get("citations", {})
                if citations:
                    gb7714 = citations.get("gb7714", "")
                    apa = citations.get("apa", "")
                    if gb7714:
                        f.write(f"   - **GB/T 7714**: {gb7714}\n")
                    if apa:
                        f.write(f"   - **APA**: {apa}\n")
                if p.get("arxiv_id"):
                    f.write(f"   - arXiv: https://arxiv.org/abs/{p['arxiv_id']}\n")
                if p.get("local_pdf"):
                    f.write(f"   - PDF: `{p['local_pdf']}`\n")
                f.write(f"   - Abstract: {p['abstract_snippet']}...\n\n")

    return manifest_path, index_path


def batch_collect(query, max_seeds=5, depth=1, ref_limit=30, cite_limit=20,
                  total_target=20, output_dir=None, year=None):
    """Full exploratory collection pipeline."""

    # Step 1: Seed search
    print(f"\n[batch] Phase 1: Seed search for '{query}'...")
    seeds = s2_search(query, limit=max_seeds * 3, year=year)
    if not seeds:
        print("[batch] ERROR: No seed papers found.", file=sys.stderr)
        return None

    # Take top seeds by citation count
    seeds.sort(key=lambda x: x.get("citationCount", 0), reverse=True)
    selected_seeds = seeds[:max_seeds]
    print(f"  [batch] Selected {len(selected_seeds)} seed papers (by citation count)")
    for s in selected_seeds:
        print(f"    - {s.get('title', '')[:70]}... (cites: {s.get('citationCount', 0)})")

    # Step 2: Citation graph traversal
    print(f"\n[batch] Phase 2: Citation graph traversal (depth={depth})...")
    all_papers, edges = build_citation_map(selected_seeds, depth=depth, ref_limit=ref_limit, cite_limit=cite_limit)
    print(f"  [batch] Discovered {len(all_papers)} unique papers, {len(edges)} citation edges")

    # Step 3: Method clustering
    print(f"\n[batch] Phase 3: Method clustering...")
    normalized = [normalize_paper(p) for p in all_papers]
    clusters = cluster_by_method(normalized)
    print(f"  [batch] Found {len(clusters)} method clusters:")
    for cname, cpapers in clusters.items():
        print(f"    - {cname}: {len(cpapers)} papers")

    # Step 4: Diversity sampling
    print(f"\n[batch] Phase 4: Diversity sampling (target={total_target})...")
    sampled = diversity_sample(clusters, max_per_cluster=total_target // max(1, len(clusters)) + 2, total_target=total_target)
    print(f"  [batch] Selected {len(sampled)} papers across {len(clusters)} clusters")

    # Step 5: Create output directory
    if not output_dir:
        date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_query = query.replace(" ", "_").replace("/", "_")[:40]
        output_dir = os.path.join("papers", f"collection_{safe_query}_{date_str}")

    os.makedirs(os.path.join(output_dir, "pdfs"), exist_ok=True)
    os.makedirs(os.path.join(output_dir, "images"), exist_ok=True)
    print(f"\n[batch] Phase 5: Output directory: {output_dir}")

    # Step 6: Download PDFs
    print(f"\n[batch] Phase 6: Downloading PDFs...")
    downloaded = download_papers(sampled, output_dir)
    print(f"  [batch] Downloaded {len(downloaded)} / {len(sampled)} papers")

    # Step 7: Write manifest
    print(f"\n[batch] Phase 7: Writing collection manifest...")
    manifest_path, index_path = write_collection_manifest(all_papers, edges, output_dir, query)
    print(f"  [batch] Manifest: {manifest_path}")
    print(f"  [batch] Index: {index_path}")

    return {
        "collection_dir": output_dir,
        "manifest_path": manifest_path,
        "index_path": index_path,
        "total_discovered": len(all_papers),
        "total_sampled": len(sampled),
        "total_downloaded": len(downloaded),
        "clusters": list(clusters.keys()),
        "edges": len(edges),
    }


def main():
    parser = argparse.ArgumentParser(description="Exploratory paper collection for research")
    parser.add_argument("-q", "--query", required=True, help="Research question / keywords")
    parser.add_argument("--seeds", type=int, default=5, help="Number of seed papers (default: 5)")
    parser.add_argument("--depth", type=int, default=1, help="Citation graph depth (default: 1)")
    parser.add_argument("--ref-limit", type=int, default=30, help="Max references per seed (default: 30)")
    parser.add_argument("--cite-limit", type=int, default=20, help="Max citations per seed (default: 20)")
    parser.add_argument("--target", type=int, default=20, help="Target papers after sampling (default: 20)")
    parser.add_argument("-o", "--output-dir", default="", help="Output directory (default: papers/collection_<query>_<date>)")
    parser.add_argument("-y", "--year", default=None, help="Year filter (e.g., '2023-2026')")
    args = parser.parse_args()

    result = batch_collect(
        query=args.query,
        max_seeds=args.seeds,
        depth=args.depth,
        ref_limit=args.ref_limit,
        cite_limit=args.cite_limit,
        total_target=args.target,
        output_dir=args.output_dir if args.output_dir else None,
        year=args.year,
    )

    if result:
        print(f"\n✅ Collection complete:")
        print(f"   Directory: {result['collection_dir']}")
        print(f"   Discovered: {result['total_discovered']} papers")
        print(f"   Sampled: {result['total_sampled']} papers")
        print(f"   Downloaded: {result['total_downloaded']} PDFs")
        print(f"   Clusters: {', '.join(result['clusters'])}")
        print(f"   Citation edges: {result['edges']}")
        print(f"\n   Ready for multi-agent-research: `cd {result['collection_dir']}` and use manifest.json")


if __name__ == "__main__":
    main()
