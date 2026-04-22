# 文献综述完整工作流实战经验

**基于2026-04-23文献综述项目验证**  
**项目**: 气候政策不确定性（CPU）与绿色金融配置效率  
**目标**: 8000-10000字综述，中文50篇+英文40篇

---

## 🎯 核心发现

### 数据源成功率（实测）

| 数据源 | 类型 | 成功率 | 覆盖范围 | 推荐度 |
|--------|------|--------|---------|--------|
| **已有PDF** | 本地 | 100% | 87篇 | ⭐⭐⭐⭐⭐ |
| **Semantic Scholar** | API | 7-10% | 全球学术 | ⭐⭐⭐⭐ |
| **OpenAlex** | API | 5-8% | 250M+论文 | ⭐⭐⭐⭐ |
| **arXiv** | API | 高（CS/ML/Physics） | 预印本 | ⭐⭐⭐⭐ |
| **中国知网（CDP）** | 浏览器 | 高（需登录） | 中文最全 | ⭐⭐⭐⭐⭐ |
| **万方数据库** | 浏览器 | 中（需登录） | 中文补充 | ⭐⭐⭐ |
| **维普网** | 浏览器 | 中（需登录） | 中文补充 | ⭐⭐⭐ |
| **Google Scholar** | CDP | 不稳定 | 最全面 | ⭐⭐ |
| **Sci-Hub** | CDP | 50-60% | 付费论文 | ⭐⭐⭐⭐ |

---

## 📋 完整工作流（90分钟）

### Phase 1: 英文文献收集（30分钟）

**API快速筛选**: Semantic Scholar + OpenAlex + arXiv  
**批量下载**: Sci-Hub CDP（成功率50-60%）  
**预期产出**: 40-60篇英文PDF

### Phase 2: 中文文献收集（30分钟）

**知网搜索**: 使用CDP访问已登录的知网  
**万方/维普补充**: 核心期刊筛选  
**预期产出**: 50-70篇中文文献信息

### Phase 3: 多Agent撰写（60分钟）

**6个Agent并行**: IntroAgent, ConceptAgent, CPUAgent, GreenFinanceAgent, MechanismAgent, SynthesisAgent  
**EditorAgent整合**: 精简至8000-10000字，导出Word

---

## 🔧 关键技术实现

### CDP访问知网（正确参数名）

```bash
# 创建tab
curl "http://localhost:3456/new?url=https://www.cnki.net/"
# 返回: {"targetId":"xxx"}

# 导航（注意参数名是target不是targetId）
curl "http://localhost:3456/navigate?target=xxx&url=https://kns.cnki.net/kns8/AdvSearch"

# 执行搜索
curl -X POST "http://localhost:3456/eval?target=xxx" \
  -d 'document.querySelector("#txt_1_value1").value = "气候政策不确定性"'
```

### Sci-Hub批量下载（CDP修复后）

```python
import requests
import time

CDP_BASE = "http://localhost:3456"

# 创建tab
resp = requests.get(f"{CDP_BASE}/new?url=https://sci-hub.st/")
target_id = resp.json()['targetId']

for doi in dois:
    # 导航（使用正确参数名target）
    requests.get(f"{CDP_BASE}/navigate?target={target_id}&url=https://sci-hub.st/{doi}")
    time.sleep(2)
    
    # 提取PDF链接
    js = 'document.querySelector("a[href*=\\".pdf\\"]")?.href'
    resp = requests.post(f"{CDP_BASE}/eval?target={target_id}", data=js)
    pdf_url = resp.json().get('result', {}).get('value')
    
    if pdf_url:
        pdf_resp = requests.get(pdf_url)
        with open(f"papers/{doi.replace('/', '_')}.pdf", 'wb') as f:
            f.write(pdf_resp.content)
    
    time.sleep(10)  # 反爬间隔
```

---

## 📊 质量控制标准

### 文献筛选标准

**英文文献（40篇目标）**:
- A级期刊（JFE, RFS, QJE, AER）: ≥8篇
- B级期刊（JBF, Energy Economics）: ≥15篇
- 时效性: 80%发表于2020年后

**中文文献（50篇目标）**:
- A级期刊（经济研究, 管理世界, 金融研究）: ≥10篇
- B级期刊（中国工业经济, 数量经济技术经济研究）: ≥20篇
- 时效性: 70%发表于2020年后

---

## ⚠️ 常见问题与解决

### 1. CDP Proxy /navigate 500错误

**解决**: 使用 `target` 而非 `targetId`

```bash
# 正确
curl "http://localhost:3456/navigate?target=xxx&url=..."
```

### 2. Agent上下文溢出

**解决**: 每完成1-2个章节执行 /compact

### 3. Sci-Hub下载失败

**解决**: 
- 切换镜像（sci-hub.st / sci-hub.se）
- 增加间隔时间（≥10秒）
- 每批≤20篇

---

## 🎓 最佳实践

### 数据源选择优先级

**英文文献**:
1. 已有PDF（100%成功率）
2. Semantic Scholar API（快速筛选）
3. Sci-Hub CDP（付费论文）

**中文文献**:
1. 知网CDP（最全面，需登录）
2. 万方/维普（补充）
3. WebSearch site:edu.cn（开放资源）

### Agent协作策略

- 概念章节（1-2章）: 串行（后续依赖）
- 实证章节（3-5章）: 并行（独立研究）
- 综合章节（6章）: 串行（依赖前文）

---

## 🔄 版本历史

- **v1.0 (2026-04-23)**: 初始版本，完整工作流验证，成功产出8000字综述
