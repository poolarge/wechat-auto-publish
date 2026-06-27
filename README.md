# 公众号文章自动发布流水线 — 完整使用说明

## 项目概览

自动生成母婴科普公众号文章并推送到微信草稿箱。流程：**标题 → Gemini 写文章 → AC_AI 生成配图 → 彩虹糖排版 → 微信草稿箱**。

## 环境准备

### Python 版本

要求 Python 3.10+。

### 安装依赖包

```bash
pip install requests playwright markdown beautifulsoup4
```

| 包名 | 用途 | 哪个脚本用到 |
|------|------|-------------|
| `requests` | 调用 Gemini API 生成文章、调用微信 API 上传图片/创建草稿 | `gemini_article.py`、`wechat_publisher.py`、`check_ip.py` |
| `playwright` | 操控 Chromium 浏览器，自动登录 AC_AI 并生成配图 | `acai_image.py`、`auto_publish.py` |
| `markdown` | 将 Markdown 正文转为 HTML 结构 | `wechat_formatter.py` |
| `beautifulsoup4` | 解析 HTML 并注入彩虹糖主题内联样式 | `wechat_formatter.py` |

### Playwright 浏览器安装（必须）

`playwright` 安装完只是 Python 包，**还需要下载 Chromium 浏览器**，否则图片生成会失败：

```bash
playwright install chromium
```

这一步会下载约 150MB 的 Chromium 到 `~/.cache/ms-playwright/`。如果服务器没有图形界面，Playwright 会以 headless 模式运行，无需额外配置。

验证安装：
```bash
python3 -c "from playwright.sync_api import sync_playwright; print('OK')"
```

---

## 1. 替换 Gemini API Key

Gemini API 用于生成文章正文，key 存在 `.env` 文件。

**.env 文件（项目根目录）：**
```
GEMINI_API_KEY=你的新key
```

第 4 行 `GEMINI_API_KEY=` 后面换成你的 key 即可。获取地址：https://aistudio.google.com/apikey

备用模型链（`gemini_article.py` 第 96 行）：`gemini-3.5-flash` → `gemini-2.5-flash`，主模型挂了自动回退。

---

## 2. 替换公众号 AppID / Secret

微信公众号凭证同样在 `.env` 文件：

**.env 文件（项目根目录）：**
```
WECHAT_APPID=你的AppID
WECHAT_SECRET=你的AppSecret
WECHAT_AUTHOR=宝贝
```

| 字段 | 说明 |
|------|------|
| `WECHAT_APPID` | 公众号 AppID，在 mp.weixin.qq.com → 设置与开发 → 基本配置 获取 |
| `WECHAT_SECRET` | 公众号 AppSecret，同上页面生成 |
| `WECHAT_AUTHOR` | 文章作者名，微信限制 **8 字节**（中文 3 字节/字，最多 2 个汉字） |

**微信 IP 白名单**：`api.weixin.qq.com` 需在公众号后台配置 IP 白名单。`check_ip.py` 每天自动检查 IP 是否变化并提醒更新。

---

## 3. 替换文章提示词

文章风格和输出格式由 `gemini_article.py` 中的 `SYSTEM_PROMPT` 控制。

**文件：`gemini_article.py`，第 5-33 行**

```
SYSTEM_PROMPT = """你是一个专业的母婴科普写手...
（整段替换）
...封面图提示词：### 💡 封面图提示词，下一行写英文Pixar风格描述 --ar 5:2"""
```

换行业（比如写科技文章），改两处：

| 位置 | 行号 | 改什么 |
|------|------|--------|
| 角色设定 | 第 5 行 | `"你是一个专业的母婴科普写手"` → 换成你的领域 |
| 输出格式 | 第 7-29 行 | 配图要求、章节结构、参考文献格式等按需调整 |

如果是 minor 调整（比如改字数、温度），改这两处即可：

| 参数 | 文件:行号 | 说明 |
|------|-----------|------|
| 文章字数 | `gemini_article.py:31` | `800-1500字` |
| 创意度 | `gemini_article.py:104` | `"temperature": 0.8`（0=保守，1=放飞） |

---

## 4. 替换 AC_AI 图片服务 Token

AC_AI 的 JWT Token 约 31 天过期，存在于两个文件中：

| 文件 | 行号 | 变量 |
|------|------|------|
| `acai_image.py` | 第 9 行 | `TOKEN = 'eyJ...'` |
| `auto_publish.py` | 第 39 行 | `ACAI_TOKEN = "eyJ..."` |

**两个文件都要改，保持一致。**

获取新 Token：浏览器打开 https://acai.qianxianwanjia.com/ → 登录 → F12 Console → 输入：
```js
JSON.parse(localStorage.userStore).auth.token
```
把输出的 JWT 替换到上述两个位置。

---

## 5. 三种运行方式

### 5.1 单篇生成+推送

```bash
python3 auto_publish.py --topic "文章主题" --push
```

| 参数 | 作用 |
|------|------|
| `--topic "xxx"` | 文章主题 |
| `--push` | 生成后推送到草稿箱（不加则只生成不推送） |
| `--no-images` | 跳过图片生成 |
| `--output dir/` | 指定输出目录 |

### 5.2 已有手动文章只做图片+推送

把你的 `.md` 文章按 `test_format.md` 的格式写好（含 `[配图建议 N]` 块），然后：

```bash
python3 push_article.py 你的文章.md --push
```

### 5.3 批量跑题

```bash
python3 batch_publish.py          # 从头跑（自动跳过已完成）
python3 batch_publish.py --start 11  # 从第11篇继续
python3 batch_publish.py --retry-failed  # 重试失败的
python3 batch_publish.py --dry-run  # 预览不执行
```

标题列表在 `titles.txt`，一行一个。进度自动记录在 `batch_progress.json`，中断后重跑自动续传。

---

## 6. 项目文件地图

```
media/
├── .env                    # 🔑 Gemini Key + 微信凭证
├── .current_ip             # 当前公网 IP（自动维护）
│
├── auto_publish.py         # 🚀 主流水线：标题→文章→图→排版→推送
├── batch_publish.py        # 📋 批量工具：读取 titles.txt 逐篇跑 auto_publish
├── push_article.py         # ✍️  手动文章工具：已有 .md → 配图 → 推送
│
├── gemini_article.py       # 🧠 文章生成（Gemini API + SYSTEM_PROMPT）
├── acai_image.py           # 🎨 图片生成（Playwright 操作 AC_AI）
├── wechat_formatter.py     # 🎀 彩虹糖排版（Markdown → 微信HTML）
├── wechat_publisher.py     # 📤 微信 API（上传图片/创建草稿/群发）
│
├── check_ip.py             # 🌐 IP 变化检测（配合 cron）
├── titles.txt              # 📝 73个文章标题
├── batch_progress.json     # 📊 批量进度（自动生成）
│
└── output_YYYYMMDD_HHMMSS/ # 📁 每次运行的输出
    ├── article.md          # 原始 Markdown 文章
    ├── image_01.png        # 正文配图
    ├── image_02.png
    ├── image_03.png
    ├── cover.png           # 封面图
    └── article_wechat.html # 最终 HTML
```

---

## 7. 常见问题

**Q: 402 Insufficient Balance** — AC_AI 图片服务余额不足，去 acai.qianxianwanjia.com 充值。

**Q: Gemini 503 / 429** — API 过载或配额用完，脚本会自动回退到备用模型。免费版有每分钟/每天限额，批量跑时建议间隔 30 秒以上。

**Q: 微信推送失败** — 检查三件事：IP 是否在白名单（跑 `python3 check_ip.py`）、AppID/Secret 是否正确、Token 是否过期。

**Q: 图片生成卡住** — AC_AI 排队时可能等 5 分钟以上，脚本最多等 5 分钟后报错跳过。

**Q: 作者名报错** — 微信限制 8 字节，中文一个字 3 字节，`WECHAT_AUTHOR` 最多设 2 个汉字。
