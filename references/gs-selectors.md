# Google Scholar DOM Selectors Reference

All selectors are hardcoded for reliability. Last verified: 2026-04.

## Page Structure

| Element | Selector | Purpose |
|---------|----------|---------|
| Results container | `#gs_res_ccl` | Main results wrapper |
| Individual result | `.gs_r.gs_or.gs_scl` | Each paper result card |
| Total results text | `#gs_ab_md` | "About X results" text |
| Next page button | `#gs_next` | Pagination |
| CAPTCHA indicator | `#gs_captcha_ccl` | Anti-bot challenge |

## Per-Result Selectors

| Field | Selector | Extraction |
|-------|----------|------------|
| Title text | `.gs_rt a` | `.textContent.trim()` |
| Title link | `.gs_rt a` | `.href` |
| Metadata | `.gs_a` | `.textContent` → split by ` - ` |
| Authors | `.gs_a` | `parts[0]` after split |
| Journal/Year | `.gs_a` | `parts[1]` after split |
| Snippet | `.gs_rs` | `.textContent.trim().substring(0, 200)` |
| Citations link | `.gs_fl a[href*="cites"]` | `.href`, extract number via `/\d+/` |
| Related articles | `.gs_fl a[href*="related"]` | `.href` |
| Versions | `.gs_fl a[href*="cluster"]` | `.href`, count via `/\d+/` |
| Full-text PDF | `.gs_ggs a` or `.gs_or_ggsm a` | `.href` |
| Cluster ID | result element | `getAttribute('data-cid')` |

## URL Parameters

| Param | Values | Purpose |
|-------|--------|---------|
| `q` | URL-encoded keywords | Search query |
| `hl` | `en`, `zh-CN`, etc. | Interface language |
| `num` | 1-20 | Results per page |
| `start` | 0, 10, 20... | Pagination offset |
| `as_ylo` | YYYY | Year from |
| `as_yhi` | YYYY | Year to |
| `as_sdt` | `0,5` | Include patents/citations |

## CAPTCHA Indicators

- `#gs_captcha_ccl` element exists
- Body contains "unusual traffic"
- Body contains "solve a CAPTCHA"

## Rate Limits

- Max 1 request per 5 seconds (normal)
- After CAPTCHA: 1 request per 10 seconds
- Max ~100 requests per session before likely CAPTCHA
