#!/usr/bin/env python3
"""
Sci-Hub 批量论文下载（CDP 版本）

通过 CDP Proxy 操作真实浏览器，自动处理 ALTCHA 验证码。

用法:
    python batch_download_scihub.py dois.txt -o ./papers --delay 5

依赖:
    - CDP Proxy 运行在 localhost:3456
    - Chrome 开启远程调试

功能:
    - 自动处理 ALTCHA proof-of-work 验证码
    - 断点续传（进度记录在 scihub-progress.json）
    - 失败重试队列
    - 支持 DOI 或论文标题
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
SCIHUB_ENTRY = "https://sci-hub.st"
PROGRESS_FILE = "scihub-progress.json"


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


def cdp_click(target_id, selector):
    """点击指定元素"""
    url = f"{CDP_BASE}/click?target={target_id}"
    req = urllib.request.Request(
        url,
        data=selector.encode("utf-8"),
        headers={"Content-Type": "text/plain"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        log("ERROR", f"CDP click failed: {e}")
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
            data = resp.read().decode("utf-8").strip()
            # 支持两种返回格式：纯文本 "OK" 或 JSON {"status":"ok"}
            if data == "OK":
                return True
            try:
                result = json.loads(data)
                return result.get("status") == "ok"
            except:
                return False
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
    return {"done": [], "failed": [], "retry_queue": []}


def save_progress(progress):
    """保存进度文件"""
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)


def download_paper(target_id, doi_or_title):
    """
    下载单篇论文

    返回:
        {"status": "success", "pdf_url": "...", "title": "..."}
        {"status": "not_found"}
        {"status": "timeout"}
    """
    # 1. 填入 DOI/标题并提交
    js_submit = f"""
    (() => {{
        const input = document.getElementById("request");
        if (!input) return JSON.stringify({{error: "no input"}});
        input.value = {json.dumps(doi_or_title)};
        input.dispatchEvent(new Event("input", {{ bubbles: true }}));
        const btn = document.querySelector("button[type=submit]");
        if (!btn) return JSON.stringify({{error: "no button"}});
        btn.click();
        return JSON.stringify({{submitted: true}});
    }})()
    """
    cdp_eval(target_id, js_submit)

    # 2. 等待页面响应（最长 15 秒）
    for i in range(15):
        time.sleep(1)

        js_check = """
        (() => {
            const title = document.title;
            const url = document.URL;
            const bodyText = document.body.innerText.substring(0, 200);

            // 检查 ALTCHA 验证码
            const hasAltcha = !!document.querySelector("altcha-widget");
            let altchaId = null;
            const altchaWidget = document.querySelector("altcha-widget");
            if (altchaWidget && altchaWidget.shadowRoot) {
                const checkbox = altchaWidget.shadowRoot.querySelector("input[type=checkbox]");
                if (checkbox) altchaId = checkbox.id;
            }
            if (!altchaId) {
                const checkboxes = [...document.querySelectorAll("input[type=checkbox]")];
                const altchaCheckbox = checkboxes.find(cb => cb.id.includes("altcha"));
                if (altchaCheckbox) altchaId = altchaCheckbox.id;
            }

            // 检查 PDF 链接
            const pdfLink = [...document.querySelectorAll("a")]
                .find(a => a.href && a.href.includes(".pdf"));

            // 检查页面状态
            const isCaptchaPage = title.includes("机器人") || title.includes("robot") || title.includes("CAPTCHA");
            const isNotFound = bodyText.includes("文章不存在") || bodyText.includes("not found") || bodyText.includes("article not found");

            return JSON.stringify({
                title,
                url,
                isCaptchaPage,
                isNotFound,
                hasAltcha,
                altchaCheckboxId: altchaId,
                pdfUrl: pdfUrl,
                hasPdf: !!pdfUrl,
                bodyPreview: bodyText.substring(0, 150)
            });
        })()
        """

        result = cdp_eval(target_id, js_check)
        if not result:
            continue

        # 3. 处理 ALTCHA 验证码
        if result.get("isCaptchaPage") and result.get("hasAltcha"):
            log("CAPTCHA", "检测到 ALTCHA 验证，自动解决...")
            checkbox_id = result.get("altchaCheckboxId")
            if checkbox_id:
                label_selector = f'label[for="{checkbox_id}"]'
                cdp_click(target_id, label_selector)
                time.sleep(5)  # 等待 proof-of-work 完成
                continue

        # 4. 论文不存在
        if result.get("isNotFound"):
            return {"status": "not_found", "doi": doi_or_title}

        # 5. 成功获取到论文
        if result.get("hasPdf"):
            return {
                "status": "success",
                "doi": doi_or_title,
                "pdf_url": result["pdfUrl"],
                "title": result.get("title", ""),
            }

        # 6. 还在加载中...
        if i == 14:
            return {
                "status": "timeout",
                "doi": doi_or_title,
                "body_preview": result.get("bodyPreview", ""),
            }

    return {"status": "timeout", "doi": doi_or_title}


def download_pdf(pdf_url, output_path):
    """下载 PDF 文件"""
    try:
        req = urllib.request.Request(
            pdf_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(output_path, "wb") as f:
                f.write(resp.read())
        return True
    except Exception as e:
        log("ERROR", f"PDF download failed: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Sci-Hub 批量论文下载（CDP 版本）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python batch_download_scihub.py dois.txt -o ./papers
    python batch_download_scihub.py dois.txt --delay 10 --max-retries 5
        """,
    )
    parser.add_argument("doi_file", help="DOI 列表文件（每行一个 DOI 或标题）")
    parser.add_argument("-o", "--output", default="./papers", help="输出目录")
    parser.add_argument("--delay", type=int, default=5, help="请求间隔（秒）")
    parser.add_argument("--max-retries", type=int, default=3, help="最大重试次数")
    parser.add_argument("--mirror", default=SCIHUB_ENTRY, help="Sci-Hub 镜像地址")

    args = parser.parse_args()

    # 检查 CDP Proxy
    if not check_cdp_health():
        log("ERROR", "CDP Proxy 未就绪，请确保:")
        log("ERROR", "  1. Chrome 开启远程调试（chrome://inspect）")
        log("ERROR", "  2. CDP Proxy 运行在 localhost:3456")
        log("ERROR", "  3. 运行 'curl http://localhost:3456/health' 检查状态")
        sys.exit(1)

    log("INFO", "CDP Proxy 已就绪")

    # 读取 DOI 列表
    if not os.path.exists(args.doi_file):
        log("ERROR", f"DOI 文件不存在: {args.doi_file}")
        sys.exit(1)

    with open(args.doi_file, "r", encoding="utf-8") as f:
        dois = [
            line.strip()
            for line in f
            if line.strip() and not line.strip().startswith("#")
        ]

    # 加载进度
    progress = load_progress()
    pending = [
        d for d in dois
        if d not in progress["done"] and d not in progress["failed"]
    ]

    os.makedirs(args.output, exist_ok=True)

    log("INFO", f"共 {len(dois)} 篇，已完成 {len(progress['done'])}，失败 {len(progress['failed'])}，待处理 {len(pending)}")

    if not pending:
        log("INFO", "所有论文已处理完毕！")
        return

    # 创建浏览器标签页
    tab_id = cdp_new_tab(args.mirror)
    if not tab_id:
        log("ERROR", "无法创建浏览器标签页")
        sys.exit(1)

    log("INFO", f"浏览器标签页已创建: {tab_id}")
    time.sleep(2)

    success_count = len(progress["done"])
    fail_count = len(progress["failed"])

    try:
        for i, doi in enumerate(pending):
            log("PROGRESS", f"[{i+1}/{len(pending)}] 处理: {doi}")

            # 每次请求前回到入口页
            if i > 0:
                log("NAV", "导航回入口页...")
                js_nav = f"""
                (() => {{
                    window.location.href = {json.dumps(args.mirror)};
                    return JSON.stringify({{navigating: true}});
                }})()
                """
                cdp_eval(tab_id, js_nav)
                time.sleep(3)

            # 下载论文（带重试）
            result = None
            for retry in range(args.max_retries):
                if retry > 0:
                    log("RETRY", f"第 {retry + 1} 次重试 {doi}...")
                    js_nav = f"""
                    (() => {{
                        window.location.href = {json.dumps(args.mirror)};
                        return JSON.stringify({{navigating: true}});
                    }})()
                    """
                    cdp_eval(tab_id, js_nav)
                    time.sleep(3)

                result = download_paper(tab_id, doi)

                if result and result.get("status") == "success":
                    break

                time.sleep(args.delay)

            # 处理结果
            if result and result.get("status") == "success":
                pdf_url = result["pdf_url"]
                pdf_filename = pdf_url.split("/")[-1] or f"{sanitize_filename(doi)}.pdf"
                pdf_path = os.path.join(args.output, pdf_filename)

                if download_pdf(pdf_url, pdf_path):
                    size_mb = os.path.getsize(pdf_path) / 1024 / 1024
                    log("SUCCESS", f"✓ {doi} → {pdf_filename} ({size_mb:.2f}MB)")
                    progress["done"].append(doi)
                    success_count += 1
                else:
                    log("WARN", f"PDF 下载失败: {doi}")
                    progress["retry_queue"].append({"doi": doi, "pdf_url": pdf_url})

            elif result and result.get("status") == "not_found":
                log("WARN", f"✗ 论文不存在: {doi}")
                progress["failed"].append(doi)
                fail_count += 1

            else:
                log("FAIL", f"✗ 处理超时/失败: {doi}")
                progress["retry_queue"].append({"doi": doi, "retries": args.max_retries})

            save_progress(progress)

            # 请求间隔
            if i < len(pending) - 1:
                log("INFO", f"等待 {args.delay}s...")
                time.sleep(args.delay)

    finally:
        # 清理浏览器标签页
        cdp_close_tab(tab_id)
        log("INFO", f"完成! 成功: {success_count}, 失败: {fail_count}, 待重试: {len(progress['retry_queue'])}")
        log("INFO", f"进度已保存到 {PROGRESS_FILE}，重新运行可断点续传")


if __name__ == "__main__":
    main()
