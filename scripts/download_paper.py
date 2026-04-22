#!/usr/bin/env python3
"""Download paper PDF, extract images from arXiv source, parse with MinerU (optional), and/or extract text.

Supports arXiv ID, direct URL, or local PDF file.
"""

import argparse
import json
import os
import re
import sys
import tarfile
import tempfile
import urllib.request
import urllib.parse

# Add sibling scripts to path for citation_formatter
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _SCRIPTS_DIR)
try:
    from citation_formatter import format_all_styles, fetch_citation_from_s2
except ImportError:
    format_all_styles = None
    fetch_citation_from_s2 = None

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False


def sanitize_filename(name: str, max_len: int = 120) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name[:max_len]


# ─── arXiv download ───────────────────────────────────────────────

def download_from_arxiv(arxiv_id: str, output_dir: str = ".") -> str:
    base_id = arxiv_id.split("v")[0]
    pdf_url = f"https://arxiv.org/pdf/{base_id}.pdf"
    os.makedirs(output_dir, exist_ok=True)

    req = urllib.request.Request(pdf_url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0")

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            pdf_data = resp.read()
    except Exception as e:
        print(json.dumps({"error": f"Failed to download from arXiv: {e}"}), file=sys.stderr)
        return ""

    api_url = f"http://export.arxiv.org/api/query?id_list={base_id}"
    try:
        with urllib.request.urlopen(api_url, timeout=15) as resp:
            xml_data = resp.read().decode()
        import xml.etree.ElementTree as ET
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(xml_data)
        title_el = root.find(".//atom:title", ns)
        if title_el is not None:
            title = " ".join(title_el.text.split())
            filename = sanitize_filename(title) + ".pdf"
        else:
            filename = f"{base_id}.pdf"
    except Exception:
        filename = f"{base_id}.pdf"

    filepath = os.path.join(output_dir, filename)
    with open(filepath, "wb") as f:
        f.write(pdf_data)
    return filepath


# ─── URL download ─────────────────────────────────────────────────

ALLOWED_SCHEMES = ("https://", "http://")


def download_from_url(url: str, output_dir: str = ".") -> str:
    if not url.lower().startswith(ALLOWED_SCHEMES):
        print(json.dumps({"error": f"Invalid URL scheme: {url}"}), file=sys.stderr)
        return ""
    os.makedirs(output_dir, exist_ok=True)
    filename = url.split("/")[-1].split("?")[0]
    if not filename.endswith(".pdf"):
        filename = "paper.pdf"
    filename = sanitize_filename(filename)
    filepath = os.path.join(output_dir, filename)

    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0")

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(filepath, "wb") as f:
                f.write(resp.read())
    except Exception as e:
        print(json.dumps({"error": f"Failed to download from URL: {e}"}), file=sys.stderr)
        return ""

    return filepath


# ─── arXiv source package image extraction ────────────────────────

def extract_images_from_source(arxiv_id: str, output_dir: str = ".") -> list[dict]:
    """Download arXiv e-print tarball and extract figures from pics/figures/fig/images/img directories.

    Priority 1 (highest quality): original source files from arXiv e-print.
    Returns list of {filename, path, source_type, size} dicts.
    """
    base_id = arxiv_id.split("v")[0]
    source_url = f"https://arxiv.org/e-print/{base_id}"

    images = []
    tmpdir = tempfile.mkdtemp()
    tar_path = os.path.join(tmpdir, "source.tar.gz")

    try:
        req = urllib.request.Request(source_url)
        req.add_header("User-Agent", "AcademicResearchSkill/1.0")
        with urllib.request.urlopen(req, timeout=120) as resp:
            with open(tar_path, "wb") as f:
                f.write(resp.read())

        extract_dir = os.path.join(tmpdir, "extracted")
        os.makedirs(extract_dir, exist_ok=True)

        with tarfile.open(tar_path, "r:*") as tar:
            # Security: filter path traversal
            members = []
            for m in tar.getmembers():
                if m.name.startswith("/") or ".." in m.name:
                    continue
                members.append(m)
            tar.extractall(extract_dir, members=members)

        # Search for figure directories
        fig_dirs = ["pics", "figures", "figure", "fig", "images", "image", "img"]
        for root, dirs, files in os.walk(extract_dir):
            base = os.path.basename(root).lower()
            if base in fig_dirs:
                for f in files:
                    if f.lower().endswith((".png", ".jpg", ".jpeg", ".pdf", ".eps", ".svg")):
                        src = os.path.join(root, f)
                        dst_name = f"{base_id}_{base}_{f}"
                        dst = os.path.join(output_dir, "images", dst_name)
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        import shutil
                        shutil.copy2(src, dst)
                        images.append({
                            "filename": dst_name,
                            "path": dst,
                            "source_type": base,
                            "size": os.path.getsize(dst),
                        })

        if not images:
            # Fallback: extract images from PDF
            images = extract_images_from_pdf_fallback(arxiv_id, output_dir)

    except Exception as e:
        print(json.dumps({"error": f"Source extraction failed: {e}, falling back to PDF"}), file=sys.stderr)
        images = extract_images_from_pdf_fallback(arxiv_id, output_dir)
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)

    return images


def extract_images_from_pdf_fallback(arxiv_id: str, output_dir: str) -> list[dict]:
    """Extract embedded images from PDF as fallback."""
    if not HAS_PYMUPDF:
        return []

    base_id = arxiv_id.split("v")[0]
    pdf_url = f"https://arxiv.org/pdf/{base_id}.pdf"

    tmpdir = tempfile.mkdtemp()
    pdf_path = os.path.join(tmpdir, "paper.pdf")
    images = []

    try:
        req = urllib.request.Request(pdf_url)
        req.add_header("User-Agent", "AcademicResearchSkill/1.0")
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(pdf_path, "wb") as f:
                f.write(resp.read())

        doc = fitz.open(pdf_path)
        os.makedirs(os.path.join(output_dir, "images"), exist_ok=True)

        for page_num in range(doc.page_count):
            page = doc[page_num]
            image_list = page.get_images(full=True)
            for img_idx, img in enumerate(image_list):
                xref = img[0]
                base_image = doc.extract_image(xref)
                if not base_image:
                    continue
                # Filter: min 200x200
                if base_image["width"] < 200 or base_image["height"] < 200:
                    continue
                ext = base_image["ext"]
                img_name = f"{base_id}_p{page_num+1}_img{img_idx+1}.{ext}"
                img_path = os.path.join(output_dir, "images", img_name)
                with open(img_path, "wb") as f:
                    f.write(base_image["image"])
                images.append({
                    "filename": img_name,
                    "path": img_path,
                    "source_type": "pdf_fallback",
                    "width": base_image["width"],
                    "height": base_image["height"],
                    "size": len(base_image["image"]),
                })
        doc.close()
    except Exception as e:
        print(json.dumps({"error": f"PDF image extraction failed: {e}"}), file=sys.stderr)
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)

    return images


# ─── MinerU high-quality parsing ──────────────────────────────────

def parse_with_mineru(pdf_path: str, output_dir: str = ".") -> dict | None:
    """Parse PDF with MinerU API for high-quality structured extraction (formulas, tables, figures).

    Requires MINERU_TOKEN environment variable. Returns structured dict or None.
    """
    token = os.environ.get("MINERU_TOKEN", "")
    if not token:
        return None

    mineru_url = "https://mineru.net/api/v1/parse"

    try:
        # Upload PDF
        import mimetypes
        content_type, _ = mimetypes.guess_type(pdf_path)
        if not content_type:
            content_type = "application/pdf"

        with open(pdf_path, "rb") as f:
            pdf_data = f.read()

        boundary = "MinerUFormBoundary"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{os.path.basename(pdf_path)}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode() + pdf_data + f"\r\n--{boundary}--\r\n".encode()

        req = urllib.request.Request(mineru_url, data=body, method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        req.add_header("Authorization", f"Bearer {token}")
        req.add_header("User-Agent", "AcademicResearchSkill/1.0")

        with urllib.request.urlopen(req, timeout=300) as resp:
            result = json.loads(resp.read().decode())

        if result.get("code") == 0 and result.get("data"):
            data = result["data"]
            os.makedirs(os.path.join(output_dir, "mineru"), exist_ok=True)
            output_file = os.path.join(output_dir, "mineru", os.path.splitext(os.path.basename(pdf_path))[0] + ".json")

            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            return {
                "status": "success",
                "output": output_file,
                "pages": data.get("page_count", 0),
                "formulas": data.get("formula_count", 0),
                "tables": data.get("table_count", 0),
                "figures": data.get("figure_count", 0),
            }
        else:
            print(json.dumps({"error": f"MinerU parse failed: {result.get('message', 'unknown')}"}), file=sys.stderr)
            return None

    except Exception as e:
        print(json.dumps({"error": f"MinerU request failed: {e}"}), file=sys.stderr)
        return None


# ─── Text extraction (PyMuPDF) ────────────────────────────────────

def extract_text_from_pdf(pdf_path: str, max_pages: int = 0) -> str:
    if not HAS_PYMUPDF:
        print(json.dumps({"error": "PyMuPDF not installed. Run: pip install pymupdf"}), file=sys.stderr)
        return ""

    doc = fitz.open(pdf_path)
    texts = []
    page_limit = max_pages if max_pages > 0 else doc.page_count

    for i in range(min(page_limit, doc.page_count)):
        page = doc[i]
        text = page.get_text()
        texts.append(f"\n--- Page {i + 1} ---\n{text}")

    doc.close()
    return "\n".join(texts)


# ─── Main ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Download paper PDF, extract images, parse with MinerU")
    parser.add_argument("--arxiv-id", default="", help="arXiv paper ID (e.g., 2401.12345)")
    parser.add_argument("--url", default="", help="Direct PDF URL")
    parser.add_argument("--pdf", default="", help="Local PDF file path")
    parser.add_argument("-o", "--output-dir", default="./papers", help="Output directory")
    parser.add_argument("--extract-text", action="store_true", help="Extract text from PDF")
    parser.add_argument("--extract-images", action="store_true", help="Extract images (arXiv source > PDF fallback)")
    parser.add_argument("--mineru", action="store_true", help="Parse with MinerU (requires MINERU_TOKEN)")
    parser.add_argument("--max-pages", type=int, default=0, help="Max pages to extract (0 = all)")
    parser.add_argument("--output", default="json", choices=["json", "text"], help="Output format")
    parser.add_argument("--fetch-citation", action="store_true", help="Fetch formatted citations (GB/T 7714 + APA + etc.)")
    parser.add_argument("--citation-style", default="gb7714", help="Default citation style for output")
    args = parser.parse_args()

    filepath = ""
    result = {"actions": []}

    if args.arxiv_id:
        filepath = download_from_arxiv(args.arxiv_id, args.output_dir)
        if filepath:
            result["actions"].append({"action": "download", "source": "arxiv", "path": filepath})

        # Extract images from source package if requested
        if args.extract_images:
            images = extract_images_from_source(args.arxiv_id, args.output_dir)
            result["actions"].append({"action": "extract_images", "source": "arxiv", "count": len(images), "images": images})

    elif args.url:
        filepath = download_from_url(args.url, args.output_dir)
        if filepath:
            result["actions"].append({"action": "download", "source": "url", "path": filepath})

    elif args.pdf:
        filepath = args.pdf

    # MinerU parsing
    if args.mineru and filepath and os.path.exists(filepath):
        mineru_result = parse_with_mineru(filepath, args.output_dir)
        result["actions"].append({"action": "mineru", "result": mineru_result})

    # Text extraction
    if args.extract_text and filepath and os.path.exists(filepath):
        text = extract_text_from_pdf(filepath, max_pages=args.max_pages)
        if args.output == "json":
            result["actions"].append({
                "action": "extract_text",
                "path": filepath,
                "text_length": len(text),
                "text_snippet": text[:5000] + ("..." if len(text) > 5000 else ""),
            })
        else:
            print(text)

    # Citation fetching
    if args.fetch_citation:
        paper_id = args.arxiv_id if args.arxiv_id else ""
        doi = ""
        # Try to fetch from Semantic Scholar
        if fetch_citation_from_s2 and (paper_id or doi):
            lookup_id = paper_id
            s2_citations = fetch_citation_from_s2(lookup_id)
            if s2_citations:
                result["citations"] = s2_citations
                result["citations"]["source"] = "s2_api"

        # Fallback: generate from metadata
        if not result.get("citations") and format_all_styles and filepath:
            # Extract metadata from PDF filename
            title = os.path.splitext(os.path.basename(filepath))[0]
            paper_meta = {
                "title": title,
                "authors": ["Unknown"],
                "year": "",
                "arxiv_id": args.arxiv_id or "",
                "doi": doi or "",
                "pdf_url": filepath,
            }
            result["citations"] = format_all_styles(paper_meta)
            result["citations"]["source"] = "generated"

    # Save citations.json alongside PDF
    if result.get("citations") and filepath:
        cite_dir = os.path.dirname(filepath) or "."
        cite_file = os.path.join(cite_dir, "citations.json")
        os.makedirs(cite_dir, exist_ok=True)
        with open(cite_file, "w", encoding="utf-8") as f:
            json.dump(result["citations"], f, indent=2, ensure_ascii=False)

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
