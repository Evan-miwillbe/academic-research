#!/usr/bin/env python3
"""Unpaywall API 批量下载脚本"""
import urllib.request
import json
import time
import os
import sys
import re

def sanitize_filename(name):
    """清理文件名"""
    name = re.sub(r'[<>:"/\|?*]', '_', name)
    return name[:200]

def download_via_unpaywall(doi, output_dir, email="your@email.com"):
    """通过Unpaywall API下载论文"""
    api_url = f"https://api.unpaywall.org/v2/{doi}?email={email}"
    
    try:
        # 查询OA链接
        with urllib.request.urlopen(api_url, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        
        # 提取最佳OA位置
        best_oa = data.get('best_oa_location')
        if not best_oa or not best_oa.get('url_for_pdf'):
            return None, "No OA version"
        
        pdf_url = best_oa['url_for_pdf']
        title = data.get('title', doi.replace('/', '_'))
        
        # 下载PDF
        filename = f"{sanitize_filename(title)}.pdf"
        filepath = os.path.join(output_dir, filename)
        
        if os.path.exists(filepath):
            return filepath, "Already exists"
        
        req = urllib.request.Request(pdf_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            with open(filepath, 'wb') as f:
                f.write(resp.read())
        
        return filepath, "Success"
    
    except Exception as e:
        return None, str(e)

def main():
    if len(sys.argv) < 2:
        print("用法: python batch_download_unpaywall.py <doi_list.txt> [-o output_dir]")
        sys.exit(1)
    
    doi_file = sys.argv[1]
    output_dir = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == '-o' else './papers'
    
    os.makedirs(output_dir, exist_ok=True)
    
    with open(doi_file, 'r', encoding='utf-8') as f:
        dois = [line.strip() for line in f if line.strip()]
    
    print(f"开始下载 {len(dois)} 篇论文（Unpaywall API）")
    print(f"输出目录: {output_dir}\n")
    
    success = 0
    failed = []
    
    for i, doi in enumerate(dois, 1):
        print(f"[{i}/{len(dois)}] {doi}...", end=' ')
        filepath, status = download_via_unpaywall(doi, output_dir)

        if filepath:
            print(f"[OK] {status}")
            success += 1
        else:
            print(f"[FAIL] {status}")
            failed.append((doi, status))

        time.sleep(1)  # 礼貌性延迟

    print(f"\n完成! 成功: {success}/{len(dois)} ({success*100//len(dois)}%)")

    if failed:
        print(f"\n失败列表 ({len(failed)}篇):")
        for doi, reason in failed[:10]:
            print(f"  {doi} - {reason}")

if __name__ == '__main__':
    main()
