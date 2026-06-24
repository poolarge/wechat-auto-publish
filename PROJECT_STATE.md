# 项目状态交接 — 2026-06-24

## 项目目标
生成公众号文章 → 自动配图 → 排版 → 推送到公众号草稿箱

## 当前可用命令

```bash
# 只生成文章+图片+排版（不推微信）
python3 auto_publish.py --topic "你的主题"

# 全自动：文章+图片+排版+推送到公众号草稿箱
python3 auto_publish.py --topic "你的主题" --push

# 只生成文章（跳过图片）
python3 auto_publish.py --topic "你的主题" --no-images

# 检查 IP 是否变化
python3 check_ip.py
```

## 关键文件

| 文件 | 用途 |
|------|------|
| `auto_publish.py` | 主 pipeline |
| `acai_image.py` | AC_AI 图片生成模块（独立可用） |
| `check_ip.py` | IP 变化检测 |
| `.env` | 密钥配置（勿提交） |
| `.current_ip` | 当前 IP 快照 |
| `output_*/` | 输出目录 |

## 环境凭证

所有凭证在 `.env` 文件中：
- `GEMINI_API_KEY` — Google AI Studio 免费 API Key
- `WECHAT_APPID` / `WECHAT_SECRET` — 公众号宝贝先锋
- `WECHAT_AUTHOR` — "宝贝"（注意：8字节限制，中文最多2字）

## 已跑通的技术细节

### 1. 文章生成（Gemini）
- 优先用 `gemini-3.5-flash`，过载自动回退 `gemini-2.5-flash`
- HTTP 直连 API，不需要 SDK
- 免费层 ~1500 次/天
- System prompt 在 `ARTICLE_SYSTEM_PROMPT` 变量中

### 2. 图片生成（AC_AI Chat-香蕉-画图-Pro）
- 鉴权：localStorage JWT → Playwright 注入 → SPA 识别登录态
- Token: `eyJhbGciOiJIUzI1NiIs...` (有效期约31天，截止 ~2026-07-25)
- 账号: 18968996657
- API: `POST /api/chat/completions` (SSE 流式响应)
- 响应格式: `data: {"type":"string","data":"![image](url)"}`
- 图片下载: 需 Playwright 浏览器上下文（防盗链）
- 成本: 1 积分/张
- 启动浏览器 + 注入 = `AcaiImageGenerator.start()`
- Token 过期需重新从浏览器提取 localStorage

### 3. 微信排版
- Markdown → 内联 HTML
- 不支持 class/style 标签，全部内联

### 4. 微信草稿 API
- AppID: wxf110432c7c5a913a
- IP 白名单: 218.71.41.88（已配置）
- API 流程: token → upload cover (add_material) → create draft (draft/add)
- **不要传 pic_crop 参数**（会报错）
- **作者名限制 8 字节**（中文 3 字节/字，最多 2 字）
- 群发: `message/mass/sendall`（订阅号 1 次/天）

### 5. 网络注意
- 宿主机有 V2RayA（GFW 列表模式），只代理被墙网站
- `api.weixin.qq.com` 不走代理（中国服务）
- IP 检查用国内服务（myip.ipip.net），否则会拿到代理出口 IP

## 已修复的 Bug

1. **中文 `\uXXXX` 问题** — `wechat_publisher.py` 用 `ensure_ascii=False` + 手动 UTF-8 编码
2. **图片假成功** — `acai_image.py` 不再从页面 DOM 找图（会找到历史老图），改为只信 SSE 响应
3. **作者名超长** — 中文 3 字节/字，微信限 8 字节，最多 2 个中文字
4. **封面裁剪** — 不传 `pic_crop` 参数，让微信自动处理

## 模块拆分

| 文件 | 功能 | 独立运行 |
|---|---|---|
| `gemini_article.py` | Gemini 文章生成 | ✅ `python3 gemini_article.py "主题"` |
| `acai_image.py` | AC_AI 图片生成 | ✅ `python3 acai_image.py` |
| `wechat_publisher.py` | 微信草稿/群发 | ✅ 需 env vars |
| `auto_publish.py` | 主 pipeline | ✅ 编排上述三个模块 |

## 已知问题

1. **Gemini 3.5 Flash 偶尔过载** — 自动回退到 2.5 Flash
2. **AC_AI 图片偶尔排队** — 代码处理 SSE 等待，最多等 5 分钟
3. **AC_AI Token 会过期** — 约 31 天
4. **IP 可能变化** — cron 每天 9:07 检查
5. **图片提示词必须短** — Gemini 用中文提示词，≤100 字

## 重新登录 AC_AI 的方法

当 Token 过期时：
1. 在图形界面浏览器打开 https://acai.qianxianwanjia.com 登录
2. F12 → Console → 粘贴执行:
```javascript
console.log(JSON.stringify({localStorage: {...localStorage}}));
```
3. 复制输出中的 `userStore` → `auth` → `token`
4. 更新 `auto_publish.py` 和 `acai_image.py` 中的 `TOKEN` 变量

## 下次继续时要做的

1. 测试完整 `--push` 流程（上次图片生成超时中断了）
2. 配置 raphael-publish 彩虹糖主题的内联样式
3. 考虑头条、小红书等其他平台分发
4. 微信群发 API 测试（草稿 → 群发）

## Python 环境

- 主 Python: `/home/linuxbrew/.linuxbrew/bin/python3` (3.14)
- 系统 Python 3.8 有 OpenSSL 问题，不要用
- 关键包: playwright, requests, opencv-python
