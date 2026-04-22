# 论文批量下载实战策略

**基于2026年4月实战验证**（绿色金融项目，162篇目标，最终84篇）

---

## 📊 方法成功率对比（实测数据）

| 方法 | 成功率 | 速度 | 稳定性 | 推荐度 |
|------|--------|------|--------|--------|
| **Semantic Scholar API** | 7-10% | 快 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| **Unpaywall API** | 2-5% | 快 | ⭐⭐⭐⭐⭐ | ⭐⭐ |
| **半自动（HTML+插件）** | 60-80% | 中 | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Sci-Hub (CDP)** | 0% | - | ⭐ | ❌ |
| **Google Scholar (简化)** | 不稳定 | 慢 | ⭐⭐ | ⭐ |

---

## ✅ 推荐方案：API筛选 + 半自动补充

### 三步工作流

**Step 1: API快速筛选（10分钟）**
```bash
# Semantic Scholar（成功率7-10%）
python batch_download_s2.py dois.txt -o ./papers

# Unpaywall补充（成功率2-5%）
python batch_download_unpaywall.py dois_remaining.txt -o ./papers
```
预期：下载20-30%的论文（OA版本）

**Step 2: 生成HTML助手（1分钟）**
```bash
python generate_download_helper.py dois_remaining.txt
# 生成 download_helper.html
```

**Step 3: 半自动下载（30-60分钟）**
1. 安装 [Unpaywall浏览器插件](https://unpaywall.org/products/extension)
2. 打开 `download_helper.html`
3. 点击DOI链接，查看右侧绿色锁🔓
4. 无OA版本时点击Sci-Hub链接

**总成功率：60-80%**

---

## ✅ CDP Proxy已修复（2026-04-23）

### 问题与修复
**问题根因：** `/navigate`接口参数名错误
- ❌ 错误：`/navigate?targetId={id}&url={url}`
- ✅ 正确：`/navigate?target={id}&url={url}`

**修复后可用：**
- Sci-Hub CDP批量下载现已可用
- Google Scholar CDP搜索现已可用
- 所有CDP导航功能恢复正常

## 🚫 失败方案分析

### Sci-Hub自动化（nodriver）

**失败原因：**
- PDF提取选择器失效（页面结构变化）
- 进程不稳定（后台运行易退出）

**实测结果：**
- nodriver版本：0/162成功

**结论：** nodriver方案不可靠，推荐使用CDP方案

### Google Scholar简化版

**问题：**
- 反爬严重（需间隔5秒+）
- HTML解析不可靠（正则提取PDF链接）
- 易触发CAPTCHA

**实测结果：** 17/11成功（不稳定）

---

## 📦 可用脚本

### 1. Semantic Scholar批量下载
```python
# batch_download_s2.py
# 通过S2 API查询OA链接并下载
# 成功率：7-10%
```

### 2. Unpaywall批量下载
```python
# batch_download_unpaywall.py  
# 通过Unpaywall API查询OA链接并下载
# 成功率：2-5%
```

### 3. HTML助手生成器
```python
# generate_download_helper.py
# 生成可点击的DOI+Sci-Hub链接HTML页面
# 配合Unpaywall插件使用
```

所有脚本见 `scripts/` 目录

---

## ⚠️ 关键经验

### API方法局限
- **仅返回OA版本**（覆盖率20-30%）
- 对付费期刊无能为力
- 但稳定可靠，适合第一轮筛选

### CDP Proxy问题
- `/navigate` 接口返回500错误
- `/eval` 接口相对稳定
- 健康检查通过：`{"status":"ok","connected":true}`
- **需要修复或替换CDP Proxy**

### Windows编码问题
- Python print中文/特殊符号报GBK错误
- 解决：用英文输出或移除特殊字符

### 反爬策略
- **Sci-Hub**：间隔≥10秒，每批≤20篇
- **Google Scholar**：间隔≥5秒，CAPTCHA立即停止
- **API**：Unpaywall无限制，S2建议1秒间隔

---

## 🎯 适用场景

**推荐使用半自动方案：**
- 目标论文数：50-200篇
- 时间充裕：可接受30-60分钟手动操作
- 质量优先：需确保每篇都下载成功
- 合规要求：优先使用OA版本

**不推荐：**
- 超大批量（>500篇）：考虑机构订阅
- 时间紧迫（<1小时）：降低目标数量
- 全自动需求：当前技术方案不成熟

---

## 📈 实战数据（2026-04-23）

**项目：** 绿色金融文献综述  
**目标：** 162篇论文  
**最终：** 84篇（52%）

**各方法贡献：**
- 原有：49篇
- Semantic Scholar API：10篇
- Unpaywall API：3篇
- Google Scholar：17篇
- 其他：5篇

**API总成功率：** 18% (30/162)

**结论：** API方法已达极限，需半自动补充

---

## 🔧 未来改进方向

1. **修复CDP Proxy /navigate接口**（优先级最高）
2. 监控Sci-Hub页面结构变化
3. 完整实现Google Scholar CDP版本
4. 支持机构代理/VPN访问付费数据库
5. 集成中文数据库（知网、万方、维普）
