#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sci-Hub 批量下载脚本 - 增强版（测试多镜像+随机延迟+错误分类）

测试改进：
1. 多镜像自动切换
2. 随机延迟（8-15s）
3. 错误分类（论文不存在 vs 网络问题）
4. 失败队列和断点续传
"""

import asyncio
import nodriver as uc
import json
import sys
import io
import os
import base64
import argparse
import time
import random
from pathlib import Path
from datetime import datetime

# 设置 Windows 控制台编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


# Sci-Hub 镜像列表（按可用性排序）
SCIHUB_MIRRORS = [
    'https://sci-hub.st',
    'https://sci-hub.se',
    'https://sci-hub.ru',
    'https://sci-hub.ren',
]


class DownloadError:
    """下载错误分类"""
    PAPER_NOT_FOUND = "paper_not_found"  # 论文不存在
    NETWORK_ERROR = "network_error"      # 网络问题
    CAPTCHA_FAILED = "captcha_failed"    # 验证码失败
    UNKNOWN = "unknown"                  # 未知错误


class SciHubDownloaderEnhanced:
    """Sci-Hub 批量下载器（增强版）"""

    def __init__(self, output_dir="./papers", delay_range=(8, 15), max_retries=3,
                 headless=False, progress_file="download_progress.json"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.delay_range = delay_range
        self.max_retries = max_retries
        self.headless = headless
        self.progress_file = Path(progress_file)

        self.browser = None
        self.page = None
        self.current_mirror_index = 0

        # 统计信息
        self.stats = {
            "total": 0,
            "success": 0,
            "failed": 0,
            "skipped": 0,
            "paper_not_found": 0,
            "network_error": 0,
            "captcha_failed": 0
        }

        # 失败队列
        self.failed_queue = []

        # 加载进度
        self.progress = self.load_progress()

    def load_progress(self):
        """加载下载进度"""
        if self.progress_file.exists():
            with open(self.progress_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"completed": [], "failed": []}

    def save_progress(self):
        """保存下载进度"""
        with open(self.progress_file, 'w', encoding='utf-8') as f:
            json.dump(self.progress, f, indent=2, ensure_ascii=False)

    def get_current_mirror(self):
        """获取当前镜像"""
        return SCIHUB_MIRRORS[self.current_mirror_index]

    def switch_mirror(self):
        """切换到下一个镜像"""
        self.current_mirror_index = (self.current_mirror_index + 1) % len(SCIHUB_MIRRORS)
        new_mirror = self.get_current_mirror()
        print(f"[镜像切换] 切换到: {new_mirror}")
        return new_mirror

    def get_random_delay(self):
        """获取随机延迟"""
        return random.uniform(*self.delay_range)

    async def start_browser(self):
        """启动浏览器"""
        print(f"[启动] 启动 nodriver 浏览器 (headless={self.headless})...")
        self.browser = await uc.start(headless=self.headless)
        mirror = self.get_current_mirror()
        self.page = await self.browser.get(mirror)
        await asyncio.sleep(2)
        print(f"[启动] 浏览器已就绪，当前镜像: {mirror}")

    async def stop_browser(self):
        """关闭浏览器"""
        if self.browser:
            self.browser.stop()
            print("[关闭] 浏览器已关闭")

    def classify_error(self, error_msg, page_content=""):
        """分类错误类型"""
        error_msg_lower = str(error_msg).lower()
        page_content_lower = page_content.lower()

        # 论文不存在的特征
        if any(keyword in page_content_lower for keyword in [
            "article not found", "no pdf", "not available",
            "does not exist", "未找到", "不存在"
        ]):
            return DownloadError.PAPER_NOT_FOUND

        # 验证码失败
        if "altcha" in error_msg_lower or "captcha" in error_msg_lower:
            return DownloadError.CAPTCHA_FAILED

        # 网络错误
        if any(keyword in error_msg_lower for keyword in [
            "timeout", "connection", "network", "403", "502", "503"
        ]):
            return DownloadError.NETWORK_ERROR

        return DownloadError.UNKNOWN

    async def download_paper(self, doi, retry_count=0, mirror_retry=False):
        """下载单篇论文"""

        # 检查是否已完成
        if doi in self.progress["completed"]:
            print(f"[跳过] {doi} - 已在进度记录中")
            self.stats["skipped"] += 1
            return True

        # 检查文件是否已存在
        safe_doi = doi.replace("/", "_").replace(":", "_")
        existing_files = list(self.output_dir.glob(f"{safe_doi}*.pdf"))
        if existing_files:
            print(f"[跳过] {doi} - 文件已存在: {existing_files[0].name}")
            self.stats["skipped"] += 1
            self.progress["completed"].append(doi)
            self.save_progress()
            return True

        print(f"\n{'='*60}")
        print(f"[{self.stats['total'] + 1}] 下载: {doi}")
        print(f"当前镜像: {self.get_current_mirror()}")
        print(f"{'='*60}")

        try:
            # 导航回首页
            if retry_count == 0 and not mirror_retry:
                mirror = self.get_current_mirror()
                await self.page.get(mirror)
                await asyncio.sleep(2)

            # 提交 DOI
            print(f"[1/5] 提交 DOI...")
            await self.page.evaluate(f"""
                const input = document.getElementById("request");
                if (input) {{
                    input.value = "{doi}";
                    input.dispatchEvent(new Event("input", {{ bubbles: true }}));
                }}
                const btn = document.querySelector("button[type=submit]");
                if (btn) btn.click();
            """)
            await asyncio.sleep(3)

            # 检查页面内容（用于错误分类）
            page_text = await self.page.evaluate("document.body.innerText")

            # 检查并处理 ALTCHA
            print(f"[2/5] 检查 ALTCHA...")
            altcha_result = await self.page.evaluate("""
                (() => {
                    const hasAltcha = !!document.querySelector("altcha-widget");
                    let altchaId = null;
                    if (hasAltcha) {
                        const widget = document.querySelector("altcha-widget");
                        if (widget && widget.shadowRoot) {
                            const checkbox = widget.shadowRoot.querySelector("input[type=checkbox]");
                            if (checkbox) altchaId = checkbox.id;
                        }
                    }
                    return JSON.stringify({ hasAltcha, altchaId });
                })()
            """)

            altcha_data = json.loads(altcha_result)
            if altcha_data["hasAltcha"]:
                print(f"    检测到 ALTCHA，自动点击...")
                checkbox_id = altcha_data["altchaId"]
                if checkbox_id:
                    await self.page.evaluate(f"""
                        const label = document.querySelector('label[for="{checkbox_id}"]');
                        if (label) label.click();
                    """)
                    await asyncio.sleep(5)

            # 提取 PDF 链接
            print(f"[3/5] 提取 PDF 链接...")
            pdf_result = await self.page.evaluate("""
                (() => {
                    const iframe = document.querySelector('iframe[src*=".pdf"]');
                    const embed = document.querySelector('embed[src*=".pdf"]');
                    const object_tag = document.querySelector('object[data*=".pdf"]');
                    const link = document.querySelector('a[href*="storage"][href*=".pdf"]');

                    let pdfUrl = null;
                    if (iframe) pdfUrl = iframe.src;
                    else if (embed) pdfUrl = embed.src;
                    else if (object_tag) pdfUrl = object_tag.data;
                    else if (link) pdfUrl = link.href;

                    return JSON.stringify({ pdfUrl });
                })()
            """)

            pdf_data = json.loads(pdf_result)
            pdf_url = pdf_data["pdfUrl"]

            if not pdf_url:
                # 分类错误
                error_type = self.classify_error("PDF not found", page_text)

                if error_type == DownloadError.PAPER_NOT_FOUND:
                    print(f"    [论文不存在] Sci-Hub 未收录此论文")
                    self.stats["paper_not_found"] += 1
                    self.stats["failed"] += 1
                    self.failed_queue.append({
                        "doi": doi,
                        "error": "paper_not_found",
                        "mirror": self.get_current_mirror()
                    })
                    return False

                # 尝试切换镜像
                if not mirror_retry and len(SCIHUB_MIRRORS) > 1:
                    print(f"    [切换镜像] 尝试其他镜像...")
                    new_mirror = self.switch_mirror()
                    await self.page.get(new_mirror)
                    await asyncio.sleep(2)
                    return await self.download_paper(doi, retry_count, mirror_retry=True)

                # 重试
                if retry_count < self.max_retries:
                    print(f"    [重试] 第 {retry_count + 1}/{self.max_retries} 次重试...")
                    await asyncio.sleep(5)
                    return await self.download_paper(doi, retry_count + 1)

                self.stats["failed"] += 1
                self.failed_queue.append({
                    "doi": doi,
                    "error": "pdf_not_found",
                    "mirror": self.get_current_mirror()
                })
                return False

            pdf_url_clean = pdf_url.split("#")[0]
            print(f"    找到 PDF: {pdf_url_clean}")

            # 导航到 PDF 页面
            print(f"[4/5] 加载 PDF...")
            await self.page.get(pdf_url_clean)
            await asyncio.sleep(3)

            # 使用 CDP Page.printToPDF 下载
            print(f"[5/5] 下载 PDF...")
            result = await self.page.send(uc.cdp.page.print_to_pdf())

            # 提取 base64 数据
            if isinstance(result, tuple):
                pdf_base64 = result[0] if result else None
            else:
                pdf_base64 = result

            if not pdf_base64:
                print(f"    [ERROR] CDP 未返回 PDF 数据")
                self.stats["failed"] += 1
                self.failed_queue.append({
                    "doi": doi,
                    "error": "cdp_failed",
                    "mirror": self.get_current_mirror()
                })
                return False

            pdf_bytes = base64.b64decode(pdf_base64)

            # 保存文件
            pdf_filename = pdf_url_clean.split("/")[-1]
            if not pdf_filename.endswith(".pdf"):
                pdf_filename = f"{safe_doi}.pdf"

            pdf_path = self.output_dir / pdf_filename
            with open(pdf_path, "wb") as f:
                f.write(pdf_bytes)

            file_size = pdf_path.stat().st_size
            size_mb = file_size / 1024 / 1024

            # 验证 PDF
            with open(pdf_path, "rb") as f:
                header = f.read(4)
                if header != b'%PDF':
                    print(f"    [WARNING] 文件头不是 PDF 格式")
                    self.stats["failed"] += 1
                    return False

            print(f"[SUCCESS] 下载成功！")
            print(f"    文件: {pdf_path.name}")
            print(f"    大小: {size_mb:.2f} MB ({file_size:,} bytes)")

            self.stats["success"] += 1
            self.progress["completed"].append(doi)
            self.save_progress()
            return True

        except Exception as e:
            error_type = self.classify_error(str(e))

            if error_type == DownloadError.NETWORK_ERROR:
                print(f"[网络错误] {e}")
                self.stats["network_error"] += 1
            else:
                print(f"[ERROR] {e}")

            # 重试
            if retry_count < self.max_retries:
                print(f"[重试] 第 {retry_count + 1}/{self.max_retries} 次重试...")
                await asyncio.sleep(5)
                return await self.download_paper(doi, retry_count + 1)

            self.stats["failed"] += 1
            self.failed_queue.append({
                "doi": doi,
                "error": str(e),
                "error_type": error_type,
                "mirror": self.get_current_mirror()
            })
            return False

    async def batch_download(self, dois):
        """批量下载"""
        self.stats["total"] = len(dois)

        print(f"\n{'='*60}")
        print(f"开始批量下载 {len(dois)} 篇论文（增强版测试）")
        print(f"输出目录: {self.output_dir.absolute()}")
        print(f"延迟范围: {self.delay_range[0]}-{self.delay_range[1]}s（随机）")
        print(f"镜像数量: {len(SCIHUB_MIRRORS)}")
        print(f"{'='*60}\n")

        await self.start_browser()

        for i, doi in enumerate(dois, 1):
            success = await self.download_paper(doi.strip())

            # 随机延迟（最后一篇不需要等待）
            if i < len(dois):
                delay = self.get_random_delay()
                print(f"\n[等待] {delay:.1f}s 后继续下一篇...")
                await asyncio.sleep(delay)

        await self.stop_browser()

        # 保存失败队列
        if self.failed_queue:
            failed_file = self.output_dir / "failed_dois.json"
            with open(failed_file, 'w', encoding='utf-8') as f:
                json.dump(self.failed_queue, f, indent=2, ensure_ascii=False)
            print(f"\n[失败队列] 已保存到: {failed_file}")

        # 打印统计
        print(f"\n{'='*60}")
        print(f"批量下载完成（增强版测试）")
        print(f"{'='*60}")
        print(f"总计: {self.stats['total']}")
        print(f"成功: {self.stats['success']}")
        print(f"失败: {self.stats['failed']}")
        print(f"  - 论文不存在: {self.stats['paper_not_found']}")
        print(f"  - 网络错误: {self.stats['network_error']}")
        print(f"  - 验证码失败: {self.stats['captcha_failed']}")
        print(f"跳过: {self.stats['skipped']}")
        if self.stats['total'] > 0:
            print(f"成功率: {self.stats['success']/self.stats['total']*100:.1f}%")
        print(f"{'='*60}\n")


async def main():
    parser = argparse.ArgumentParser(
        description="Sci-Hub 批量下载脚本（增强版测试）",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("input", nargs="?", help="DOI 列表文件路径")
    parser.add_argument("-d", "--doi", help="单个 DOI")
    parser.add_argument("-o", "--output", default="./papers_test", help="输出目录")
    parser.add_argument("--delay-min", type=float, default=8, help="最小延迟秒数")
    parser.add_argument("--delay-max", type=float, default=15, help="最大延迟秒数")
    parser.add_argument("--max-retries", type=int, default=3, help="最大重试次数")
    parser.add_argument("--headless", action="store_true", help="无头模式")
    parser.add_argument("--progress-file", default="download_progress.json", help="进度文件")

    args = parser.parse_args()

    # 获取 DOI 列表
    dois = []
    if args.doi:
        dois = [args.doi]
    elif args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            dois = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    else:
        parser.error("必须指定 DOI 列表文件或使用 -d 指定单个 DOI")

    if not dois:
        print("[ERROR] 没有找到有效的 DOI")
        return

    # 创建下载器并执行
    downloader = SciHubDownloaderEnhanced(
        output_dir=args.output,
        delay_range=(args.delay_min, args.delay_max),
        max_retries=args.max_retries,
        headless=args.headless,
        progress_file=args.progress_file
    )

    await downloader.batch_download(dois)


if __name__ == "__main__":
    asyncio.run(main())
