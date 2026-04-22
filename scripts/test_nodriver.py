#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sci-Hub 批量下载测试脚本 - nodriver 版本

测试 nodriver 的反检测能力和 ALTCHA 处理效果
"""

import asyncio
import nodriver as uc
import json
import time
import sys
import io

# 设置 Windows 控制台编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


async def test_scihub_with_nodriver():
    """测试 nodriver 访问 Sci-Hub 并处理 ALTCHA"""

    print("=" * 60)
    print("测试 nodriver 访问 Sci-Hub")
    print("=" * 60)

    # 启动浏览器
    print("\n[1/5] 启动 nodriver 浏览器...")
    browser = await uc.start(headless=False)  # 先用可见模式测试

    # 打开 Sci-Hub
    print("[2/5] 访问 Sci-Hub...")
    page = await browser.get("https://sci-hub.st")
    await asyncio.sleep(2)

    # 检查页面标题
    title = await page.evaluate("document.title")
    print(f"    页面标题: {title}")

    # 测试 DOI 提交
    test_doi = "10.1038/nature12373"
    print(f"\n[3/5] 测试提交 DOI: {test_doi}")

    # 填入 DOI
    await page.evaluate(f"""
        const input = document.getElementById("request");
        if (input) {{
            input.value = "{test_doi}";
            input.dispatchEvent(new Event("input", {{ bubbles: true }}));
        }}
    """)

    # 点击提交按钮
    await page.evaluate("""
        const btn = document.querySelector("button[type=submit]");
        if (btn) btn.click();
    """)

    print("    已提交，等待响应...")
    await asyncio.sleep(3)

    # 检查是否有 ALTCHA
    print("\n[4/5] 检查 ALTCHA 验证码...")
    altcha_check = await page.evaluate("""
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

            return JSON.stringify({
                hasAltcha,
                altchaId,
                title: document.title,
                url: document.URL
            });
        })()
    """)

    result = json.loads(altcha_check)
    print(f"    ALTCHA 检测结果: {result}")

    if result["hasAltcha"]:
        print("    检测到 ALTCHA，尝试自动点击...")
        checkbox_id = result["altchaId"]
        if checkbox_id:
            # 点击 label 触发 checkbox
            await page.evaluate(f"""
                const label = document.querySelector('label[for="{checkbox_id}"]');
                if (label) {{
                    label.click();
                    console.log("已点击 ALTCHA checkbox");
                }}
            """)
            print("    已点击 ALTCHA checkbox，等待 proof-of-work 完成...")
            await asyncio.sleep(5)

    # 检查 PDF 链接
    print("\n[5/5] 检查 PDF 链接...")
    pdf_check = await page.evaluate("""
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

            return JSON.stringify({
                hasPdf: !!pdfUrl,
                pdfUrl,
                title: document.title,
                bodyPreview: document.body.innerText.substring(0, 200)
            });
        })()
    """)

    pdf_result = json.loads(pdf_check)
    print(f"    PDF 检测结果: {pdf_result}")

    if pdf_result["hasPdf"]:
        print(f"\n✅ 成功！找到 PDF: {pdf_result['pdfUrl']}")
    else:
        print(f"\n⚠️  未找到 PDF")
        print(f"    页面内容预览: {pdf_result['bodyPreview'][:100]}...")

    # 保持浏览器打开以便观察
    print("\n浏览器将保持打开 10 秒以便观察...")
    await asyncio.sleep(10)

    browser.stop()
    print("\n测试完成！")


async def test_multiple_requests():
    """测试连续请求是否触发验证码"""

    print("\n" + "=" * 60)
    print("测试连续请求（验证码触发测试）")
    print("=" * 60)

    test_dois = [
        "10.1038/nature12373",
        "10.1126/science.1259855",
        "10.1016/j.cell.2014.05.010"
    ]

    browser = await uc.start(headless=False)
    page = await browser.get("https://sci-hub.st")
    await asyncio.sleep(2)

    for i, doi in enumerate(test_dois, 1):
        print(f"\n[{i}/{len(test_dois)}] 测试 DOI: {doi}")

        # 导航回首页
        if i > 1:
            await page.get("https://sci-hub.st")
            await asyncio.sleep(2)

        # 提交 DOI
        await page.evaluate(f"""
            const input = document.getElementById("request");
            if (input) {{
                input.value = "{doi}";
                input.dispatchEvent(new Event("input", {{ bubbles: true }}));
            }}
            const btn = document.querySelector("button[type=submit]");
            if (btn) btn.click();
        """)

        await asyncio.sleep(3)

        # 检查 ALTCHA
        altcha_check = await page.evaluate("""
            (() => {
                const hasAltcha = !!document.querySelector("altcha-widget");
                return JSON.stringify({ hasAltcha, title: document.title });
            })()
        """)

        result = json.loads(altcha_check)
        if result["hasAltcha"]:
            print(f"    ⚠️  第 {i} 次请求触发了 ALTCHA")
        else:
            print(f"    ✅ 第 {i} 次请求未触发 ALTCHA")

        # 间隔
        if i < len(test_dois):
            print("    等待 5 秒...")
            await asyncio.sleep(5)

    print("\n浏览器将保持打开 10 秒...")
    await asyncio.sleep(10)
    browser.stop()
    print("\n连续请求测试完成！")


async def main():
    """主测试流程"""
    print("\n[START] 开始测试 nodriver + Sci-Hub\n")

    # 测试 1: 基本访问和 ALTCHA 处理
    await test_scihub_with_nodriver()

    # 测试 2: 连续请求
    user_input = input("\n是否继续测试连续请求？(y/n): ")
    if user_input.lower() == 'y':
        await test_multiple_requests()

    print("\n" + "=" * 60)
    print("所有测试完成！")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
