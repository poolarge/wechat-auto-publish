# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

微信公众号母婴科普文章自动生成与发布流水线。从标题到草稿箱，全自动化。

## Core command

```bash
python3 auto_publish.py --topic "文章主题"        # 生成文章+图片+排版
python3 auto_publish.py --topic "文章主题" --push  # 生成并推送到草稿箱
python3 auto_publish.py --push-only output_xxx/     # 把已有输出推送到草稿箱
```

## Python environment

必须用 `/home/linuxbrew/.linuxbrew/bin/python3` (3.14)。系统自带的 `python` (3.8) 有 OpenSSL 兼容问题，不可用。

## Pipeline flow

1. **文章生成** — `gemini_article.py` 调用 Gemini 3.5 Flash API，自动回退 2.5 Flash
2. **图片生成** — `acai_image.py` 用 Playwright 操作 AC_AI Chat-香蕉-画图-Pro，浏览器 headless 模式，需注入 localStorage JWT
3. **排版** — `wechat_formatter.py` 移植自 raphael-publish 彩虹糖主题，Markdown → 微信内联 HTML
4. **推送** — `wechat_publisher.py` 调微信 API 推到草稿箱（不自动群发）

## Key constraints

- **微信 IP 白名单**: `api.weixin.qq.com` 需白名单，当前 IP 见 `.current_ip`。`check_ip.py` 每天 9:07 检查变化
- **V2Ray**: 宿主机有 V2RayA（GFW 列表模式），只代理被墙网站。`api.weixin.qq.com` 是国内服务，不走代理。但用国外 IP 检测服务会拿到代理出口 IP，必须用国内服务（如 `myip.ipip.net`）
- **AC_AI Token**: JWT 存在 localStorage，约 31 天过期。过期需从浏览器登录页 F12 Console 提取 `localStorage.userStore` 中的 `auth.token`
- **中文 JSON**: 微信 API 的 JSON payload 必须 `ensure_ascii=False` + 手动 UTF-8 编码，否则中文变 `\uXXXX`
- **作者名**: 微信限制 8 字节，中文 3 字节/字，最多 2 字
- **配图比例**: 正文 9:16 竖图，封面 5:2 横图

## Article format

Gemini 生成的母婴科普文章格式（参照 `test_format.md`）：

- 第一行标题（15-25字）
- 开篇引子 → `[配图建议 N]` 块 → 正文（`###` / `####`）→ `### 结语` → `### 📚 参考文献` → `### 🔍 检索关键字` → `### 💡 封面图提示词`
- `[配图建议 N]` 块包含 `* **位置**：` 和 `* **画面内容**：`，解析器提取画面内容为图片生成提示词

## Credentials

所有凭证在 `.env` 文件。`push_article.py` 处理手动撰写的 `.md` 文章。
