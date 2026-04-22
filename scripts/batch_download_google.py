#!/usr/bin/env python3
"""
Google Scholar "filetype:pdf" 批量下载

通过 CDP 浏览器搜索论文标题 + filetype:pdf，点进结果页查找PDF下载。

用法:
    python batch_download_google.py papers.json -o ./papers --delay 5

依赖:
    - CDP Proxy 运行在 localhost:3456
    - Chrome 开启远程调试

输入格式:
    papers.json 应包含论文列表，每篇论文需有 "title" 字段
    [
        {"title": "Attention is all you need", "doi": "..."},
        ...
    ]
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CDP_BASE = "http://localhost:3456"
PROGRESS_FILE = "google-progress.json"


def log(tag, msg):
    """带时间戳的日志输出"""
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {tag:8s} {msg}")


def cdp_eval(target_id, js_code):
    """执行 JavaScript 并返回结果"""
    url = f"{CDP_BASE}/eval?target={target_id}"
    req = urllib.request.Request(
        url,
        data=js_code.encode("utf-8"),
        headers={"Content-Type": "text/plain"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if not data.get("value"):
                return None
            try:
                return json.loads(data["value"])
            except (json.JSONDecodeError, TypeError):
                return data["value"]
    except Exception as e:
        log("ERROR", f"CDP eval failed: {e}")
        return None


def cdp_navigate(target_id, url):
    """导航到指定 URL"""
    nav_url = f"{CDP_BASE}/navigate?target={target_id}&url={urllib.parse.quote(url)}"
    try:
        with urllib.request.urlopen(nav_url, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        log("ERROR", f"CDP navigate failed: {e}")
        return None


def cdp_new_tab(url):
    """创建新标签页"""
    req_url = f"{CDP_BASE}/new?url={urllib.parse.quote(url)}"
    try:
        with urllib.request.urlopen(req_url, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("targetId")
    except Exception as e:
        log("ERROR", f"Failed to create tab: {e}")
        return None


def cdp_close_tab(target_id):
    """关闭标签页"""
    url = f"{CDP_BASE}/close?target={target_id}"
    try:
        urllib.request.urlopen(url, timeout=5)
    except Exception:
        pass


def check_cdp_health():
    """检查 CDP Proxy 是否就绪"""
    try:
        with urllib.request.urlopen(f"{CDP_BASE}/health", timeout=5) as resp:
            return resp.read().decode("utf-8").strip() == "OK"
    except Exception:
        return False


def sanitize_filename(name):
    """清理文件名中的非法字符"""
    return "".join(c if c.isalnum() or c in ".-_" else "_" for c in name)[:120]


def load_progress():
    """加载进度文件"""
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"done": [], "failed": []}


def save_progress(progress):
    """保存进度文件"""
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)


def search_and_download(paper, output_dir, delay=5):
    """
    搜索并下载单篇论文

    返回:
        {"status": "success", "filename": "..."}
        {"status": "not_found"}
        {"status": "error", "reason": "..."}
    """
    title = paper.get("title", "")
    if not title:
        return {"status": "error", "reason": "no title"}

    # 构建搜索 URL
    query = f'"{title}" filetype:pdf'
    search_url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"

    # 创建搜索标签页
    search_tab = cdp_new_tab(search_url)
    if not search_tab:
        return {"status": "error", "reason": "failed to create search tab"}

    time.sleep(3)  # 等待搜索结果加载

    # 提取前3个搜索结果链接
    js_extract_links = """
    (() => {
        const results = [...document.querySelectorAll("a")].filter(a => {
            const href = a.href;
            return href && href.startsWith("http") && !href.includes("google.com");
        });
        return JSON.stringify(results.slice(0, 3).map(a => a.href));
    })()
    """

    links = cdp_eval(search_tab, js_extract_links)
    cdp_close_tab(search_tab)

    if not links or len(links) == 0:
        return {"status": "not_found", "reason": "no search results"}

    log("INFO", f"找到 {len(links)} 个候选链接")

    # 逐个点进去查找 PDF
    for i, link in enumerate(links):
        log("INFO", f"检查链接 {i+1}/{len(links)}: {link[:60]}...")

        detail_tab = cdp_new_tab(link)
        if not detail_tab:
            continue

        time.sleep(3)  # 等待页面加载

        # 检查是否是 PDF 或包含 PDF 下载链接
        js_check_pdf = """
        (() => {
            const contentType = document.contentType || "";
            const isPdfPage = contentType.includes("application/pdf");

            if (isPdfPage) {
                return JSON.stringify({isPdf: true, url: document.URL});
            }

            // 查找 PDF 下载链接
            const pdfLinks = [...document.querySelectorAll("a")].filter(a => {
                const href = a.href;
                return href && href.toLowerCase().endsWith(".pdf");
            });

            if (pdfLinks.length > 0) {
                return JSON.stringify({isPdf: false, pdfUrl: pdfLinks[0].href});
            }

            return JSON.stringify({isPdf: false, pdfUrl: null});
        })()
        """

        result = cdp_eval(detail_tab, js_check_pdf)
        cdp_close_tab(detail_tab)

        if not result:
            continue

        # 找到 PDF，下载
        pdf_url = result.get("url") if result.get("isPdf") else result.get("pdfUrl")
        if pdf_url:
            filename = sanitize_filename(paper.get("doi", title).replace("/", "_")) + ".pdf"
            output_path = os.path.join(output_dir, filename)

            try:
                req = urllib.request.Request(
                    pdf_url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                )
                with urllib.request.urlopen(req, timeout=60) as resp:
                    with open(output_path, "wb") as f:
                        f.write(resp.read())

                size_mb = os.path.getsize(output_path) / 1024 / 1024
                log("SUCCESS", f"✓ 下载成功: {filename} ({size_mb:.2f}MB)")
                return {"status": "success", "filename": filename}

            except Exception as e:
                log("ERROR", f"下载失败: {e}")
                continue

        time.sleep(delay)

    return {"status": "not_found", "reason": "no pdf found in search results"}


def main():
    parser = argparse.ArgumentParser(
        description="Google filetype:pdf 批量下载",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python batch_download_google.py papers.json -o ./papers
    python batch_download_google.py papers.json --delay 10
        """,
    )
    parser.add_argument("papers_file", help="论文列表 JSON 文件")
    parser.add_argument("-o", "--output", default="./papers", help="输出目录")
    parser.add_argument("--delay", type=int, default=5, help="请求间隔（秒）")

    args = parser.parse_args()

    # 检查 CDP Proxy
    if not check_cdp_health():
        log("ERROR", "CDP Proxy 未就绪")
        sys.exit(1)

    log("INFO", "CDP Proxy 已就绪")

    # 读取论文列表
    if not os.path.exists(args.papers_file):
        log("ERROR", f"文件不存在: {args.papers_file}")
        sys.exit(1)

    with open(args.papers_file, "r", encoding="utf-8") as f:
        papers = json.load(f)

    # 加载进度
    progress = load_progress()
    pending = [
        p for p in papers
        if p.get("title") not in progress["done"] and p.get("title") not in progress["failed"]
    ]

    os.makedirs(args.output, exist_ok=True)

    log("INFO", f"共 {len(papers)} 篇，已完成 {len(progress['done'])}，失败 {len(progress['failed'])}，待处理 {len(pending)}")

    if not pending:
        log("INFO", "所有论文已处理完毕！")
        return

    success_count = len(progress["done"])
    fail_count = len(progress["failed"])

    for i, paper in enumerate(pending):
        title = paper.get("title", "")
        log("PROGRESS", f"[{i+1}/{len(pending)}] {title[:60]}...")

        result = search_and_download(paper, args.output, args.delay)

        if result.get("status") == "success":
            progress["done"].append(title)
            success_count += 1
        else:
            progress["failed"].append(title)
            fail_count += 1
            log("WARN", f"✗ 失败: {result.get('reason', 'unknown')}")

        save_progress(progress)

        if i < len(pending) - 1:
            log("INFO", f"等待 {args.delay}s...")
            time.sleep(args.delay)

    log("INFO", f"完成! 成功: {success_count}, 失败: {fail_count}")


if __name__ == "__main__":
    main()
