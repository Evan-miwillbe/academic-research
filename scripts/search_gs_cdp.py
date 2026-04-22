#!/usr/bin/env python3
"""Search Google Scholar via CDP proxy (web-access). Requires Chrome with remote debugging enabled."""

import argparse
import json
import sys
import time
import urllib.request
import urllib.parse
import urllib.error

CDP_BASE = "http://localhost:3456"
GS_URL = "https://scholar.google.com/scholar"


def cdp_get(endpoint, params=None):
    """Make a GET request to the CDP proxy."""
    url = f"{CDP_BASE}/{endpoint}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read().decode()
            return json.loads(data)
    except Exception as e:
        print(json.dumps({"error": f"CDP request failed: {endpoint}: {e}"}), file=sys.stderr)
        return None


def cdp_post(endpoint, params=None):
    """Make a POST request to the CDP proxy."""
    url = f"{CDP_BASE}/{endpoint}"
    req = urllib.request.Request(url, method="POST")
    req.add_header("Content-Type", "application/json")
    data_bytes = json.dumps(params or {}).encode()
    try:
        with urllib.request.urlopen(req, data=data_bytes, timeout=15) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        print(json.dumps({"error": f"CDP POST failed: {endpoint}: {e}"}), file=sys.stderr)
        return None


def check_cdp():
    """Check if CDP proxy is available."""
    result = cdp_get("health")
    if result and result.get("status") == "ok":
        return True
    return False


def search_google_scholar(
    query: str,
    max_results: int = 10,
    start: int = 0,
    lang: str = "en",
):
    """Search Google Scholar via CDP and return structured results."""
    if not check_cdp():
        print(json.dumps({
            "error": "CDP proxy not available. Please enable Chrome remote debugging: "
                     "open chrome://inspect/#remote-debugging and check 'Allow remote debugging'"
        }), file=sys.stderr)
        return []

    # Get or create a tab
    targets = cdp_get("targets")
    target_id = None
    if targets and targets.get("targets"):
        # Use first existing tab
        target_id = targets["targets"][0].get("targetId")
    else:
        # Create new tab
        new_tab = cdp_get("new", {"url": "about:blank"})
        if new_tab:
            target_id = new_tab.get("targetId")

    if not target_id:
        print(json.dumps({"error": "No Chrome tab available"}), file=sys.stderr)
        return []

    # Navigate to Google Scholar
    url_params = {
        "q": query,
        "hl": lang,
        "num": min(max_results, 20),
        "start": start,
    }
    url = f"{GS_URL}?{urllib.parse.urlencode(url_params)}"

    nav_result = cdp_get("navigate", {"target": target_id, "url": url})
    if not nav_result:
        print(json.dumps({"error": "Failed to navigate to Google Scholar"}), file=sys.stderr)
        return []

    # Wait for page to load
    time.sleep(3)

    # Extract results via JavaScript
    js_code = """
    async () => {
        // Wait for results or CAPTCHA
        for (let i = 0; i < 20; i++) {
            if (document.querySelector('#gs_res_ccl') || document.querySelector('#gs_captcha_ccl')) break;
            await new Promise(r => setTimeout(r, 500));
        }

        // CAPTCHA check
        if (document.querySelector('#gs_captcha_ccl') || document.body.innerText.includes('unusual traffic')) {
            return JSON.stringify({ error: 'captcha', message: 'CAPTCHA required' });
        }

        const items = document.querySelectorAll('#gs_res_ccl .gs_r.gs_or.gs_scl');
        const results = Array.from(items).map((item, i) => {
            const titleEl = item.querySelector('.gs_rt a');
            const meta = item.querySelector('.gs_a')?.textContent || '';
            const parts = meta.split(' - ');
            const authors = parts[0]?.trim() || '';
            const journalYear = parts[1]?.trim() || '';
            const citedByEl = item.querySelector('.gs_fl a[href*="cites"]');
            const relatedEl = item.querySelector('.gs_fl a[href*="related"]');
            const versionsEl = item.querySelector('.gs_fl a[href*="cluster"]');

            return {
                n: i + 1,
                title: titleEl?.textContent?.trim() || item.querySelector('.gs_rt')?.textContent?.trim() || '',
                href: titleEl?.href || '',
                authors,
                journalYear,
                citedBy: citedByEl?.textContent?.match(/\\d+/)?.[0] || '0',
                citedByUrl: citedByEl?.href || '',
                dataCid: item.getAttribute('data-cid') || '',
                fullTextUrl: (item.querySelector('.gs_ggs a') || item.querySelector('.gs_or_ggsm a'))?.href || '',
                snippet: item.querySelector('.gs_rs')?.textContent?.trim()?.substring(0, 200) || '',
                relatedUrl: relatedEl?.href || '',
                versionsUrl: versionsEl?.href || '',
                versions: versionsEl?.textContent?.match(/\\d+/)?.[0] || ''
            };
        });

        const totalText = document.querySelector('#gs_ab_md')?.textContent?.trim() || '';
        return JSON.stringify({ total: totalText, resultCount: results.length, results });
    }
    """

    result = cdp_post(f"eval?target={target_id}", {"code": js_code})
    if not result:
        print(json.dumps({"error": "Failed to extract results"}), file=sys.stderr)
        return []

    # The result comes back as a string containing JSON
    try:
        # Handle nested JSON (CDP returns result.value as string)
        value = result.get("result", {}).get("result", {}).get("value", "{}")
        if isinstance(value, str):
            data = json.loads(value)
        else:
            data = value
    except json.JSONDecodeError:
        print(json.dumps({"error": "Failed to parse result data"}), file=sys.stderr)
        return []

    if data.get("error") == "captcha":
        print(json.dumps({
            "error": "captcha",
            "message": "Google Scholar requires CAPTCHA verification. Please complete it in your browser."
        }), file=sys.stderr)
        return []

    # Convert to our standard paper format
    papers = []
    for item in data.get("results", []):
        paper = {
            "source": "google_scholar",
            "title": item.get("title", ""),
            "authors": item.get("authors", ""),
            "journal_year": item.get("journalYear", ""),
            "url": item.get("href", ""),
            "citation_count": int(item.get("citedBy", 0)),
            "cited_by_url": item.get("citedByUrl", ""),
            "data_cid": item.get("dataCid", ""),
            "full_text_url": item.get("fullTextUrl", ""),
            "snippet": item.get("snippet", ""),
            "versions_url": item.get("versionsUrl", ""),
            "versions_count": item.get("versions", ""),
        }
        papers.append(paper)

    return papers


def main():
    parser = argparse.ArgumentParser(description="Search Google Scholar via CDP")
    parser.add_argument("-q", "--query", required=True, help="Search keywords")
    parser.add_argument("-n", "--max-results", type=int, default=10, help="Max results (default: 10)")
    parser.add_argument("-s", "--start", type=int, default=0, help="Result offset for pagination")
    parser.add_argument("-l", "--lang", default="en", help="Language (default: en)")
    parser.add_argument("-o", "--output", default="json", choices=["json", "table"], help="Output format")
    args = parser.parse_args()

    papers = search_google_scholar(
        query=args.query,
        max_results=args.max_results,
        start=args.start,
        lang=args.lang,
    )

    if args.output == "json":
        print(json.dumps(papers, indent=2, ensure_ascii=False))
    else:
        print(f"\nGoogle Scholar search results for: '{args.query}'  ({len(papers)} papers)\n")
        print(f"{'#':<4} {'Title':<60} {'Year':<6} {'Cites':<8} {'Full Text':<10}")
        print("-" * 100)
        for i, p in enumerate(papers, 1):
            title = p["title"][:58] + ".." if len(p["title"]) > 60 else p["title"]
            # Extract year from journal_year field (e.g., "2024")
            import re
            year_match = re.search(r'\b(20\d{2})\b', p.get("journal_year", ""))
            year = year_match.group(1) if year_match else ""
            print(f"{i:<4} {title:<60} {year:<6} {p['citation_count']:<8} {'Y' if p['full_text_url'] else 'N':<10}")
        print()


if __name__ == "__main__":
    main()
