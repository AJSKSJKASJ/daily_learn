# 工科生自救 · 每日一条（全云端 GitHub Actions）

每天北京时间 07:30 自动生成一页日报 + 推送微信。不需要开电脑，不需要本地服务器。

- 每天固定：🩺 工科生自救（1 个今天就能做的微行动 + 一句催促）
- 按星期轮值：周一 安全防坑 / 周二 健康调养 / 周三 生活黑客 / 周四 安全常识 / 周五 周末特辑 / 周六 生活微调 / 周日 生活微调（心理/社会现象）
- 每页结尾：✅ 今日微任务（1 分钟）

## 文件结构

| 文件 | 作用 | 什么时候改 |
|---|---|---|
| `topics.json` | **选题池**（自助/健康/黑客等文案，按顺序轮换） | 想换选题、改措辞 → 只改这里 |
| `daily_push.py` | 主程序：选题 → 组装 → 生成页面 → 推送 | 一般不用动 |
| `.github/workflows/daily.yml` | Actions 定时任务 | 改推送时间、手动触发 |
| `config.example.json` | 配置模板 | 首次部署时填 |
| `docs/` | 生成结果（不要手改，会被覆盖） | — |

## 一、10 分钟上线（在 GitHub 网页操作）

1. **新建仓库**：GitHub → New repository → 名字随意（如 `gongke-daily`）→ **Public** → 创建。
2. **上传文件**：把本目录全部内容拖进仓库页面（Add file → Upload files，或 git push）。`.github/` 隐藏目录也要上传。
3. **打开 Actions**：仓库 → Settings → Actions → General → Workflow permissions 选 **Read and write permissions** → Save。
4. **配推送密钥**：仓库 → Settings → Secrets and variables → Actions → New repository secret：
   - Name：`PUSH_API`
   - Secret：你的 PushPlus token（<https://www.pushplus.plus/> 微信扫码登录后复制）
5. **配页面地址**（可选，让推送里带全文链接）：同一页 Variables → New repository variable：
   - Name：`GHPAGES_BASE`
   - Value：`https://<你的用户名>.github.io/<仓库名>`
6. **第一页发布**：仓库 → Settings → Pages → Build and deployment → Source 选 **Deploy from a branch** → Branch 选 `gh-pages` / root → Save。
7. **手动跑一次测试**：仓库 → Actions → 左侧 `daily-push` → Run workflow。
8. 等 1–2 分钟，微信收到推送、`gh-pages` 页出现 → 查看 `https://<用户名>.github.io/<仓库名>/`。

> 首次运行前 `gh-pages` 分支还不存在，Pages 那一步可以等第一次运行后再设，或直接选 “GitHub Actions” 源（本工作流已含发布步骤）。

## 二、改推送时间

编辑 `.github/workflows/daily.yml` 里的 `cron`（UTC 时间，比北京时间早 8 小时）：

| 想要北京时间 | cron |
|---|---|
| 07:30 | `30 23 * * *`（前一天） |
| 22:00 | `0 14 * * *` |
| 08:00 | `0 0 * * *` |

改完提交即可，下一次定时生效。

## 三、改选题（最常做的事）

`topics.json` 里每个池子是一组条目，每天按顺序取一条，同一池子 10 天内不重复。想换内容：

- **换一句文案**：直接改 `title` / `body` / `task` / `humor`；
- **加一条新选题**：复制一条，改 `id`（唯一即可）、文案，插到池子里；
- **调整轮换**：删掉不想再出现的条目即可。

**改数字前先看事实闸门**：正文里出现的任何数字，必须先在 `daily_push.py` 的 `FACTS` 里登记（防止“编数字”）。没登记的数字会让运行直接报错——这是故意的安全网。

想换选题方向（例如“健康”改成“心理”）时，只改 `topics.json` 的池子名与 `CAT_POOL` 映射即可，页面模板不动。

## 四、本地预览（可选）

```bash
python daily_push.py --offline --out _preview   # 不联网，纯选题池
python daily_push.py --date 2026-12-09 --no-push
```

打开 `_preview/daily/2026-12-09.html` 即可看到当天页面。

## 五、内容安全

- 急救/医疗/法律类内容只用权威来源（中国红十字会、国家卫健委、公安部反诈宣传等），页面结尾固定标注 `*仅作日常参考，紧急情况请直接拨打 120/110*`。
- 联网抓到的是“信号”，只取标题并抹掉数字，正文永远来自选题池，避免二手信息里的数字混入。
- 生活黑客条目全部按宿舍可复现条件写，不涉及烤箱、大型工具。

## 六、常见问题

- **没收到推送**：看 Actions 日志里 `PushPlus →` 那行；大多是 token 没配或过期。
- **定时没跑**：GitHub 免费 cron 延迟 5–15 分钟是正常的；仓库连续 60 天无提交会暂停定时，工作流每天提交 `docs/` 正好保持活跃。
- **页面 404**：Pages 源没选 `gh-pages`，或第一次运行还没生成分支。
- **`docs/` 冲突**：不要手动改 `docs/`，它是生成物。
