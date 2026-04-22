#!/usr/bin/env python3
"""ChinaXiv 中文预印本搜索 — 中科院文献情报中心"""
import argparse, json, sys, urllib.request, urllib.parse

def search_chinaxiv(query, limit=10):
    """搜索 ChinaXiv 预印本
    API endpoint: https://www.chinaxiv.org/api/search
    """
    params = urllib.parse.urlencode({
        "query": query,
        "page": 1,
        "size": limit,
    })
    url = f"https://www.chinaxiv.org/api/search?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        results = []
        for item in data.get("data", {}).get("list", []):
            results.append({
                "title": item.get("title", ""),
                "authors": item.get("authors", ""),
                "date": item.get("submitDate", ""),
                "id": item.get("id", ""),
                "url": f"https://www.chinaxiv.org/abs/{item.get('id', '')}",
                "pdf": f"https://www.chinaxiv.org/pdf/{item.get('id', '')}",
                "subject": item.get("subject", ""),
            })
        return results
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return []

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Search ChinaXiv")
    p.add_argument("-q", "--query", required=True)
    p.add_argument("-n", "--limit", type=int, default=10)
    args = p.parse_args()
    results = search_chinaxiv(args.query, args.limit)
    print(json.dumps(results, ensure_ascii=False, indent=2))
