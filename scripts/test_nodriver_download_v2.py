#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试 nodriver 完整的 PDF 下载流程 - 使用 CDP Page.printToPDF
"""

import asyncio
import nodriver as uc
import json
import sys
import io
import os
import base64

# 设置 Windows 控制台编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


async def download_pdf_test():
    """测试完整的 PDF 下载流程"""

    print("=" * 60)
    print("测试 nodriver 完整 PDF 下载流程 (CDP printToPDF)")
    print("=" * 60)

    test_doi = "10.1038/nature12373"
    output_dir = "./test_downloads"
    os.makedirs(output_dir, exist_ok=True)

    print(f"\n[1/6] 启动浏览器...")
    browser = await uc.start(headless=False)

    print(f"[2/6] 访问 Sci-Hub...")
    page = await browser.get("https://sci-hub.st")
    await asyncio.sleep(2)

    print(f"[3/6] 提交 DOI: {test_doi}")
    await page.evaluate(f"""
        const input = document.getElementById("request");
        if (input) {{
            input.value = "{test_doi}";
            input.dispatchEvent(new Event("input", {{ bubbles: true }}));
        }}
        const btn = document.querySelector("button[type=submit]");
        if (btn) btn.click();
    """)

    await asyncio.sleep(3)

    print(f"[4/6] 检查并处理 ALTCHA...")
    altcha_result = await page.evaluate("""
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
        print("    检测到 ALTCHA，自动点击...")
        checkbox_id = altcha_data["altchaId"]
        if checkbox_id:
            await page.evaluate(f"""
                const label = document.querySelector('label[for="{checkbox_id}"]');
                if (label) label.click();
            """)
            await asyncio.sleep(5)

    print(f"[5/6] 提取 PDF 链接...")
    pdf_result = await page.evaluate("""
        (() => {
            // 4种PDF提取方式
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
        print("    [ERROR] 未找到 PDF 链接")
        browser.stop()
        return False

    # 去掉 URL 中的 fragment (#navpanes=0&view=FitH)
    pdf_url_clean = pdf_url.split("#")[0]
    print(f"    找到 PDF: {pdf_url_clean}")

    print(f"[6/6] 下载 PDF (使用 CDP Page.printToPDF)...")

    # 导航到 PDF URL
    print(f"    导航到 PDF 页面...")
    await page.get(pdf_url_clean)
    await asyncio.sleep(3)  # 等待 PDF 加载

    try:
        # 使用 CDP 的 Page.printToPDF 命令
        print(f"    调用 CDP Page.printToPDF...")
        result = await page.send(uc.cdp.page.print_to_pdf())

        # CDP 返回的是 tuple，第一个元素是 base64 编码的 PDF
        if isinstance(result, tuple):
            pdf_base64 = result[0] if result else None
        else:
            pdf_base64 = result

        if not pdf_base64:
            print(f"    [ERROR] CDP 未返回 PDF 数据")
            browser.stop()
            return False

        pdf_bytes = base64.b64decode(pdf_base64)

        # 提取文件名
        pdf_filename = pdf_url_clean.split("/")[-1]
        pdf_path = os.path.abspath(os.path.join(output_dir, pdf_filename))

        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)

        file_size = os.path.getsize(pdf_path)
        size_mb = file_size / 1024 / 1024

        print(f"\n[SUCCESS] PDF 下载成功！")
        print(f"    文件: {pdf_path}")
        print(f"    大小: {size_mb:.2f} MB ({file_size:,} bytes)")

        # 验证是否为有效 PDF
        with open(pdf_path, "rb") as f:
            header = f.read(4)
            if header == b'%PDF':
                print(f"    验证: 有效的 PDF 文件")
            else:
                print(f"    [WARNING] 文件头不是 PDF 格式: {header}")

        browser.stop()
        return True

    except Exception as e:
        print(f"\n[ERROR] PDF 下载失败: {e}")
        import traceback
        traceback.print_exc()
        browser.stop()
        return False


async def main():
    print("\n[START] 开始测试 nodriver PDF 下载\n")
    success = await download_pdf_test()

    if success:
        print("\n" + "=" * 60)
        print("[PASS] 测试通过！nodriver 可以成功下载 PDF")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("[FAIL] 测试失败")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
