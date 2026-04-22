#!/usr/bin/env python3
"""Sci-Hub 免费论文下载 — 通过DOI或标题获取PDF"""
import argparse, json, sys, urllib.request, urllib.parse, re, os

MIRRORS = [
    "https://sci-hub.al",
    "https://sci-hub.shop",
    "https://sci-hub.vg",
]

def find_pdf_url(page_url, html):
    """从Sci-Hub页面提取PDF链接"""
    # Sci-Hub通常将PDF嵌入iframe或直接提供链接
    patterns = [
        r'(?:embed|src|href)=["\']([^"\']*\.pdf[^"\']*)["\']',
        r'(https?://[^\s"\'<>]+\.pdf)',
    ]
    for pat in patterns:
        m = re.search(pat, html)
        if m:
            url = m.group(1)
            if url.startswith("//"):
                url = "https:" + url
            return url
    return None

def download_from_scihub(doi_or_title, output_dir="."):
    """尝试从多个镜像下载论文"""
    for mirror in MIRRORS:
        try:
            url = f"{mirror}/{urllib.parse.quote(doi_or_title, safe='')}"
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "Accept": "text/html",
            })
            with urllib.request.urlopen(req, timeout=30) as resp:
                html = resp.read().decode("utf-8", errors="replace")

            pdf_url = find_pdf_url(url, html)
            if not pdf_url:
                continue

            # 下载PDF
            filename = doi_or_title.replace("/", "_").replace("\\", "_")[:80] + ".pdf"
            filepath = os.path.join(output_dir, filename)
            pdf_req = urllib.request.Request(pdf_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(pdf_req, timeout=60) as pdf_resp:
                with open(filepath, "wb") as f:
                    f.write(pdf_resp.read())

            return {"status": "ok", "file": filepath, "mirror": mirror, "pdf_url": pdf_url}
        except Exception as e:
            continue

    return {"status": "failed", "error": f"All mirrors failed for: {doi_or_title}"}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Download paper from Sci-Hub")
    p.add_argument("doi_or_title", help="DOI or paper title")
    p.add_argument("-o", "--output", default=".", help="Output directory")
    args = p.parse_args()
    result = download_from_scihub(args.doi_or_title, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
