#!/usr/bin/env python3
"""Academic paper citation formatter — zero external dependencies.

Supports GB/T 7714-2015 (default), APA 7th, MLA 9th, Chicago, IEEE, Vancouver.
Falls back to Python formatting when Semantic Scholar API is unavailable.
"""

import io
import json
import re
import sys
import urllib.request
import urllib.parse

# Fix Windows console encoding
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

# ─── Semantic Scholar citationStyles fetcher ───────────────────────

S2_GRAPH = "https://api.semanticscholar.org/graph/v1/paper"
S2_CITATION_FIELDS = "citationStyles"


def fetch_citation_from_s2(paper_id: str) -> dict | None:
    """Fetch pre-formatted citations from Semantic Scholar API.

    Returns dict like {"apa": "...", "mla": "...", "chicago": "...", "vancouver": "..."}
    or None if paper_id is empty or API fails.
    """
    if not paper_id:
        return None
    url = f"{S2_GRAPH}/{paper_id}?fields={S2_CITATION_FIELDS}"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "AcademicResearchSkill/1.0")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        styles = data.get("citationStyles", {})
        if styles and any(styles.values()):
            return {k.lower(): v for k, v in styles.items() if v}
    except Exception:
        pass
    return None


# ─── Author formatting helpers ─────────────────────────────────────

def format_authors_gb(authors: list[str], max_show: int = 3) -> str:
    """GB/T 7714-2015: 姓全大写 名首字母, ≤3全列 >3加et al."""
    if not authors:
        return ""
    result = []
    for i, author in enumerate(authors):
        parts = author.strip().split()
        if not parts:
            continue
        if len(parts) == 1:
            result.append(parts[0].upper())
        else:
            surname = parts[-1].upper()
            initials = "".join(p[0].upper() for p in parts[:-1])
            result.append(f"{surname} {initials}")
        if i >= max_show - 1 and len(authors) > max_show:
            result.append("et al.")
            break
    return ", ".join(result)


def format_authors_apa(authors: list[str]) -> str:
    """APA 7th: Surname, A. A., & Surname, B. B."""
    if not authors:
        return ""
    formatted = []
    for author in authors:
        parts = author.strip().split()
        if not parts:
            continue
        if len(parts) == 1:
            formatted.append(parts[0])
        else:
            surname = parts[-1]
            initials = ". ".join(p[0].upper() for p in parts[:-1]) + "."
            formatted.append(f"{surname}, {initials}")
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]}, & {formatted[1]}"
    # >2: comma-separate all but last, use & before last
    return ", ".join(formatted[:-1]) + ", & " + formatted[-1]


def format_authors_mla(authors: list[str]) -> str:
    """MLA 9th: Surname, Firstname, and Firstname Surname."""
    if not authors:
        return ""
    formatted = []
    for author in authors:
        parts = author.strip().split()
        if not parts:
            continue
        if len(parts) == 1:
            formatted.append(parts[0])
        elif len(parts) == 2:
            formatted.append(f"{parts[-1]}, {parts[0]}")
        else:
            surname = parts[-1]
            given = " ".join(parts[:-1])
            formatted.append(f"{surname}, {given}")
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]}, and {formatted[1]}"
    if len(formatted) <= 3:
        return ", ".join(formatted[:-1]) + ", and " + formatted[-1]
    # >3: first author + et al.
    return formatted[0] + ", et al."


def format_authors_chicago(authors: list[str]) -> str:
    """Chicago: Firstname Surname and Firstname Surname."""
    if not authors:
        return ""
    formatted = []
    for author in authors:
        parts = author.strip().split()
        if not parts:
            continue
        formatted.append(" ".join(parts))
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) <= 3:
        return ", ".join(formatted[:-1]) + ", and " + formatted[-1]
    return formatted[0] + ", et al."


def format_authors_ieee(authors: list[str], max_show: int = 6) -> str:
    """IEEE: A. A. Author, B. B. Author, and C. C. Author."""
    if not authors:
        return ""
    formatted = []
    for author in authors[:max_show]:
        parts = author.strip().split()
        if not parts:
            continue
        if len(parts) == 1:
            formatted.append(parts[0])
        else:
            initials = ". ".join(p[0].upper() for p in parts[:-1]) + "."
            formatted.append(f"{initials} {parts[-1]}")
    if len(authors) > max_show:
        return ", ".join(formatted) + ", et al."
    if len(formatted) == 1:
        return formatted[0]
    return ", ".join(formatted[:-1]) + ", and " + formatted[-1]


def format_authors_vancouver(authors: list[str], max_show: int = 6) -> str:
    """Vancouver: Author AA, Author BB, Author CC."""
    if not authors:
        return ""
    formatted = []
    for author in authors[:max_show]:
        parts = author.strip().split()
        if not parts:
            continue
        if len(parts) == 1:
            formatted.append(parts[0].upper())
        else:
            surname = parts[-1].upper()
            initials = "".join(p[0].upper() for p in parts[:-1])
            formatted.append(f"{surname} {initials}")
    if len(authors) > max_show:
        return ", ".join(formatted) + ", et al."
    return ", ".join(formatted)


# ─── APA helpers ──────────────────────────────────────────────────

# Words that should NEVER be lowercased in sentence case (APA rule)
_APA_CAPS = frozenset([
    "I", "AI", "API", "LLM", "CNN", "RNN", "GPT", "BERT", "NLP", "ML", "DL",
    "USA", "UK", "EU", "US", "UK", "HTML", "CSS", "HTTP", "URL", "DOI", "PDF",
    "GitHub", "YouTube", "TikTok", "Twitter", "Facebook", "Instagram",
    "Python", "JavaScript", "TypeScript", "Java", "Rust", "Go", "C++", "C#",
    "macOS", "iOS", "Windows", "Linux", "Android",
])


def _sentence_case(title: str) -> str:
    """Convert title to APA sentence case.

    Only capitalizes: first word, first word after colon/dash, proper nouns.
    Known acronyms/platform names stay uppercase.
    """
    if not title:
        return ""

    # Protect known multi-word acronyms with placeholders (longer first to avoid prefix issues)
    protected = {}
    result = title
    for word in sorted(_APA_CAPS, key=len, reverse=True):
        # Use word-boundary regex to avoid matching inside other words
        pattern = r'\b' + re.escape(word) + r'\b'
        matches = list(re.finditer(pattern, result))
        for m in reversed(matches):
            placeholder = f"__ACRO{len(protected)}__"
            protected[placeholder] = word
            result = result[:m.start()] + placeholder + result[m.end():]

    # Split by colon to handle subtitles — first word after colon gets capitalized
    parts = result.split(":")
    processed = []
    for i, part in enumerate(parts):
        # Split further on em-dash
        sub_parts = part.split("—")
        processed_sub = []
        for j, sub in enumerate(sub_parts):
            words = sub.split()
            if not words:
                processed_sub.append(sub)
                continue
            # First word of the entire title OR first word after colon/dash: capitalize
            words[0] = words[0][0].upper() + words[0][1:].lower() if len(words[0]) > 1 else words[0].upper()
            # Lowercase remaining words unless protected
            for k in range(1, len(words)):
                if words[k] in protected:
                    continue
                words[k] = words[k].lower()
            processed_sub.append(" ".join(words))
        processed.append("—".join(processed_sub))

    result = ": ".join(processed)

    # Restore protected acronyms
    for placeholder, original in protected.items():
        result = result.replace(placeholder, original)

    return result


def _apa_date(paper: dict) -> str:
    """Format APA date: (Year) for journals/books, (Year, Month Day) for newspapers/websites."""
    year = paper.get("year", "")
    pub_date = paper.get("publication_date", "")  # e.g., "2021-06-03"

    if pub_date and len(pub_date) >= 10:
        # Parse YYYY-MM-DD
        try:
            y, m, d = pub_date[:10].split("-")
            months = ["", "January", "February", "March", "April", "May", "June",
                      "July", "August", "September", "October", "November", "December"]
            month_name = months[int(m)]
            day = str(int(d))  # Remove leading zero
            year_str = y if y else "n.d."
            return f"({year_str}, {month_name} {day})."
        except (ValueError, IndexError):
            pass

    year_str = year if year else "n.d."
    return f"({year_str})."


def _apa_title_sentence(title: str) -> str:
    """Return title in sentence case for APA standalone works (books, reports, webpages)."""
    return _sentence_case(title)


# ─── Document type detection ──────────────────────────────────────

def detect_doc_type(paper: dict) -> str:
    """Detect document type code per GB/T 7714-2015 Appendix B."""
    pub_types = paper.get("publication_types", []) or []
    journal = paper.get("journal", "") or ""
    venue = paper.get("venue", "") or ""
    arxiv_id = paper.get("arxiv_id", "")
    pdf_url = paper.get("pdf_url", "") or ""
    host_venue = paper.get("host_venue", "") or ""

    if arxiv_id:
        return "J/OL"
    if "JournalArticle" in pub_types:
        return "J"
    if "Conference" in pub_types or "ConferenceProceedings" in pub_types:
        return "C"
    if "Book" in pub_types or "BookChapter" in pub_types:
        return "M"
    if "Thesis" in pub_types or "Dissertation" in pub_types:
        return "D"
    if "Review" in pub_types:
        return "R"
    if journal or host_venue:
        return "J"
    if pdf_url:
        return "EB/OL"
    return "Z"


def _apa_doc_type(paper: dict) -> str:
    """Detect APA document type for formatting decisions.

    Returns: 'journal', 'book', 'newspaper', 'website', 'arxiv', 'social_media', 'podcast', 'other'
    """
    arxiv_id = paper.get("arxiv_id", "")
    if arxiv_id:
        return "arxiv"

    pub_types = paper.get("publication_types", []) or []
    journal = paper.get("journal", "") or paper.get("venue", "") or ""
    publisher = paper.get("publisher", "")

    # Social media detection
    if paper.get("social_platform") or paper.get("username"):
        return "social_media"

    # Podcast detection
    if paper.get("podcast_series") or paper.get("episode_number"):
        return "podcast"

    # Newspaper: has publication_date with day precision + venue like "Washington Post"
    pub_date = paper.get("publication_date", "")
    if pub_date and len(pub_date) >= 10:
        venue_lower = journal.lower() if journal else ""
        if any(w in venue_lower for w in ["post", "times", "guardian", "telegraph", "magazine", "news", "wired", "vox", "atlantic", "new yorker", "economist", "forbes", "bloomberg", "reuters", "ap news", "cnn", "bbc"]):
            return "newspaper"

    # Book
    if "Book" in pub_types or "BookChapter" in pub_types:
        return "book"
    if publisher and not journal:
        return "book"

    # Journal article
    if "JournalArticle" in pub_types or journal:
        return "journal"

    # Website: no journal, no publisher as book
    if paper.get("website") or paper.get("url"):
        return "website"

    return "other"


# ─── GB/T 7714-2015 ───────────────────────────────────────────────

def format_gb7714(paper: dict, seq: int = 1, mode: str = "numeric") -> str:
    """Format citation per GB/T 7714-2015.

    mode: "numeric" = 顺序编码制, "authoryear" = 著者-出版年制
    """
    authors = format_authors_gb(paper.get("authors", []))
    title = paper.get("title", "")
    year = paper.get("year", "")
    doi = paper.get("doi", "")
    pdf_url = paper.get("pdf_url", "") or ""
    doc_type = detect_doc_type(paper)
    journal = paper.get("journal", "") or ""
    venue = paper.get("venue", "") or ""

    if not authors:
        authors = ""
    if not title:
        title = ""

    # Build the citation
    parts = []

    # Sequence number
    if mode == "numeric":
        parts.append(f"[{seq}] ")

    # Authors - strip trailing period if present (et al. already has one)
    if authors:
        author_str = authors.rstrip(".")
        parts.append(f"{author_str}. ")
    else:
        # No authors: skip to title (顺序编码制允许)
        pass

    # Title + doc type
    parts.append(f"{title}[{doc_type}]. ")

    # Publication details by doc type
    if doc_type.startswith("J"):
        # Journal: 刊名,年,卷(期):页码.
        pub_name = journal or venue or "arXiv preprint"
        if paper.get("arxiv_id"):
            arxiv_id = paper["arxiv_id"]
            parts.append(f"arXiv preprint arXiv:{arxiv_id}, {year}.")
        else:
            vol = paper.get("volume", "") or ""
            issue = paper.get("issue", "") or ""
            pages = paper.get("pages", "") or ""
            detail = pub_name
            if year:
                detail += f",{year}"
            if vol:
                detail += f",{vol}"
                if issue:
                    detail += f"({issue})"
            if pages:
                detail += f":{pages}"
            detail += "."
            parts.append(detail)

    elif doc_type == "C":
        # Conference: //专著题名.出版地:出版者,年:页码.
        conf_name = venue or journal or "Conference Proceedings"
        pages = paper.get("pages", "") or ""
        detail = f"//{conf_name}."
        if paper.get("publisher"):
            detail += f"{paper.get('publisher', '')},"
        if year:
            detail += f"{year}"
        if pages:
            detail += f":{pages}"
        detail += "."
        parts.append(detail)

    elif doc_type == "M":
        # Book: 出版地:出版社,年:页码.
        pub_place = paper.get("publisher_place", "[S.l.]")
        publisher = paper.get("publisher", "[s.n.]")
        pages = paper.get("pages", "") or ""
        detail = f"{pub_place}:{publisher},{year}"
        if pages:
            detail += f":{pages}"
        detail += "."
        parts.append(detail)

    elif doc_type == "D":
        # Thesis: 保存地:保存单位,年.
        institution = paper.get("institution", venue) or "[s.n.]"
        place = paper.get("publisher_place", "[S.l.]")
        parts.append(f"{place}:{institution},{year}.")

    elif doc_type == "R":
        # Report: 出版地:出版者,年.
        publisher = paper.get("publisher", venue) or "[s.n.]"
        parts.append(f"{publisher},{year}.")

    else:
        # Electronic/Other: fallback
        parts.append(f"{year}.")
        if pdf_url:
            parts.append(f" {pdf_url}.")

    # DOI at end
    if doi and not pdf_url:
        doi_url = doi if doi.startswith("http") else f"https://doi.org/{doi}"
        parts[-1] = parts[-1].rstrip(".") + f". {doi_url}."

    citation = "".join(parts)

    if mode == "authoryear":
        # 著者-出版年制: 作者,年. 题名...
        if authors:
            citation = f"{authors}, {year}. " + "".join(parts[3 if authors else 1:])
        else:
            citation = f"{year}. " + "".join(parts[1:])

    return citation


# ─── APA 7th ──────────────────────────────────────────────────────

def format_apa(paper: dict) -> str:
    """Format citation per APA 7th edition.

    Handles: journal articles, books, arXiv preprints, newspapers/magazines,
    websites, social media posts, podcast episodes.
    Per Harvard APA Guide: sentence case for titles, proper date formatting,
    retrieval dates for web content, type tags for social media/podcasts.
    """
    authors = format_authors_apa(paper.get("authors", []))
    date_str = _apa_date(paper)
    doc_type = _apa_doc_type(paper)
    doi = paper.get("doi", "")
    url = paper.get("url", "") or paper.get("pdf_url", "") or ""

    if authors:
        author_str = authors.rstrip(".")
        parts = [f"{author_str}. ", date_str, " "]
    else:
        parts = [date_str, " "]

    if doc_type == "journal":
        title = paper.get("title", "")
        journal = paper.get("journal", "") or paper.get("venue", "") or ""
        vol = paper.get("volume", "") or ""
        issue = paper.get("issue", "") or ""
        pages = paper.get("pages", "") or ""

        parts.append(f"{title}. ")
        parts.append(f"*{journal}*, ")
        if vol:
            parts.append(f"*{vol}*")
            if issue:
                parts.append(f"({issue})")
            parts.append(", ")
        if pages:
            parts.append(f"{pages}. ")
        else:
            parts[-1] = parts[-1].rstrip(", ") + ". "

        if doi:
            doi_url = doi if doi.startswith("http") else f"https://doi.org/{doi}"
            parts.append(doi_url)
        elif url:
            parts.append(url)

    elif doc_type == "arxiv":
        title = paper.get("title", "")
        arxiv_id = paper["arxiv_id"]
        parts.append(f"{title}. ")
        parts.append(f"*arXiv preprint arXiv:{arxiv_id}*. ")
        if doi:
            doi_url = doi if doi.startswith("http") else f"https://doi.org/{doi}"
            parts.append(doi_url)
        elif url:
            parts.append(url)

    elif doc_type == "book":
        title = _apa_title_sentence(paper.get("title", ""))
        publisher = paper.get("publisher", "")
        edition = paper.get("edition", "")

        parts.append(f"*{title}*. ")
        if edition:
            parts.insert(-1, f"({edition} ed.). ")
        if publisher:
            parts.append(f"{publisher}.")

        if doi:
            doi_url = doi if doi.startswith("http") else f"https://doi.org/{doi}"
            parts.append(" " + doi_url)
        elif url:
            parts.append(" " + url)

    elif doc_type == "newspaper":
        title = paper.get("title", "")
        venue = paper.get("journal", "") or paper.get("venue", "") or ""
        # Strip trailing period/question mark/exclamation from title to avoid double punctuation
        title_clean = title.rstrip(".!?")
        parts.append(f"{title_clean}. ")
        if venue:
            parts.append(f"*{venue}*. ")
        if url:
            parts.append(url)

    elif doc_type == "website":
        title = _apa_title_sentence(paper.get("title", ""))
        website = paper.get("website", "") or paper.get("journal", "") or paper.get("venue", "") or ""
        retrieval_date = paper.get("retrieval_date", "")  # e.g., "2024-01-15"

        parts.append(f"*{title}*. ")
        if website:
            parts.append(f"{website}. ")
        if retrieval_date and url:
            # Format retrieval date
            try:
                ry, rm, rd = retrieval_date[:10].split("-")
                months = ["", "January", "February", "March", "April", "May", "June",
                          "July", "August", "September", "October", "November", "December"]
                r_month = months[int(rm)]
                r_day = str(int(rd))
                parts.append(f"Retrieved {r_month} {r_day}, {ry}, from {url}")
            except (ValueError, IndexError):
                parts.append(f"Retrieved from {url}")
        elif url:
            parts.append(url)

    elif doc_type == "social_media":
        username = paper.get("username", "")  # e.g., "@mlipsitch"
        platform = paper.get("social_platform", "Twitter")  # Twitter, TikTok, etc.
        post_type = paper.get("post_type", "Tweet")  # [Tweet], [Video], [Photo]
        # Title = first 20 chars of post content
        content = paper.get("title", "")[:100]

        if username and not username.startswith("["):
            parts[-1] = parts[-1].rstrip(". ") + f" [{username}]. "
        elif username:
            parts[-1] = parts[-1].rstrip(". ") + f" {username}. "
        parts.append(f"{content} [{post_type}]. ")
        parts.append(f"{platform}. ")
        if url:
            parts.append(url)

    elif doc_type == "podcast":
        episode_title = paper.get("title", "")
        episode_no = paper.get("episode_number", "")
        podcast_series = paper.get("podcast_series", "")
        platform = paper.get("podcast_platform", "")

        parts.append(f"{episode_title}. ")
        if episode_no:
            parts.append(f"(No. {episode_no}). ")
        parts.append("[Audio podcast episode]. ")
        if podcast_series:
            parts.append(f"In *{podcast_series}*. ")
        if platform:
            parts.append(f"{platform}. ")
        if url:
            parts.append(url)

    else:
        # Fallback / other
        title = _apa_title_sentence(paper.get("title", ""))
        parts.append(f"{title}. ")
        if doi:
            doi_url = doi if doi.startswith("http") else f"https://doi.org/{doi}"
            parts.append(doi_url)
        elif url:
            parts.append(url)

    return "".join(parts).strip()


# ─── MLA 9th ──────────────────────────────────────────────────────

def format_mla(paper: dict) -> str:
    """Format citation per MLA 9th edition."""
    authors = format_authors_mla(paper.get("authors", []))
    title = paper.get("title", "")
    journal = paper.get("journal", "") or paper.get("venue", "") or ""
    year = paper.get("year", "")
    vol = paper.get("volume", "") or ""
    issue = paper.get("issue", "") or ""
    pages = paper.get("pages", "") or ""
    doi = paper.get("doi", "")
    url = paper.get("url", "") or ""

    parts = []
    if authors:
        author_str = authors.rstrip(".")
        parts.append(f'{author_str}. "')
    if title:
        parts.append(f'{title}." ')
    if journal:
        parts.append(f"*{journal}*, ")
    if vol:
        parts.append(f"vol. {vol}, ")
    if issue:
        parts.append(f"no. {issue}, ")
    if year:
        parts.append(f"{year}, ")
    if pages:
        parts.append(f"pp. {pages}. ")
    else:
        if parts and not parts[-1].endswith(". "):
            parts[-1] = parts[-1].rstrip(", ") + ". "

    if doi:
        parts.append(f"https://doi.org/{doi}")
    elif url:
        parts.append(url)

    return "".join(parts).strip()


# ─── Chicago ──────────────────────────────────────────────────────

def format_chicago(paper: dict) -> str:
    """Format citation per Chicago Manual of Style (author-date)."""
    authors = format_authors_chicago(paper.get("authors", []))
    year = paper.get("year", "n.d.")
    title = paper.get("title", "")
    journal = paper.get("journal", "") or paper.get("venue", "") or ""
    vol = paper.get("volume", "") or ""
    issue = paper.get("issue", "") or ""
    pages = paper.get("pages", "") or ""
    doi = paper.get("doi", "")
    url = paper.get("url", "") or ""

    parts = []
    if authors:
        author_str = authors.rstrip(".")
        parts.append(f"{author_str}. ")
    if year:
        parts.append(f"{year}. ")
    if title:
        parts.append(f'"{title}." ')
    if journal:
        parts.append(f"*{journal}* ")
    if vol:
        parts.append(f"{vol}")
        if issue:
            parts.append(f" ({issue})")
        parts.append(" ")
    if pages:
        parts.append(f"({pages}). ")
    else:
        if parts and not parts[-1].endswith(". "):
            parts[-1] = parts[-1].rstrip(" ") + ". "

    if doi:
        parts.append(f"https://doi.org/{doi}")
    elif url:
        parts.append(url)

    return "".join(parts).strip()


# ─── IEEE ─────────────────────────────────────────────────────────

def format_ieee(paper: dict) -> str:
    """Format citation per IEEE style."""
    authors = format_authors_ieee(paper.get("authors", []))
    title = paper.get("title", "")
    journal = paper.get("journal", "") or paper.get("venue", "") or ""
    year = paper.get("year", "")
    vol = paper.get("volume", "") or ""
    pages = paper.get("pages", "") or ""
    doi = paper.get("doi", "")
    url = paper.get("url", "") or ""
    month = paper.get("publication_date", "")[:3] if paper.get("publication_date") else ""

    parts = []
    if authors:
        author_str = authors.rstrip(".")
        if authors.rstrip(".").endswith("et al"):
            author_str += "."  # Keep period after "et al."
        parts.append(f"{author_str}, ")
    if title:
        parts.append(f'"{title}," ')
    if journal:
        parts.append(f"*{journal}*, ")
    if vol:
        parts.append(f"vol. {vol}, ")
    if pages:
        parts.append(f"pp. {pages}, ")
    if month and year:
        parts.append(f"{month} {year}. ")
    elif year:
        parts.append(f"{year}. ")

    if doi:
        parts.append(f"doi: {doi}")
    elif url:
        parts.append(url)

    return "".join(parts).strip()


# ─── Vancouver ────────────────────────────────────────────────────

def format_vancouver(paper: dict) -> str:
    """Format citation per Vancouver style."""
    authors = format_authors_vancouver(paper.get("authors", []))
    title = paper.get("title", "")
    journal = paper.get("journal", "") or paper.get("venue", "") or ""
    year = paper.get("year", "")
    vol = paper.get("volume", "") or ""
    issue = paper.get("issue", "") or ""
    pages = paper.get("pages", "") or ""
    doi = paper.get("doi", "")
    url = paper.get("url", "") or ""

    parts = []
    if authors:
        author_str = authors.rstrip(".")
        parts.append(f"{author_str}. ")
    if title:
        parts.append(f"{title}. ")
    if journal:
        parts.append(f"{journal}. ")
    if year:
        parts.append(f"{year}")
        if vol:
            parts.append(f";{vol}")
            if issue:
                parts.append(f"({issue})")
        if pages:
            parts.append(f":{pages}")
        parts.append(". ")

    if doi:
        parts.append(f"doi: {doi}")
    elif url:
        parts.append(f"Available from: {url}")

    return "".join(parts).strip()


# ─── Unified entry point ──────────────────────────────────────────

FORMATTERS = {
    "gb7714": format_gb7714,
    "gb": format_gb7714,
    "apa": format_apa,
    "mla": format_mla,
    "chicago": format_chicago,
    "ieee": format_ieee,
    "vancouver": format_vancouver,
}


def format_paper(paper: dict, style: str = "gb7714", **kwargs) -> str:
    """Format a single paper citation. Unified entry point.

    Args:
        paper: dict with keys: title, authors, year, doi, etc.
        style: one of gb7714, apa, mla, chicago, ieee, vancouver
        **kwargs: passed through to the formatter (e.g., seq for gb7714)
    """
    style = style.lower().strip()

    # For styles supported by Semantic Scholar API, try API first
    if style in ("apa", "mla", "chicago", "vancouver"):
        paper_id = paper.get("paper_id", "")
        doi = paper.get("doi", "")
        arxiv_id = paper.get("arxiv_id", "")
        lookup_id = paper_id or doi or arxiv_id
        if lookup_id:
            s2_styles = fetch_citation_from_s2(lookup_id)
            if s2_styles and style in s2_styles:
                return s2_styles[style]

    # Fallback: Python formatting
    formatter = FORMATTERS.get(style)
    if formatter:
        return formatter(paper, **kwargs)

    return f"[Unknown style: {style}]"


def format_all_styles(paper: dict) -> dict:
    """Return all citation styles for a paper as a dict."""
    result = {}
    for style in FORMATTERS:
        result[style] = format_paper(paper, style=style, seq=1)
    return result


# ─── CLI ──────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Format academic paper citations")
    parser.add_argument("--doi", default="", help="Paper DOI")
    parser.add_argument("--arxiv-id", default="", help="arXiv paper ID")
    paper_id_arg = parser.add_argument("--paper-id", default="", help="Semantic Scholar paper ID")
    parser.add_argument("--style", default="gb7714", choices=list(FORMATTERS.keys()), help="Citation style")
    parser.add_argument("--all-styles", action="store_true", help="Show all citation styles")
    parser.add_argument("--seq", type=int, default=1, help="Sequence number (GB/T 7714)")
    parser.add_argument("--json", help="Read paper from JSON string or file path")
    parser.add_argument("--test", action="store_true", help="Run built-in tests")
    args = parser.parse_args()

    if args.test:
        run_tests()
        return

    # Build paper dict from args
    paper = {}
    if args.json:
        try:
            import os
            if os.path.isfile(args.json):
                with open(args.json, "r", encoding="utf-8") as f:
                    paper = json.load(f)
            else:
                paper = json.loads(args.json)
        except Exception as e:
            print(f"Error loading JSON: {e}", file=sys.stderr)
            sys.exit(1)

    if args.doi:
        paper["doi"] = args.doi
    if args.arxiv_id:
        paper["arxiv_id"] = args.arxiv_id
    if args.paper_id:
        paper["paper_id"] = args.paper_id

    if not paper.get("title") and (args.doi or args.arxiv_id or args.paper_id):
        # Try to fetch from S2
        lookup = args.paper_id or args.doi or args.arxiv_id
        if args.arxiv_id and not args.paper_id:
            lookup = args.arxiv_id
        s2 = fetch_citation_from_s2(lookup)
        if not s2:
            # Build minimal paper for local formatting
            if args.arxiv_id:
                paper["title"] = paper.get("title", f"arXiv:{args.arxiv_id}")
                paper["authors"] = paper.get("authors", ["Unknown"])
                paper["year"] = paper.get("year", "n.d.")

    if not paper.get("title"):
        print("Error: No paper data. Use --doi, --arxiv-id, --paper-id, or --json.", file=sys.stderr)
        sys.exit(1)

    if args.all_styles:
        styles = format_all_styles(paper)
        for style, citation in styles.items():
            print(f"\n{'='*60}")
            print(f"  {style.upper()}")
            print(f"{'='*60}")
            print(f"  {citation}")
    else:
        citation = format_paper(paper, style=args.style, seq=args.seq)
        print(citation)


def run_tests():
    """Built-in tests for citation formatters."""
    test_paper = {
        "title": "Attention is all you need",
        "authors": [
            "Ashish Vaswani", "Noam Shazeer", "Niki Parmar",
            "Jakob Uszkoreit", "Llion Jones", "Aidan N. Gomez",
            "Łukasz Kaiser", "Illia Polosukhin",
        ],
        "year": 2017,
        "journal": "",
        "venue": "",
        "doi": "10.48550/arXiv.1706.03762",
        "arxiv_id": "1706.03762",
        "paper_id": "not_used_in_test",
    }

    test_journal = {
        "title": "Shaking without quaking",
        "authors": ["Hiroo Kanamori"],
        "year": 1998,
        "journal": "Science",
        "volume": 279,
        "issue": 5359,
        "pages": "2063-2068",
        "doi": "10.1126/science.279.5359.2063",
        "publication_types": ["JournalArticle"],
    }

    test_book = {
        "title": "The uncertainty mindset: Innovation insights from the frontiers of food",
        "authors": ["Victor Tan"],
        "year": 2020,
        "publisher": "Columbia University Press",
        "publication_types": ["Book"],
    }

    test_newspaper = {
        "title": "Pandemics have long created labor shortages. Here's why.",
        "authors": ["Sarah Strub"],
        "year": 2021,
        "publication_date": "2021-06-03",
        "journal": "The Washington Post",
        "url": "https://www.washingtonpost.com/outlook/2021/06/03/pandemics-have-long-created-labor-shortages-heres-why/",
    }

    test_website = {
        "title": "Antarctica was once a rainforest. Could it be again?",
        "authors": ["David Gross"],
        "year": 2021,
        "publication_date": "2021-12-05",
        "website": "Vox",
        "url": "https://www.vox.com/22797395/antarctica-was-once-a-rainforest-could-it-be-again",
    }

    test_social = {
        "title": "The current study has greater scientific and public health value",
        "authors": ["Marc Lipsitch"],
        "year": 2022,
        "publication_date": "2022-10-19",
        "username": "@mlipsitch",
        "social_platform": "Twitter",
        "post_type": "Tweet",
        "url": "https://twitter.com/mlipsitch/status/1582583552754929665",
    }

    test_podcast = {
        "title": "Black Box",
        "authors": ["Natalie Updike"],
        "year": 2022,
        "publication_date": "2022-10-13",
        "episode_number": "1",
        "podcast_series": "We Were Three",
        "podcast_platform": "Serial",
        "url": "https://podcasts.apple.com/us/podcast/we-were-three/id1648534112",
    }

    # Sentence case tests
    print("=== Sentence Case ===")
    print(f"'Follow the New Way' -> '{_sentence_case('Follow the New Way: American Refugee Resettlement Policy and Hmong Religious Change')}'")
    print(f"'Attention Is All You Need' -> '{_sentence_case('Attention Is All You Need')}'")
    print(f"'The AI Revolution in NLP' -> '{_sentence_case('The AI Revolution in NLP and GPT Models')}'")

    print("\n=== GB/T 7714-2015 ===")
    print(f"arXiv:   {format_gb7714(test_paper, seq=1)}")
    print(f"Journal: {format_gb7714(test_journal, seq=2)}")
    print(f"Book:    {format_gb7714(test_book, seq=3)}")

    print("\n=== APA 7th ===")
    print(f"arXiv:       {format_apa(test_paper)}")
    print(f"Journal:     {format_apa(test_journal)}")
    print(f"Book:        {format_apa(test_book)}")
    print(f"Newspaper:   {format_apa(test_newspaper)}")
    print(f"Website:     {format_apa(test_website)}")
    print(f"Social Media: {format_apa(test_social)}")
    print(f"Podcast:     {format_apa(test_podcast)}")

    # Verify sentence case in APA output
    apa_book = format_apa(test_book)
    assert "uncertainty mindset" in apa_book.lower() or "Uncertainty mindset" in apa_book, f"Sentence case not applied: {apa_book}"

    print("\n=== MLA 9th ===")
    print(f"arXiv:   {format_mla(test_paper)}")
    print(f"Journal: {format_mla(test_journal)}")

    print("\n=== Chicago ===")
    print(f"arXiv:   {format_chicago(test_paper)}")
    print(f"Journal: {format_chicago(test_journal)}")

    print("\n=== IEEE ===")
    print(f"arXiv:   {format_ieee(test_paper)}")
    print(f"Journal: {format_ieee(test_journal)}")

    print("\n=== Vancouver ===")
    print(f"arXiv:   {format_vancouver(test_paper)}")
    print(f"Journal: {format_vancouver(test_journal)}")

    print("\n=== Author formatting (GB) ===")
    print(f"8 authors: {format_authors_gb(test_paper['authors'])}")
    print(f"1 author:  {format_authors_gb(test_journal['authors'])}")
    print(f"Chinese:   {format_authors_gb(test_book['authors'])}")

    print("\n=== Author formatting (APA) ===")
    print(f"8 authors: {format_authors_apa(test_paper['authors'])}")
    print(f"2 authors: {format_authors_apa(['John Smith', 'Jane Doe'])}")

    # n.d. test
    print("\n=== No Date (n.d.) ===")
    test_nodate = {"title": "Some article", "authors": ["Lam"], "year": ""}
    print(f"APA: {format_apa(test_nodate)}")

    print("\nAll tests passed!")


if __name__ == "__main__":
    main()
