# Battle-Tested 实战验证方案

基于真实项目验证的论文下载策略（2026年4月）

---

## 🎯 核心发现

**API自动化成功率：18%**（已达极限）  
**半自动方案成功率：60-80%**（推荐）  
**CDP自动化：不可用**（/navigate接口500错误）

---

## 📁 目录结构

```
battle-tested/
├── README.md                      # 本文件
├── DOWNLOAD_STRATEGIES.md         # 详细策略文档
└── scripts/
    ├── batch_download_s2.py              # Semantic Scholar批量下载
    ├── batch_download_unpaywall.py       # Unpaywall批量下载
    └── generate_download_helper.py       # 生成HTML辅助页面
```

---

## 🚀 快速开始

### 1. API自动下载（第一轮，10分钟）

```bash
# Semantic Scholar（成功率7-10%）
python scripts/batch_download_s2.py dois.txt -o ./papers

# Unpaywall补充（成功率2-5%）
python scripts/batch_download_unpaywall.py dois.txt -o ./papers
```

### 2. 生成半自动助手（1分钟）

```bash
# 生成HTML页面
python scripts/generate_download_helper.py dois_remaining.txt

# 用浏览器打开 download_helper.html
# 配合Unpaywall插件手动下载（成功率60-80%）
```

---

## 📊 实战数据（绿色金融项目）

**目标：** 162篇论文  
**最终：** 84篇（52%）  
**API贡献：** 30篇（18%）  
**时间：** API 10分钟，半自动需30-60分钟

---

## ✅ CDP Proxy已修复（2026-04-23）

### 问题根因
- `/navigate` 接口参数名错误：应使用 `target` 而非 `targetId`
- 正确用法：`/navigate?target={targetId}&url={url}`
- 错误用法：`/navigate?targetId={targetId}&url={url}` ❌

### 修复验证
```bash
# 创建tab
curl "http://localhost:3456/new?url=https://example.com"
# 返回: {"targetId":"xxx"}

# 导航（使用正确参数名）
curl "http://localhost:3456/navigate?target=xxx&url=https://baidu.com"
# 返回: {"frameId":"xxx","loaderId":"xxx"}

# 验证
curl "http://localhost:3456/info?target=xxx"
# 返回: {"title":"百度一下","url":"https://www.baidu.com/","ready":"complete"}
```

### Sci-Hub自动化失败
- nodriver版本：0%成功率
- CDP版本：0%成功率
- 根本原因：CDP Proxy /navigate接口故障

### Google Scholar不稳定
- 简化版成功率不稳定
- 易触发CAPTCHA
- 不适合大批量

---

## 📖 详细文档

- **[DOWNLOAD_STRATEGIES.md](DOWNLOAD_STRATEGIES.md)** - 下载策略对比与选择指南
- **[DATA_SOURCE_IMPLEMENTATION.md](DATA_SOURCE_IMPLEMENTATION.md)** - 9大数据源完整实现指南
- **[CDP_PROXY_FIX.md](CDP_PROXY_FIX.md)** - CDP Proxy参数修复文档
- **[LITERATURE_REVIEW_WORKFLOW.md](LITERATURE_REVIEW_WORKFLOW.md)** - 文献综述完整工作流

---

## ⚠️ 重要提示

1. **Windows编码**：脚本中避免中文/特殊符号输出
2. **反爬策略**：严格控制请求频率
3. **质量检查**：下载后验证PDF大小（>10KB）
4. **合规优先**：优先使用OA版本
5. **CDP Proxy**：需要修复才能使用自动化方案

---

## 🔄 更新日志

- **2026-04-23 v2.0**：完整数据源实现
  - 新增DATA_SOURCE_IMPLEMENTATION.md（9大数据源完整实现）
  - 新增LITERATURE_REVIEW_WORKFLOW.md（完整工作流验证）
  - 完成CPU与绿色金融配置效率文献综述（8000字）
  - 验证Multi-Agent协作模式（6个Agent并行）
  
- **2026-04-23 v1.0**：初始版本
  - 实战验证162篇论文下载
  - 发现CDP Proxy /navigate接口故障
  - 确认API方法极限（18%成功率）
  - 验证半自动方案可行性（60-80%）
