#!/usr/bin/env python3
"""Semantic Scholar API批量下载（查OA链接）"""
import urllib.request
import json
import time
import os
import sys
import re

def sanitize_filename(name):
    name = re.sub(r'[<>:"/\|?*]', '_', name)
    return name[:200]

def download_via_s2(doi, output_dir):
    """通过Semantic Scholar API查找OA链接并下载"""
    api_url = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}?fields=title,openAccessPdf"
    
    try:
        req = urllib.request.Request(api_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        
        pdf_url = data.get('openAccessPdf', {}).get('url')
        if not pdf_url:
            return None, "No OA PDF"
        
        title = data.get('title', doi.replace('/', '_'))
        filename = f"{sanitize_filename(title)}.pdf"
        filepath = os.path.join(output_dir, filename)
        
        if os.path.exists(filepath):
            return filepath, "Exists"
        
        # 下载PDF
        req = urllib.request.Request(pdf_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            with open(filepath, 'wb') as f:
                f.write(resp.read())
        
        return filepath, "OK"
    
    except Exception as e:
        return None, str(e)[:50]

def main():
    doi_file = sys.argv[1]
    output_dir = sys.argv[3] if len(sys.argv) > 3 else './papers'
    os.makedirs(output_dir, exist_ok=True)
    
    with open(doi_file, 'r', encoding='utf-8') as f:
        dois = [line.strip() for line in f if line.strip()]
    
    print(f"Semantic Scholar API: {len(dois)} papers")
    success = 0
    
    for i, doi in enumerate(dois, 1):
        print(f"[{i}/{len(dois)}] {doi}...", end=' ', flush=True)
        filepath, status = download_via_s2(doi, output_dir)
        
        if filepath:
            print(f"[OK] {status}")
            success += 1
        else:
            print(f"[FAIL] {status}")
        
        time.sleep(1)
    
    print(f"\nDone: {success}/{len(dois)} ({success*100//len(dois)}%)")

if __name__ == '__main__':
    main()
