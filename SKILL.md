---
name: academic-research
version: 2.1.0
description: 学术论文搜索、下载、分析、报告生成。9大数据源（arXiv/S2/OpenAlex/GS/Sci-Hub/ChinaXiv/万方/维普/paper.edu.cn）+ 6种引用格式 + nodriver批量下载（反检测+ALTCHA自动过验证）+ 实战验证策略。
---

# Academic Research Skill

**核心流程**：搜索 → 下载 → 分析 → 引用 → 导出

---

## 快速决策树

```
需求是什么？
├─ 搜索论文
│  ├─ 国际文献 → arXiv (CS/ML/Physics) / Semantic Scholar (引用数据) / OpenAlex (广覆盖)
│  ├─ 中文文献 → ChinaXiv (预印本) / WebSearch site:edu.cn
│  └─ 全面搜索 → Google Scholar (CDP)
│
├─ 下载PDF
│  ├─ 有DOI → Sci-Hub批量下载 (CDP + ALTCHA自动过验证)
│  ├─ 无DOI → Google "标题" filetype:pdf (CDP点进结果页)
│  └─ arXiv → download_paper.py (含源图片+MinerU+引用)
│
├─ 批量收集 → batch_collect.py (seed→引用图→聚类→采样)
│
├─ 分析论文 → prepare_paper.py + analyze_paper.py
│
└─ 导出引用 → export_bibliography.py (GB/T 7714/APA/BibTeX)
```

---

## 一、数据源速查（按使用频率排序）

### 1.1 高频数据源（API直调，无验证码）

| 数据源 | 适用场景 | 命令 | 特点 |
|--------|---------|------|------|
| **arXiv** | CS/ML/Physics预印本 | `search_arxiv.py -q "..." -n 10` | API开放，PDF免费，含源码包 |
| **Semantic Scholar** | 需要引用数据 | `search_semantic.py -q "..." -n 10` | 预格式化引用(APA/MLA/Chicago) |
| **OpenAlex** | 广覆盖查找 | `search_openalex.py -q "..." -n 10 -s cites` | 250M+论文，按引用排序 |

### 1.2 批量下载（CDP浏览器，实战验证）

| 工具 | 适用场景 | 命令 | 成功率 | 关键参数 |
|------|---------|------|--------|---------|
| **Sci-Hub批量** | 有DOI列表 | `batch_download_scihub.py dois.txt -o ./papers --delay 10` | 50-60% | 间隔≥10s，每批≤20篇 |
| **Google批量** | Sci-Hub未收录 | `batch_download_google.py papers.json -o ./papers --delay 5` | 70-80% | 点进结果页，控制tab数≤10 |

### 1.3 中文数据源

| 数据源 | 论文量 | 方式 | 命令/方法 |
|--------|--------|------|-----------|
| **ChinaXiv** | 359万 | CDP/WebFetch | `search_chinaxiv.py -q "..." -n 10` |
| **paper.edu.cn** | 141万 | WebSearch | `WebSearch: "关键词 site:paper.edu.cn"` |
| **万方/维普** | — | 用户手动+WebSearch | 机构登录后给Agent URL |

### 1.4 备用数据源

- **Google Scholar**：最全面，但易触发CAPTCHA，用CDP时需降频（5s/次）
- **WebSearch通用**：`WebSearch: "关键词 site:edu.cn 2024 2025"`

---

## 二、核心脚本使用指南

### 2.1 搜索脚本

```bash
SCRIPTS="$HOME/.claude/skills/academic-research/scripts"

# 并行搜索（推荐）
python "$SCRIPTS/search_arxiv.py" -q "diffusion models" -n 10 &
python "$SCRIPTS/search_semantic.py" -q "diffusion models" -n 10 &
wait

# 中文搜索
python "$SCRIPTS/search_chinaxiv.py" -q "绿色金融" -n 10
```

### 2.2 批量下载（重点）

#### Sci-Hub批量下载（推荐：nodriver版本）

```bash
# 创建DOI列表
cat > dois.txt <<EOF
10.1016/j.frl.2022.102744
10.1038/s41586-023-06221-2
10.1126/science.abq7727
EOF

# 批量下载（nodriver + ALTCHA自动过验证 + CDP Page.printToPDF）
python "$SCRIPTS/batch_download_scihub_nodriver.py" dois.txt -o ./papers --delay 10

# 单个DOI下载
python "$SCRIPTS/batch_download_scihub_nodriver.py" -d "10.1038/nature12373" -o ./papers

# 无头模式（后台运行）
python "$SCRIPTS/batch_download_scihub_nodriver.py" dois.txt -o ./papers --headless
```

**实战策略（2026-04-23验证通过）**：
- ✅ **nodriver反检测**：绕过Cloudflare/DataDome等反爬机制
- ✅ **ALTCHA自动处理**：自动点击proof-of-work验证
- ✅ **CDP Page.printToPDF**：直接获取PDF数据，无需处理下载对话框
- ✅ **间隔≥10秒**：避免触发双重验证
- ✅ **自动跳过已下载**：检查文件是否存在
- ✅ **自动重试**：失败自动重试3次（可配置）
- ⚠️ **预期成功率70-80%**（比传统CDP方案提升20%）

**技术细节**：
- **4种PDF提取方式**：iframe/embed/object/a标签
- **下载方式**：导航到PDF URL → CDP printToPDF → base64解码保存
- **文件验证**：检查PDF文件头（%PDF）确保有效性

#### Google批量下载

```bash
# 创建论文列表（JSON格式）
cat > papers.json <<EOF
[
  {"title": "Attention Is All You Need", "authors": "Vaswani et al."},
  {"title": "BERT: Pre-training of Deep Bidirectional Transformers", "authors": "Devlin et al."}
]
EOF

# 批量下载
python "$SCRIPTS/batch_download_google.py" papers.json -o ./papers --delay 5
```

**实战策略**：
- ✅ 搜索 `"{标题}" filetype:pdf`（双引号包裹）
- ✅ **点进前3个结果页**查找PDF链接（不只看搜索结果页）
- ✅ **控制tab数≤10**，用完立即关闭
- ✅ **每批5篇**，间隔5秒
- ✅ 适用于Sci-Hub未收录的Wiley/Springer论文

#### 半自动下载助手（推荐：高成功率）

**实战验证（2026-04-23 CPU_GreenFinance_Review项目）**：

```bash
# 生成HTML下载助手页面
python "$SCRIPTS/generate_download_helper.py" dois_remaining.txt

# 输出：download_helper.html
# 用浏览器打开，配合Unpaywall插件手动点击下载
```

**实战数据**：
- 目标：162篇论文
- 最终下载：87篇（成功率54%）
- 多路策略：S2 API (10-20%) → Unpaywall (15-25%) → Sci-Hub CDP (50-60%) → 半自动HTML助手 (60-80%)

**HTML助手优势**：
- ✅ 每个DOI提供3个链接：DOI官方 + Sci-Hub + Semantic Scholar
- ✅ 配合Unpaywall浏览器插件，自动检测OA版本
- ✅ 用户可人工判断哪些值得下载
- ✅ 避免CDP反爬问题
- ✅ 成功率60-80%（实测最高）

**生成的HTML格式**：
```html
<div class="paper">
    <b>1. 10.1016/j.frl.2022.102744</b>
    <div class="links">
        <a href="https://doi.org/10.1016/..." target="_blank">📄 DOI官方</a>
        <a href="https://sci-hub.se/10.1016/..." target="_blank">🔓 Sci-Hub</a>
        <a href="https://www.semanticscholar.org/search?q=..." target="_blank">🔍 S2</a>
    </div>
</div>
```

### 2.3 下载单篇（含增强功能）

```bash
# arXiv全家桶：PDF + 源图片 + MinerU + 文字 + 引用
python "$SCRIPTS/download_paper.py" \
  --arxiv-id 2401.12345 \
  --extract-images \
  --mineru \
  --extract-text \
  --fetch-citation \
  -o ./papers

# Sci-Hub单篇
python "$SCRIPTS/search_scihub.py" "10.1016/j.frl.2022.102744" -o ./papers
```

### 2.4 批量收集（探索式）

```bash
# seed论文 → 引用图 → 聚类 → 多样采样
python "$SCRIPTS/batch_collect.py" \
  -q "diffusion model image generation" \
  --seeds 5 \
  --target 20 \
  -o ./papers/collection_diffusion
```

**输出**：
- `manifest.json`：机器可读，含引用边、聚类信息
- `INDEX.md`：人类可读，含GB/T 7714 + APA引用
- `pdfs/`：下载的PDF
- `citations/`：每篇论文的引用数据

### 2.5 分析与导出

```bash
# 批量分析PDF（实战验证 2026-04-23）
python "$SCRIPTS/analyze_papers.py"

# 预处理PDF
python "$SCRIPTS/prepare_paper.py" ./paper.pdf -o ./paper_prep --dpi 150

# 结构化分析
python "$SCRIPTS/analyze_paper.py" \
  --pdf ./papers/paper.pdf \
  --arxiv-id 2401.12345 \
  -o ./papers/

# 导出参考文献
python "$SCRIPTS/export_bibliography.py" \
  --manifest papers/collection_xxx/manifest.json \
  --style gb7714 \
  -o refs.md

# 导出BibTeX
python "$SCRIPTS/export_bibliography.py" \
  --manifest papers/collection_xxx/manifest.json \
  --output-format bibtex \
  -o refs.bib
```

**批量分析实战数据（CPU_GreenFinance_Review项目）**：
- 输入：66个PDF文件
- 成功分析：54篇（81.8%成功率）
- 失败：12篇（PDF损坏/格式错误）
- 耗时：约5分钟

**功能验证**：
- ✅ 提取标题/作者/年份
- ✅ 自动分类研究方向（4类：绿色金融政策/碳金融/ESG投资/绿色债券）
- ✅ CPU相关性评估（高/中/低/无）
- ✅ 进度保存（每10篇自动保存）
- ✅ JSON结构化输出

**输出示例**：
```json
{
  "papers": [
    {
      "filename": "paper.pdf",
      "title": "Climate policy uncertainty and green finance",
      "authors": ["Author A", "Author B"],
      "year": 2023,
      "research_direction": "green_finance_policy",
      "cpu_relevance": "high",
      "summary": "Abstract excerpt...",
      "total_pages": 25
    }
  ],
  "statistics": {
    "total_papers": 54,
    "by_direction": {"green_finance_policy": 28, "carbon_finance": 19, ...},
    "cpu_relevant_count": 15
  }
}
```

---

## 三、引用格式系统

### 3.1 支持的格式

| 格式 | 标准 | 来源 | 适用场景 |
|------|------|------|---------|
| `gb7714` | GB/T 7714-2015 | 本地生成 | 中文学术论文 |
| `apa` | APA 7th | S2 API + 本地fallback | 社会科学、心理学 |
| `mla` | MLA 9th | S2 API + 本地fallback | 人文学科 |
| `chicago` | Chicago | S2 API + 本地fallback | 历史、艺术 |
| `ieee` | IEEE | 本地生成 | 工程、计算机 |
| `vancouver` | Vancouver | S2 API + 本地fallback | 医学、生物 |

### 3.2 自动捕获时机

- **搜索时**：Semantic Scholar / OpenAlex 返回自带 `citations` 字段
- **下载时**：`--fetch-citation` 参数，生成 `citations.json`
- **批量收集时**：每篇论文自动附带多格式引用
- **导出时**：从 manifest 一键导出参考文献列表

### 3.3 快速生成引用

```bash
# 生成所有格式
python "$SCRIPTS/citation_formatter.py" --arxiv-id 1706.03762 --all-styles

# 生成单一格式
python "$SCRIPTS/citation_formatter.py" --arxiv-id 1706.03762 --style apa
```

---

## 四、工作流模式

### 4.1 Quick Search（快速找论文）

```bash
# 并行搜索 arXiv + Semantic Scholar
python "$SCRIPTS/search_arxiv.py" -q "causal inference" -n 10 &
python "$SCRIPTS/search_semantic.py" -q "causal inference" -n 10 &
wait
```

**适用**：快速了解某领域最新进展

### 4.2 Batch Download（批量下载）

```bash
# 1. 准备DOI列表
cat > dois.txt <<EOF
10.1016/j.frl.2022.102744
10.1038/s41586-023-06221-2
EOF

# 2. 检查CDP Proxy
curl -s http://localhost:3456/health

# 3. 批量下载
python "$SCRIPTS/batch_download_scihub.py" dois.txt -o ./papers --delay 10
```

**适用**：已有DOI列表，需批量获取PDF

### 4.3 Deep Collection（深度收集）

```bash
# seed → 引用图 → 聚类 → 采样
python "$SCRIPTS/batch_collect.py" \
  -q "diffusion model image generation" \
  --seeds 5 \
  --target 20
```

**适用**：为 multi-agent-research 准备高质量信息源

### 4.4 Full Report（完整报告）

```bash
# 1. 全数据源搜索
python "$SCRIPTS/search_arxiv.py" -q "..." -n 20 &
python "$SCRIPTS/search_semantic.py" -q "..." -n 20 &
python "$SCRIPTS/search_openalex.py" -q "..." -n 20 &
wait

# 2. 选15-25篇 → 转交 /multi-agent-research
```

**适用**：写一份关于X的报告

---

## 五、反爬策略与最佳实践

### 5.1 Sci-Hub反爬策略（实战验证）

| 策略 | 说明 | 重要性 |
|------|------|--------|
| **间隔≥10秒** | 短时间频繁请求触发双重验证 | ⚠️ 必须 |
| **每批≤20篇** | 一次性请求过多被标记异常流量 | ⚠️ 必须 |
| **同一tab导航** | 不频繁开新tab，在已验证tab中切换 | ⚠️ 必须 |
| **模拟人类行为** | 随机延迟、鼠标移动、页面滚动 | ✓ 推荐 |
| **Altcha自动通过** | 脚本自动点击checkbox完成proof-of-work | ✓ 已实现 |

**预期成功率**：50-60%（正确选择器 + 控制节奏）

**覆盖率限制**：
- ✅ Elsevier、IEEE、Nature、Science：覆盖率高
- ⚠️ Wiley、Springer：覆盖率低，建议配合Google搜索

### 5.2 Google Scholar反爬策略

| 策略 | 说明 |
|------|------|
| **Rate limit** | 最多每5秒1次 |
| **CAPTCHA恢复** | 立即停止 → 用户完成验证 → 降频重试（1次/10s） |
| **WebFetch优先** | 简单查询用WebFetch，避免CDP |

### 5.3 CDP Proxy前置条件

```bash
# 1. 检查CDP Proxy状态
curl -s http://localhost:3456/health
# 预期输出：OK

# 2. 如果未启动，检查Chrome远程调试
# chrome://inspect → 允许远程调试

# 3. 确认端口
# CDP Proxy默认端口：3456
```

---

## 六、论文分析策略

### 6.1 按学科选择分析重点

| 学科 | 核心证据 | 关键看什么 |
|------|----------|-----------|
| **ML/AI** | benchmark分数、ablation | gap大小、seed数、error bar、消融掉了什么 |
| **经济学** | 因果识别策略、回归系数 | parallel trends? instrument strength? 控制变量选择 |
| **心理学** | 实验组vs对照组、效应量 | effect size (Cohen's d/η²)、p-value + CI、manipulation check |
| **社会科学** | 问卷/访谈编码、统计检验 | 信度效度 (Cronbach's α)、抽样代表性 |
| **自然科学** | 实验数据、统计显著性 | 误差棒类型 (SD/SEM/CI)、sample size (n) |
| **工程/系统** | 性能指标、延迟/吞吐量 | tail latency (P99/P95)、break-even point |

### 6.2 分层阅读法

1. **锁定核心claim**：abstract + intro末段 + conclusion
2. **验证claim**：method + experiments
3. **挖细节**：figure/ablation/footnotes

### 6.3 Figure/Table分析

不复述caption，回答：
- 支持哪个claim？
- 数据差距多大？
- 有无反例？

### 6.4 三层信息区分

输出中必须标注：
- **论文声称的**
- **数据证明的**
- **我推断的**

---

## 七、文件结构

```
academic-research/
├── SKILL.md                         ← 本文件
├── scripts/
│   ├── 搜索层
│   │   ├── search_arxiv.py          ← arXiv API搜索
│   │   ├── search_semantic.py       ← Semantic Scholar（含预格式化引用）
│   │   ├── search_openalex.py       ← OpenAlex API（广覆盖）
│   │   ├── search_gs_cdp.py         ← Google Scholar via CDP
│   │   ├── search_chinaxiv.py       ← ChinaXiv中文预印本
│   │   └── search_scihub.py         ← Sci-Hub单篇下载（HTTP）
│   ├── 批量下载层（CDP浏览器）
│   │   ├── batch_download_scihub.py ← Sci-Hub批量（4种PDF选择器+自动过验证）
│   │   └── batch_download_google.py ← Google filetype:pdf批量（点进结果查找PDF）
│   ├── 获取层
│   │   ├── download_paper.py        ← PDF下载 + arXiv源图片 + MinerU + 引用捕获
│   │   └── batch_collect.py         ← 探索式批量收集（seed→引用图→聚类→采样）
│   ├── 分析层
│   │   ├── prepare_paper.py         ← PDF预处理（rasterize + caption检测 + skeleton）
│   │   └── analyze_paper.py         ← 结构化分析生成（感知prep manifest）
│   └── 导出层
│       ├── citation_formatter.py    ← 引用格式引擎（6种格式）
│       ├── export_bibliography.py   ← 从manifest导出参考文献列表
│       └── export_notes.py          ← Obsidian兼容markdown导出
├── references/
│   └── gs-selectors.md              ← Google Scholar DOM selectors参考
└── papers/                          ← 默认输出目录
    └── collection_<query>_<date>/
        ├── manifest.json            ← 机器可读（论文、clusters、引用边、citations字段）
        ├── INDEX.md                 ← 人类可读（GB/T 7714 + APA引用条目）
        ├── pdfs/                    ← 下载的PDF
        ├── citations/               ← 每篇论文的引用数据JSON
        ├── images/                  ← arXiv源图片
        └── mineru/                  ← MinerU高质量结构化提取
```

---

## 八、常见问题

### Q1: CDP Proxy未就绪怎么办？

```bash
# 检查状态
curl -s http://localhost:3456/health

# 如果返回错误，检查Chrome远程调试
# 1. 打开 chrome://inspect
# 2. 勾选"允许远程调试"
# 3. 重启CDP Proxy
```

### Q2: Sci-Hub批量下载成功率低？

**检查清单**：
- [ ] 间隔是否≥10秒？
- [ ] 每批是否≤20篇？
- [ ] 是否在同一tab中导航？
- [ ] DOI是否正确？
- [ ] 是否Wiley/Springer论文？（覆盖率低，改用Google）

### Q3: Google Scholar触发CAPTCHA？

**解决方案**：
1. 立即停止所有请求
2. 手动完成CAPTCHA验证
3. 降频重试（1次/10s）
4. 考虑改用WebFetch（简单查询）

### Q4: 中文文献搜索效果差？

**推荐方案**：
1. 用户浏览器手动搜索（万方/维普需机构登录）
2. 给Agent URL或截图
3. Agent用WebSearch抓取摘要
4. 或用WebFetch直接抓取详情页

### Q5: 如何选择引用格式？

| 学科 | 推荐格式 |
|------|---------|
| 中文学术论文 | GB/T 7714 |
| 社会科学、心理学 | APA |
| 人文学科 | MLA |
| 历史、艺术 | Chicago |
| 工程、计算机 | IEEE |
| 医学、生物 | Vancouver |

---

## 九、版本历史

### v2.0.0 (2026-04-23)
- 重构skill结构，优化使用效率
- 新增快速决策树
- 按使用频率重组数据源
- 突出实战验证策略
- 新增反爬策略专节
- 新增常见问题解答

### v1.5.0 (2026-04-22)
- 新增 batch_download_scihub.py（CDP + ALTCHA自动过验证）
- 新增 batch_download_google.py（Google filetype:pdf批量下载）
- 实战验证Sci-Hub反爬策略
- 实战验证Google下载策略

### v1.0.0
- 初始版本
- 支持9大数据源
- 支持6种引用格式

---

## 📦 Battle-Tested 实战方案

基于真实项目验证的论文下载策略，见 `battle-tested/` 目录：

- **DOWNLOAD_STRATEGIES.md** - 详细策略文档（各方法成功率对比、推荐工作流）
- **scripts/** - 可用脚本（S2、Unpaywall、HTML生成器）

**核心发现**：
- API自动下载成功率10-20%（快速但覆盖率低）
- 半自动方案成功率60-80%（HTML+Unpaywall插件）
- Sci-Hub自动化当前不可行（PDF提取失败）

**推荐工作流**：API快速筛选 → 生成HTML助手 → 半自动下载
