#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sci-Hub 批量下载脚本 - nodriver 版本

使用 nodriver 绕过反爬检测，自动处理 ALTCHA 验证，批量下载论文 PDF。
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
from pathlib import Path

# 设置 Windows 控制台编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


class SciHubDownloader:
    """Sci-Hub 批量下载器"""

    def __init__(self, output_dir="./papers", delay=10, max_retries=3, headless=False):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.delay = delay
        self.max_retries = max_retries
        self.headless = headless
        self.browser = None
        self.page = None

        # 统计信息
        self.stats = {
            "total": 0,
            "success": 0,
            "failed": 0,
            "skipped": 0
        }

    async def start_browser(self):
        """启动浏览器"""
        print(f"[启动] 启动 nodriver 浏览器 (headless={self.headless})...")
        self.browser = await uc.start(headless=self.headless)
        self.page = await self.browser.get("https://sci-hub.st")
        await asyncio.sleep(2)
        print("[启动] 浏览器已就绪")

    async def stop_browser(self):
        """关闭浏览器"""
        if self.browser:
            self.browser.stop()
            print("[关闭] 浏览器已关闭")

    async def download_paper(self, doi, retry_count=0):
        """下载单篇论文"""

        # 检查文件是否已存在
        safe_doi = doi.replace("/", "_").replace(":", "_")
        existing_files = list(self.output_dir.glob(f"{safe_doi}*.pdf"))
        if existing_files:
            print(f"[跳过] {doi} - 文件已存在: {existing_files[0].name}")
            self.stats["skipped"] += 1
            return True

        print(f"\n{'='*60}")
        print(f"[{self.stats['total'] + 1}] 下载: {doi}")
        print(f"{'='*60}")

        try:
            # 导航回首页
            if retry_count == 0:
                await self.page.get("https://sci-hub.st")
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
                print(f"    [ERROR] 未找到 PDF 链接")

                # 重试
                if retry_count < self.max_retries:
                    print(f"    [重试] 第 {retry_count + 1}/{self.max_retries} 次重试...")
                    await asyncio.sleep(5)
                    return await self.download_paper(doi, retry_count + 1)

                self.stats["failed"] += 1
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
            return True

        except Exception as e:
            print(f"[ERROR] 下载失败: {e}")

            # 重试
            if retry_count < self.max_retries:
                print(f"[重试] 第 {retry_count + 1}/{self.max_retries} 次重试...")
                await asyncio.sleep(5)
                return await self.download_paper(doi, retry_count + 1)

            self.stats["failed"] += 1
            return False

    async def batch_download(self, dois):
        """批量下载"""
        self.stats["total"] = len(dois)

        print(f"\n{'='*60}")
        print(f"开始批量下载 {len(dois)} 篇论文")
        print(f"输出目录: {self.output_dir.absolute()}")
        print(f"下载间隔: {self.delay}s")
        print(f"{'='*60}\n")

        await self.start_browser()

        for i, doi in enumerate(dois, 1):
            success = await self.download_paper(doi.strip())

            # 下载间隔（最后一篇不需要等待）
            if i < len(dois):
                print(f"\n[等待] {self.delay}s 后继续下一篇...")
                await asyncio.sleep(self.delay)

        await self.stop_browser()

        # 打印统计
        print(f"\n{'='*60}")
        print(f"批量下载完成")
        print(f"{'='*60}")
        print(f"总计: {self.stats['total']}")
        print(f"成功: {self.stats['success']}")
        print(f"失败: {self.stats['failed']}")
        print(f"跳过: {self.stats['skipped']}")
        print(f"成功率: {self.stats['success']/self.stats['total']*100:.1f}%")
        print(f"{'='*60}\n")


async def main():
    parser = argparse.ArgumentParser(
        description="Sci-Hub 批量下载脚本 (nodriver 版本)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从文件读取 DOI 列表
  python batch_download_scihub_nodriver.py dois.txt -o ./papers

  # 直接指定 DOI
  python batch_download_scihub_nodriver.py -d "10.1038/nature12373" -o ./papers

  # 调整下载间隔和重试次数
  python batch_download_scihub_nodriver.py dois.txt -o ./papers --delay 15 --max-retries 5

  # 无头模式（后台运行）
  python batch_download_scihub_nodriver.py dois.txt -o ./papers --headless
        """
    )

    parser.add_argument("input", nargs="?", help="DOI 列表文件路径（每行一个 DOI）")
    parser.add_argument("-d", "--doi", help="单个 DOI（直接指定）")
    parser.add_argument("-o", "--output", default="./papers", help="输出目录（默认: ./papers）")
    parser.add_argument("--delay", type=int, default=10, help="下载间隔秒数（默认: 10）")
    parser.add_argument("--max-retries", type=int, default=3, help="最大重试次数（默认: 3）")
    parser.add_argument("--headless", action="store_true", help="无头模式（后台运行）")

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
    downloader = SciHubDownloader(
        output_dir=args.output,
        delay=args.delay,
        max_retries=args.max_retries,
        headless=args.headless
    )

    await downloader.batch_download(dois)


if __name__ == "__main__":
    asyncio.run(main())
