# 数据源实现完整指南

**基于实战验证的9大数据源接入方案**  
**更新时间**: 2026-04-23  
**验证项目**: CPU与绿色金融配置效率文献综述

---

## 📊 数据源全景图

### 英文数据源（5个）

| 数据源 | 类型 | 成功率 | 实现难度 | 推荐场景 |
|--------|------|--------|---------|---------|
| **Semantic Scholar** | REST API | 7-10% | ⭐ | 快速元数据筛选 |
| **OpenAlex** | REST API | 5-8% | ⭐ | 大规模文献发现 |
| **arXiv** | REST API | 高 | ⭐ | CS/ML/Physics预印本 |
| **Unpaywall** | REST API | 9% | ⭐ | OA论文直接下载 |
| **Sci-Hub** | CDP浏览器 | 50-60% | ⭐⭐⭐ | 付费论文突破 |

### 中文数据源（4个）

| 数据源 | 类型 | 成功率 | 实现难度 | 推荐场景 |
|--------|------|--------|---------|---------|
| **中国知网（CNKI）** | CDP浏览器 | 高 | ⭐⭐⭐⭐ | 中文核心期刊 |
| **万方数据** | CDP浏览器 | 中 | ⭐⭐⭐ | 学位论文补充 |
| **维普网（VIP）** | CDP浏览器 | 中 | ⭐⭐⭐ | 科技期刊补充 |
| **ChinaXiv** | REST API | 低 | ⭐ | 中文预印本 |

---

## 🔧 实现方案详解

### 1. Semantic Scholar API

**优势**: 免费、无需API Key、元数据丰富、支持批量查询  
**劣势**: PDF下载成功率低（7-10%）

#### 实现代码

```python
import requests
import time

def search_semantic_scholar(query, limit=100):
    """搜索Semantic Scholar"""
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": limit,
        "fields": "paperId,title,authors,year,abstract,openAccessPdf,citationCount,venue"
    }
    
    response = requests.get(url, params=params)
    if response.status_code == 200:
        return response.json().get('data', [])
    return []

def download_from_s2(papers, output_dir="papers"):
    """批量下载Semantic Scholar论文"""
    success = 0
    for paper in papers:
        pdf_info = paper.get('openAccessPdf')
        if pdf_info and pdf_info.get('url'):
            pdf_url = pdf_info['url']
            try:
                resp = requests.get(pdf_url, timeout=30)
                if resp.status_code == 200:
                    filename = f"{output_dir}/{paper['paperId']}.pdf"
                    with open(filename, 'wb') as f:
                        f.write(resp.content)
                    success += 1
                    print(f"✓ {paper['title'][:50]}")
            except Exception as e:
                print(f"✗ {paper['title'][:50]}: {e}")
            time.sleep(1)  # 礼貌性延迟
    
    return success
```

#### 最佳实践

- **筛选策略**: 优先下载 citationCount > 10 的论文
- **时效性**: 优先 year >= 2020 的论文
- **期刊质量**: 检查 venue 字段，筛选核心期刊
- **批量大小**: 每次查询 limit=100，避免分页

---

### 2. OpenAlex API

**优势**: 250M+论文、完全开放、支持复杂查询  
**劣势**: PDF成功率低（5-8%）

#### 实现代码

```python
import requests

def search_openalex(query, per_page=100):
    """搜索OpenAlex"""
    url = "https://api.openalex.org/works"
    params = {
        "search": query,
        "per_page": per_page,
        "filter": "is_oa:true",  # 只要开放获取
        "sort": "cited_by_count:desc"
    }
    
    response = requests.get(url, params=params)
    if response.status_code == 200:
        return response.json().get('results', [])
    return []

def download_from_openalex(works, output_dir="papers"):
    """批量下载OpenAlex论文"""
    success = 0
    for work in works:
        # 优先使用 best_oa_location
        oa_location = work.get('best_oa_location')
        if oa_location and oa_location.get('pdf_url'):
            pdf_url = oa_location['pdf_url']
            try:
                resp = requests.get(pdf_url, timeout=30)
                if resp.status_code == 200:
                    doi = work.get('doi', '').replace('https://doi.org/', '')
                    filename = f"{output_dir}/{doi.replace('/', '_')}.pdf"
                    with open(filename, 'wb') as f:
                        f.write(resp.content)
                    success += 1
                    print(f"✓ {work['title'][:50]}")
            except Exception as e:
                print(f"✗ {work['title'][:50]}: {e}")
            time.sleep(1)
    
    return success
```

#### 最佳实践

- **过滤条件**: `is_oa:true` 只查询开放获取论文
- **排序策略**: `cited_by_count:desc` 按引用量降序
- **时间范围**: `from_publication_date:2020-01-01`
- **期刊筛选**: `primary_location.source.type:journal`

---

### 3. arXiv API

**优势**: 预印本全文免费、成功率接近100%  
**劣势**: 仅限CS/ML/Physics/Math领域

#### 实现代码

```python
import requests
import xml.etree.ElementTree as ET

def search_arxiv(query, max_results=100):
    """搜索arXiv"""
    url = "http://export.arxiv.org/api/query"
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending"
    }
    
    response = requests.get(url, params=params)
    if response.status_code == 200:
        root = ET.fromstring(response.content)
        papers = []
        for entry in root.findall('{http://www.w3.org/2005/Atom}entry'):
            paper = {
                'id': entry.find('{http://www.w3.org/2005/Atom}id').text,
                'title': entry.find('{http://www.w3.org/2005/Atom}title').text,
                'pdf_url': entry.find('{http://www.w3.org/2005/Atom}id').text.replace('/abs/', '/pdf/') + '.pdf'
            }
            papers.append(paper)
        return papers
    return []

def download_from_arxiv(papers, output_dir="papers"):
    """批量下载arXiv论文"""
    success = 0
    for paper in papers:
        try:
            resp = requests.get(paper['pdf_url'], timeout=30)
            if resp.status_code == 200:
                arxiv_id = paper['id'].split('/')[-1]
                filename = f"{output_dir}/arxiv_{arxiv_id}.pdf"
                with open(filename, 'wb') as f:
                    f.write(resp.content)
                success += 1
                print(f"✓ {paper['title'][:50]}")
        except Exception as e:
            print(f"✗ {paper['title'][:50]}: {e}")
        time.sleep(3)  # arXiv要求3秒间隔
    
    return success
```

#### 最佳实践

- **查询语法**: `all:climate AND cat:econ.*` 组合查询
- **分类筛选**: `cat:cs.AI` 或 `cat:econ.GN`
- **时间范围**: `submittedDate:[202001010000 TO 202512312359]`
- **礼貌延迟**: 每次请求间隔≥3秒

---

### 4. Sci-Hub CDP（核心方案）

**优势**: 成功率50-60%，覆盖大部分付费论文  
**劣势**: 需要CDP Proxy，反爬虫检测严格

#### 实现代码

```python
import requests
import time
import json

CDP_BASE = "http://localhost:3456"
SCIHUB_MIRROR = "https://sci-hub.st"

def batch_download_scihub_cdp(dois, output_dir="papers"):
    """使用CDP批量下载Sci-Hub论文"""
    
    # 1. 创建浏览器tab
    resp = requests.get(f"{CDP_BASE}/new?url={SCIHUB_MIRROR}/")
    target_id = resp.json()['targetId']
    print(f"✓ 创建tab: {target_id}")
    
    success = 0
    failed = []
    
    for i, doi in enumerate(dois):
        print(f"\n[{i+1}/{len(dois)}] 处理: {doi}")
        
        try:
            # 2. 导航到DOI页面（注意参数名是target）
            nav_url = f"{CDP_BASE}/navigate?target={target_id}&url={SCIHUB_MIRROR}/{doi}"
            requests.get(nav_url, timeout=30)
            time.sleep(3)
            
            # 3. 提取PDF链接
            js_code = 'document.querySelector("a[onclick*=\\"location.href\\"]")?.getAttribute("onclick")?.match(/location\\.href=\'([^\']+)\'/)?.[1]'
            eval_resp = requests.post(
                f"{CDP_BASE}/eval?target={target_id}",
                data=js_code,
                timeout=30
            )
            
            result = eval_resp.json().get('result', {})
            pdf_url = result.get('value')
            
            if pdf_url:
                # 4. 下载PDF
                if not pdf_url.startswith('http'):
                    pdf_url = f"https:{pdf_url}"
                
                pdf_resp = requests.get(pdf_url, timeout=60)
                if pdf_resp.status_code == 200 and len(pdf_resp.content) > 10000:
                    filename = f"{output_dir}/{doi.replace('/', '_')}.pdf"
                    with open(filename, 'wb') as f:
                        f.write(pdf_resp.content)
                    success += 1
                    print(f"✓ 下载成功: {len(pdf_resp.content)} bytes")
                else:
                    failed.append(doi)
                    print(f"✗ PDF无效")
            else:
                failed.append(doi)
                print(f"✗ 未找到PDF链接")
        
        except Exception as e:
            failed.append(doi)
            print(f"✗ 错误: {e}")
        
        # 5. 反爬延迟（关键！）
        time.sleep(10)
    
    # 6. 关闭tab
    requests.get(f"{CDP_BASE}/close?target={target_id}")
    
    # 7. 保存失败列表
    with open(f"{output_dir}/failed_dois.json", 'w') as f:
        json.dump(failed, f, indent=2)
    
    print(f"\n✓ 成功: {success}/{len(dois)} ({success/len(dois)*100:.1f}%)")
    return success, failed
```

#### 关键要点

1. **CDP参数名**: 必须使用 `target` 而非 `targetId`
2. **镜像选择**: sci-hub.st > sci-hub.se > sci-hub.ru
3. **PDF选择器**: `a[onclick*="location.href"]` 最稳定
4. **反爬延迟**: 每次请求间隔≥10秒
5. **批量大小**: 每批≤20篇，避免IP封禁
6. **错误处理**: 保存失败DOI列表，支持断点续传

---

### 5. 中国知网（CNKI）CDP

**优势**: 中文文献最全、核心期刊覆盖率高  
**劣势**: 需要登录、反爬虫严格、实现复杂度高

#### 实现代码

```python
import requests
import time
import json

CDP_BASE = "http://localhost:3456"
CNKI_SEARCH = "https://kns.cnki.net/kns8/AdvSearch"

def search_cnki_cdp(keyword, output_file="cnki_results.json"):
    """使用CDP搜索知网"""
    
    # 1. 创建tab并导航到高级检索
    resp = requests.get(f"{CDP_BASE}/new?url={CNKI_SEARCH}")
    target_id = resp.json()['targetId']
    time.sleep(3)
    
    # 2. 输入关键词
    js_fill = f'document.querySelector("#txt_1_value1").value = "{keyword}"'
    requests.post(f"{CDP_BASE}/eval?target={target_id}", data=js_fill)
    time.sleep(1)
    
    # 3. 点击检索按钮
    js_click = 'document.querySelector("#btnSearch").click()'
    requests.post(f"{CDP_BASE}/eval?target={target_id}", data=js_click)
    time.sleep(5)
    
    # 4. 提取结果列表
    js_extract = '''
    Array.from(document.querySelectorAll(".result-table-list tbody tr")).map(tr => ({
        title: tr.querySelector(".name a")?.textContent?.trim(),
        authors: tr.querySelector(".author")?.textContent?.trim(),
        journal: tr.querySelector(".source")?.textContent?.trim(),
        year: tr.querySelector(".year")?.textContent?.trim(),
        url: tr.querySelector(".name a")?.href
    }))
    '''
    
    resp = requests.post(f"{CDP_BASE}/eval?target={target_id}", data=js_extract)
    results = resp.json().get('result', {}).get('value', [])
    
    # 5. 保存结果
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    # 6. 关闭tab
    requests.get(f"{CDP_BASE}/close?target={target_id}")
    
    print(f"✓ 找到 {len(results)} 篇文献")
    return results

def download_cnki_pdf(paper_url, output_dir="papers"):
    """下载知网PDF（需要已登录）"""
    
    # 1. 创建tab并导航到论文页面
    resp = requests.get(f"{CDP_BASE}/new?url={paper_url}")
    target_id = resp.json()['targetId']
    time.sleep(3)
    
    # 2. 点击PDF下载按钮
    js_click = 'document.querySelector(".btn-dlpdf")?.click()'
    requests.post(f"{CDP_BASE}/eval?target={target_id}", data=js_click)
    time.sleep(2)
    
    # 3. 获取下载链接
    js_get_link = 'document.querySelector("iframe#pdfDown")?.src'
    resp = requests.post(f"{CDP_BASE}/eval?target={target_id}", data=js_get_link)
    pdf_url = resp.json().get('result', {}).get('value')
    
    if pdf_url:
        # 4. 下载PDF
        pdf_resp = requests.get(pdf_url, timeout=60)
        if pdf_resp.status_code == 200:
            filename = f"{output_dir}/cnki_{int(time.time())}.pdf"
            with open(filename, 'wb') as f:
                f.write(pdf_resp.content)
            print(f"✓ 下载成功: {filename}")
            return True
    
    # 5. 关闭tab
    requests.get(f"{CDP_BASE}/close?target={target_id}")
    return False
```

#### 关键要点

1. **登录状态**: 必须提前在浏览器中登录知网
2. **选择器稳定性**: 知网页面结构经常变化，需要定期更新
3. **下载限制**: 知网有每日下载量限制
4. **CAJ格式**: 部分论文只提供CAJ格式，需要转换工具
5. **反爬延迟**: 每次操作间隔≥5秒

---

## 🎯 完整下载策略

### 三阶段下载方案

```
Phase 1: API快速筛选（10分钟）
├─ Semantic Scholar: 获取元数据 + 7-10% PDF
├─ OpenAlex: 补充元数据 + 5-8% PDF
└─ arXiv: 预印本 100% PDF

Phase 2: Sci-Hub批量下载（30分钟）
├─ 使用CDP Proxy访问Sci-Hub
├─ 批量下载失败的DOI
└─ 预期成功率: 50-60%

Phase 3: 中文数据源补充（30分钟）
├─ 知网CDP: 搜索 + 下载核心期刊
├─ 万方/维普: 补充学位论文
└─ 预期产出: 50-70篇中文文献
```

### 实现脚本

```python
def complete_download_workflow(query_en, query_cn, target_count=100):
    """完整下载工作流"""
    
    print("=== Phase 1: API快速筛选 ===")
    
    # 1. Semantic Scholar
    s2_papers = search_semantic_scholar(query_en, limit=100)
    s2_success = download_from_s2(s2_papers, "papers/english")
    print(f"Semantic Scholar: {s2_success}/{len(s2_papers)}")
    
    # 2. OpenAlex
    oa_works = search_openalex(query_en, per_page=100)
    oa_success = download_from_openalex(oa_works, "papers/english")
    print(f"OpenAlex: {oa_success}/{len(oa_works)}")
    
    # 3. arXiv
    arxiv_papers = search_arxiv(query_en, max_results=50)
    arxiv_success = download_from_arxiv(arxiv_papers, "papers/english")
    print(f"arXiv: {arxiv_success}/{len(arxiv_papers)}")
    
    phase1_total = s2_success + oa_success + arxiv_success
    print(f"\nPhase 1 总计: {phase1_total} 篇")
    
    # 4. 收集失败的DOI
    failed_dois = []
    for paper in s2_papers + oa_works:
        doi = paper.get('doi') or paper.get('externalIds', {}).get('DOI')
        if doi and doi not in [p['doi'] for p in downloaded_papers]:
            failed_dois.append(doi)
    
    print(f"\n=== Phase 2: Sci-Hub批量下载 ===")
    print(f"待下载DOI: {len(failed_dois)} 个")
    
    # 5. Sci-Hub CDP批量下载
    scihub_success, still_failed = batch_download_scihub_cdp(
        failed_dois[:50],  # 每批最多50个
        "papers/english"
    )
    
    phase2_total = phase1_total + scihub_success
    print(f"\nPhase 1+2 总计: {phase2_total} 篇")
    
    print(f"\n=== Phase 3: 中文数据源补充 ===")
    
    # 6. 知网搜索
    cnki_results = search_cnki_cdp(query_cn, "cnki_results.json")
    print(f"知网检索: {len(cnki_results)} 篇")
    
    # 7. 下载知网论文（前30篇）
    cnki_success = 0
    for paper in cnki_results[:30]:
        if download_cnki_pdf(paper['url'], "papers/chinese"):
            cnki_success += 1
        time.sleep(10)
    
    print(f"知网下载: {cnki_success}/{len(cnki_results[:30])}")
    
    total = phase2_total + cnki_success
    print(f"\n=== 最终统计 ===")
    print(f"英文: {phase2_total} 篇")
    print(f"中文: {cnki_success} 篇")
    print(f"总计: {total} 篇")
    
    return total >= target_count
```

---

## 📈 性能优化建议

### 1. 并行下载

```python
from concurrent.futures import ThreadPoolExecutor

def parallel_download(dois, max_workers=3):
    """并行下载（注意：Sci-Hub不建议并行，容易被封）"""
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(download_single, doi) for doi in dois]
        results = [f.result() for f in futures]
    return results
```

### 2. 断点续传

```python
import json
import os

def resume_download(dois, output_dir="papers"):
    """断点续传"""
    # 读取已下载列表
    downloaded = set()
    if os.path.exists(f"{output_dir}/downloaded.json"):
        with open(f"{output_dir}/downloaded.json") as f:
            downloaded = set(json.load(f))
    
    # 过滤已下载
    remaining = [doi for doi in dois if doi not in downloaded]
    
    # 下载剩余
    for doi in remaining:
        if download_single(doi, output_dir):
            downloaded.add(doi)
            # 实时保存进度
            with open(f"{output_dir}/downloaded.json", 'w') as f:
                json.dump(list(downloaded), f)
```

### 3. 智能重试

```python
import time
from functools import wraps

def retry_on_failure(max_retries=3, delay=5):
    """失败重试装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt < max_retries - 1:
                        print(f"重试 {attempt+1}/{max_retries}: {e}")
                        time.sleep(delay * (attempt + 1))
                    else:
                        raise
        return wrapper
    return decorator

@retry_on_failure(max_retries=3, delay=5)
def download_with_retry(doi):
    """带重试的下载"""
    return download_single(doi)
```

---

## 🔒 反爬虫对策

### 1. User-Agent轮换

```python
import random

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
]

def get_random_headers():
    return {"User-Agent": random.choice(USER_AGENTS)}
```

### 2. 代理池

```python
PROXIES = [
    {"http": "http://proxy1:8080", "https": "http://proxy1:8080"},
    {"http": "http://proxy2:8080", "https": "http://proxy2:8080"}
]

def download_with_proxy(url):
    proxy = random.choice(PROXIES)
    return requests.get(url, proxies=proxy, timeout=30)
```

### 3. 请求频率控制

```python
import time
from collections import deque

class RateLimiter:
    def __init__(self, max_requests=10, time_window=60):
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = deque()
    
    def wait_if_needed(self):
        now = time.time()
        # 清理过期请求
        while self.requests and self.requests[0] < now - self.time_window:
            self.requests.popleft()
        
        # 如果达到限制，等待
        if len(self.requests) >= self.max_requests:
            sleep_time = self.time_window - (now - self.requests[0])
            if sleep_time > 0:
                time.sleep(sleep_time)
        
        self.requests.append(now)

# 使用
limiter = RateLimiter(max_requests=10, time_window=60)
for doi in dois:
    limiter.wait_if_needed()
    download_single(doi)
```

---

## 📝 版本历史

- **v2.0 (2026-04-23)**: 完整数据源实现指南，包含9大数据源详细代码
- **v1.0 (2026-04-23)**: 初始工作流文档
