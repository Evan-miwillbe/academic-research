# CDP Proxy /navigate 接口修复记录

**修复日期**: 2026-04-23  
**问题**: `/navigate` 接口返回 HTTP 500 错误  
**根本原因**: 参数名错误

---

## 问题现象

```bash
# 错误用法（导致500错误）
curl "http://localhost:3456/navigate?targetId=xxx&url=https://example.com"

# 错误信息
{"error":"attach 失败: {\"code\":-32602,\"message\":\"Invalid parameters\",\"data\":\"Failed to deseri..."}
```

---

## 根本原因

查看 CDP Proxy 源码（`~/.claude/skills/web-access/scripts/cdp-proxy.mjs` 第308-316行）：

```javascript
else if (pathname === '/navigate') {
  const sid = await ensureSession(q.target);  // ← 期望参数名是 target
  const resp = await sendCDP('Page.navigate', { url: q.url }, sid);
  
  await waitForLoad(sid);
  
  res.end(JSON.stringify(resp.result));
}
```

**问题**: 代码期望的参数名是 `target`，而不是 `targetId`。

当传递 `targetId` 时，`q.target` 为 `undefined`，导致 `ensureSession(undefined)` 调用失败，触发 CDP 的 "Invalid parameters - mandatory field missing" 错误。

---

## 正确用法

```bash
# 1. 创建新tab
curl "http://localhost:3456/new?url=https://example.com"
# 返回: {"targetId":"A613CBD74EC6D1A1364FAB6B81094304"}

# 2. 导航到新URL（使用正确参数名 target）
curl "http://localhost:3456/navigate?target=A613CBD74EC6D1A1364FAB6B81094304&url=https://www.baidu.com"
# 返回: {"frameId":"A613CBD74EC6D1A1364FAB6B81094304","loaderId":"F38417C60841714AEED2206291184FB3"}

# 3. 验证导航成功
curl "http://localhost:3456/info?target=A613CBD74EC6D1A1364FAB6B81094304"
# 返回: {"title":"百度一下，你就知道","url":"https://www.baidu.com/","ready":"complete"}

# 4. 关闭tab
curl "http://localhost:3456/close?target=A613CBD74EC6D1A1364FAB6B81094304"
# 返回: {"success":true}
```

---

## 所有端点的正确参数名

| 端点 | 参数名 | 示例 |
|------|--------|------|
| `/new` | `url` | `/new?url=https://example.com` |
| `/navigate` | `target`, `url` | `/navigate?target=xxx&url=https://example.com` |
| `/close` | `target` | `/close?target=xxx` |
| `/back` | `target` | `/back?target=xxx` |
| `/info` | `target` | `/info?target=xxx` |
| `/eval` | `target` | `/eval?target=xxx` (POST body=JS) |
| `/click` | `target` | `/click?target=xxx` (POST body=selector) |
| `/clickAt` | `target` | `/clickAt?target=xxx` (POST body=selector) |
| `/scroll` | `target`, `y`, `direction` | `/scroll?target=xxx&y=3000` |
| `/screenshot` | `target`, `file` | `/screenshot?target=xxx&file=/tmp/shot.png` |

**关键规则**: 所有需要指定tab的端点，参数名都是 `target`，不是 `targetId`。

---

## 影响范围

修复后，以下功能恢复正常：

1. ✅ Sci-Hub CDP 批量下载
2. ✅ Google Scholar CDP 搜索
3. ✅ 所有需要页面导航的 CDP 操作

---

## 经验教训

1. **参数名不一致**: `/new` 返回 `targetId`，但其他端点期望 `target`
2. **错误信息误导**: "Invalid parameters" 让人以为是参数格式问题，实际是参数名错误
3. **文档缺失**: CDP Proxy 根端点的文档只列出了端点路径，没有详细说明参数名

---

## 更新清单

- [x] 修复验证通过
- [x] 更新 `battle-tested/README.md`
- [x] 更新 `battle-tested/DOWNLOAD_STRATEGIES.md`
- [x] 创建本修复记录文档
- [ ] 更新相关 Python 脚本中的 CDP 调用（如有）
- [ ] 更新 `web-access` skill 的 CDP 使用示例（如有）

---

## 参考

- CDP Proxy 源码: `~/.claude/skills/web-access/scripts/cdp-proxy.mjs`
- Chrome DevTools Protocol 文档: https://chromedevtools.github.io/devtools-protocol/
