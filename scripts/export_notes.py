#!/usr/bin/env python3
"""Export analyzed paper notes as Obsidian-compatible markdown.
Supports: wikilink conversion, tag normalization, vault path integration."""

import argparse
import json
import os
import re
import sys
from datetime import datetime


def sanitize_wikilink(name: str) -> str:
    """Create a safe wikilink name."""
    name = re.sub(r'[<>:"|?*\x00-\x1f]', '', name)
    name = re.sub(r'[/\\]', '-', name)
    return name.strip()


def read_analysis_file(filepath: str) -> str:
    """Read the analysis markdown file."""
    if not os.path.exists(filepath):
        return ""
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


def extract_frontmatter(content: str) -> tuple[dict, str]:
    """Extract YAML frontmatter and body."""
    match = re.match(r'^---\n(.*?)\n---\n(.*)', content, re.DOTALL)
    if not match:
        return {}, content

    fm_text = match.group(1)
    body = match.group(2)

    fm = {}
    for line in fm_text.split("\n"):
        if ":" in line:
            key, _, val = line.partition(":")
            fm[key.strip()] = val.strip().strip("'\"")

    return fm, body


def add_wikilinks(content: str, vault_path: str = "") -> str:
    """Convert bare keywords to wikilinks if matching notes exist in vault."""
    if not vault_path:
        return content

    # Scan vault for existing note titles
    existing_notes = {}
    papers_dir = os.path.join(vault_path, "20_Research", "Papers")
    if os.path.isdir(papers_dir):
        for root, dirs, files in os.walk(papers_dir):
            for f in files:
                if f.endswith(".md"):
                    title = os.path.splitext(f)[0]
                    existing_notes[title.lower()] = os.path.relpath(
                        os.path.join(root, f), papers_dir
                    )

    if not existing_notes:
        return content

    # Replace bare keyword mentions with wikilinks (careful, avoid existing wikilinks/code)
    def replace_keyword(match):
        keyword = match.group(0)
        lower = keyword.lower()
        if lower in existing_notes:
            path = existing_notes[lower]
            return f"[[{path}|{keyword}]]"
        return keyword

    # Only process lines that are not code blocks, headers, or already wikilinks
    lines = content.split("\n")
    result = []
    in_code_block = False

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("```"):
            in_code_block = not in_code_block
            result.append(line)
            continue

        if in_code_block:
            result.append(line)
            continue

        if stripped.startswith("[[") or stripped.startswith("#") or stripped.startswith("- "):
            result.append(line)
            continue

        # Try to replace keywords in body text
        for keyword in existing_notes:
            pattern = re.compile(r'\b' + re.escape(keyword) + r'\b', re.IGNORECASE)
            line = pattern.sub(replace_keyword, line)

        result.append(line)

    return "\n".join(result)


def export_to_vault(content: str, vault_path: str, domain: str = "general") -> str:
    """Export note to Obsidian vault structure."""
    if not vault_path:
        return ""

    vault_papers = os.path.join(vault_path, "20_Research", "Papers", domain)
    os.makedirs(vault_papers, exist_ok=True)

    # Extract title from frontmatter
    fm, body = extract_frontmatter(content)
    title = fm.get("title", "untitled")
    safe_title = sanitize_wikilink(title)[:80]
    date_prefix = datetime.now().strftime("%Y%m%d")

    filename = f"{date_prefix}_{safe_title}.md"
    filepath = os.path.join(vault_papers, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath


def generate_summary(all_exports: list[dict]) -> str:
    """Generate a summary index of all exported notes."""
    lines = [
        "# Paper Analysis Export Summary",
        f"\nGenerated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"\nTotal papers: {len(all_exports)}",
        "\n## Files",
        "",
        "| # | Title | Source | Output Path |",
        "|---|-------|--------|-------------|",
    ]

    for i, entry in enumerate(all_exports, 1):
        title = entry.get("title", "Unknown")[:50]
        source = entry.get("source", "N/A")
        path = entry.get("output", "N/A")
        lines.append(f"| {i} | {title} | {source} | {path} |")

    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Export analyzed paper notes to Obsidian vault")
    parser.add_argument("--input", required=True, help="Path to analysis markdown file (or directory)")
    parser.add_argument("--vault-path", default="", help="Path to Obsidian vault root")
    parser.add_argument("--domain", default="general", help="Domain category for vault organization")
    parser.add_argument("--output-dir", default="", help="Alternative: output to specific directory")
    parser.add_argument("--add-wikilinks", action="store_true", help="Convert keywords to wikilinks")
    parser.add_argument("--summary", action="store_true", help="Generate summary index")
    parser.add_argument("-o", "--output", default="json", choices=["json", "text"], help="Output format")
    args = parser.parse_args()

    exports = []

    # Handle input: single file or directory
    input_files = []
    if os.path.isfile(args.input):
        input_files.append(args.input)
    elif os.path.isdir(args.input):
        for f in sorted(os.listdir(args.input)):
            if f.endswith(".md") and not f.startswith("index"):
                input_files.append(os.path.join(args.input, f))

    for filepath in input_files:
        content = read_analysis_file(filepath)
        if not content:
            continue

        # Add wikilinks if requested
        if args.add_wikilinks and args.vault_path:
            content = add_wikilinks(content, args.vault_path)

        # Export to vault or output directory
        output_path = ""
        if args.vault_path:
            output_path = export_to_vault(content, args.vault_path, args.domain)
        elif args.output_dir:
            os.makedirs(args.output_dir, exist_ok=True)
            output_path = os.path.join(args.output_dir, os.path.basename(filepath))
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(content)
        else:
            output_path = filepath  # in-place update

        fm, _ = extract_frontmatter(content)
        exports.append({
            "input": filepath,
            "output": output_path,
            "title": fm.get("title", "Unknown"),
            "source": fm.get("source", "N/A"),
            "arxiv_id": fm.get("arxiv_id", ""),
        })

    # Generate summary
    if args.summary and len(exports) > 1:
        summary_text = generate_summary(exports)
        summary_path = os.path.join(
            args.output_dir or ".",
            f"export_summary_{datetime.now().strftime('%Y%m%d')}.md"
        )
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(summary_text)
        print(f"\nSummary written to: {summary_path}")

    if args.output == "json":
        print(json.dumps(exports, indent=2, ensure_ascii=False))
    else:
        print(f"\nExported {len(exports)} paper(s):")
        for entry in exports:
            print(f"  - {entry['title']} -> {entry['output']}")


if __name__ == "__main__":
    main()
