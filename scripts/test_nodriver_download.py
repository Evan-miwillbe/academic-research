#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试 nodriver 完整的 PDF 下载流程
"""

import asyncio
import nodriver as uc
import json
import sys
import io
import os
import urllib.request

# 设置 Windows 控制台编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


async def download_pdf_test():
    """测试完整的 PDF 下载流程"""

    print("=" * 60)
    print("测试 nodriver 完整 PDF 下载流程")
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

    print(f"    找到 PDF: {pdf_url}")

    print(f"[6/6] 下载 PDF...")
    # 提取文件名
    pdf_filename = pdf_url.split("/")[-1].split("#")[0].split("?")[0]
    pdf_path = os.path.abspath(os.path.join(output_dir, pdf_filename))

    try:
        # 方法：在浏览器内用 fetch 获取 PDF 数据（携带 cookies），转为 base64 返回
        print(f"    使用浏览器会话下载 PDF...")

        # 先测试 fetch 是否成功
        fetch_test = await page.evaluate(f"""
            (async () => {{
                try {{
                    const response = await fetch("{pdf_url}");
                    return JSON.stringify({{
                        ok: response.ok,
                        status: response.status,
                        statusText: response.statusText,
                        contentType: response.headers.get('content-type')
                    }});
                }} catch (e) {{
                    return JSON.stringify({{ error: e.message }});
                }}
            }})()
        """)

        fetch_result = json.loads(fetch_test)
        print(f"    Fetch 测试结果: {fetch_result}")

        if not fetch_result.get("ok"):
            print(f"    [ERROR] Fetch 失败: {fetch_result}")
            browser.stop()
            return False

        # 下载 PDF 数据
        pdf_base64 = await page.evaluate(f"""
            (async () => {{
                const response = await fetch("{pdf_url}");
                const blob = await response.blob();
                return new Promise((resolve) => {{
                    const reader = new FileReader();
                    reader.onloadend = () => resolve(reader.result.split(',')[1]);
                    reader.readAsDataURL(blob);
                }});
            }})()
        """)

        if not pdf_base64:
            print(f"    [ERROR] 未获取到 PDF 数据")
            browser.stop()
            return False

        # 解码 base64 并保存
        import base64
        pdf_data = base64.b64decode(pdf_base64)

        with open(pdf_path, "wb") as f:
            f.write(pdf_data)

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
