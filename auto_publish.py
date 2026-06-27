#!/usr/bin/env python3
"""
Auto-publish pipeline: Topic → Gemini 3.5 Flash → AC_AI images → WeChat HTML → WeChat draft
========================================================================================

Usage:
  python3 auto_publish.py --topic "AI在自媒体创作中的应用"

Env vars:
  GEMINI_API_KEY      Google AI Studio API key (free tier)
  WECHAT_APPID        微信公众号 AppID (optional, for auto-publish)
  WECHAT_SECRET       微信公众号 AppSecret
  WECHAT_AUTHOR       文章作者名
"""
import json, os, re, sys, time, argparse, requests
from pathlib import Path
from datetime import datetime
from io import BytesIO

BASE_DIR = Path(__file__).parent

# ─── Config from env ───────────────────────────────────
# Load .env if exists
env_file = BASE_DIR / ".env"
if env_file.exists():
    for line in env_file.read_text().strip().split("\n"):
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip()
            if k not in os.environ:
                os.environ[k] = v

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
WECHAT_APPID = os.environ.get("WECHAT_APPID", "")
WECHAT_SECRET = os.environ.get("WECHAT_SECRET", "")
WECHAT_AUTHOR = os.environ.get("WECHAT_AUTHOR", "")

# ─── AC_AI auth (localStorage JWT) ─────────────────────
ACAI_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOjQxNjkzLCJzaWduIjoiMzhkOTE1Y2YzOWRjYzU2YzUyMzUwNDcwODRkNTE2NTMiLCJyb2xlIjoidXNlciIsImV4cCI6MTc4NDkzNTIyNiwibmJmIjoxNzgyMjU2ODI2LCJpYXQiOjE3ODIyNTY4MjZ9.2D0df-Gx21zV8CkuMTS2WV_LPgydDZs44u7rInxqz8g"

ACAI_LOCALSTORAGE = {"userStore": json.dumps({
    "auth": {"token": ACAI_TOKEN, "email": "", "phone": "18968996657", "role": "user", "registerTime": "2025-10-21 13:38:53"},
    "locales": "zh-CN", "balance": None, "useDomainIndex": 0, "lastDomainCount": 1, "colorMode": "auto",
    "info": {"id": 41693, "nickname": "注册用户Krd0v0", "email": "", "phone": "18968996657", "avatar": "b1", "hasPassword": True, "customAvatar": True, "oauthList": []},
    "_sysDarkMode": False, "sys": {"sCollapsed": False}, "openid": {}, "pdf": {}, "temp": {"noticeId": "1"},
    "localSet": {"sendKey": "enter"}, "invite": ""
})}


# ════════════════════════════════════════
# STEP 1: Gemini 3.5 Flash article
# ════════════════════════════════════════

ARTICLE_SYSTEM_PROMPT = """你是一个专业的中文自媒体写手，擅长撰写公众号文章。
要求：
1. 文章标题吸引人，长度15-25字
2. 正文800-1500字，用Markdown格式
3. 文章需要3-5个配图位置，每个位置用 [IMAGE:中文图片描述词] 标记
4. 图片描述词用中文，控制在100字以内，如 "一只可爱的橘猫坐在窗台上，阳光洒在毛上，温馨午后"
5. 描述词要简洁直接，包含核心元素（主体、场景、风格），不要过度描写
6. 文章结构：吸引眼球的标题 → 开头引发共鸣 → 主体2-3段干货 → 结尾总结
7. 语言风格通俗易懂、有温度、避免AI腔"""


def generate_article(topic: str, style_hint: str = "") -> dict:
    """Generate article via Gemini 3.5 Flash API. Returns {title, content_md, image_prompts}."""
    if not GEMINI_API_KEY:
        raise RuntimeError("Set GEMINI_API_KEY environment variable")

    prompt = f"请写一篇关于「{topic}」的公众号文章。"
    if style_hint:
        prompt += f" 风格要求：{style_hint}"

    print(f"\n{'='*50}")
    print(f"📝 STEP 1: Generating article via Gemini 3.5 Flash")
    print(f"   Topic: {topic}")
    print(f"{'='*50}")

    # Try 3.5 Flash first, fall back if overloaded
    models = ["gemini-3.5-flash", "gemini-2.5-flash", "gemini-2.0-flash-lite", "gemini-2.5-flash-lite"]
    data = None

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "systemInstruction": {"parts": [{"text": ARTICLE_SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 4096}
        }
        try:
            resp = requests.post(url, json=payload, timeout=90)
            data = resp.json()
        except Exception:
            continue

        if "error" not in data:
            if model != models[0]:
                print(f"   ⚠️  Fell back to {model}")
            break
        elif data["error"].get("code") == 503:
            print(f"   ⚠️  {model} overloaded, trying next...")
        else:
            raise RuntimeError(f"Gemini API error: {data['error']}")

    if data is None or "error" in data:
        raise RuntimeError(f"All Gemini models failed: {data.get('error') if data else 'no response'}")

    text = data["candidates"][0]["content"]["parts"][0]["text"]
    print(f"   ✅ Generated {len(text)} chars (via {model})")

    # Parse title
    title = topic
    title_match = re.search(r'##\s*标题[：:]\s*(.+)', text)
    if title_match:
        title = title_match.group(1).strip()
        text = text.replace(title_match.group(0), "").strip()

    # Extract image prompts
    image_prompts = re.findall(r'\[IMAGE:(.+?)\]', text)
    content_md = re.sub(r'\[IMAGE:[^\]]+\]\n?', '', text).strip()

    print(f"   Title: {title[:40]}...")
    print(f"   Image prompts: {len(image_prompts)}")

    return {"title": title, "content_markdown": content_md, "image_prompts": image_prompts}


# ════════════════════════════════════════
# STEP 2: AC_AI Banana image generation
# ════════════════════════════════════════

class AcaiImageGenerator:
    """Generate images via AC_AI Chat-香蕉-画图-Pro using Playwright."""

    def __init__(self):
        from playwright.sync_api import sync_playwright
        self._sync_playwright = sync_playwright
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    def start(self):
        self.playwright = self._sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=True, args=["--no-sandbox"])
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.page.goto("https://acai.qianxianwanjia.com/", wait_until="domcontentloaded", timeout=15000)
        self.page.wait_for_timeout(1000)
        self.page.evaluate("(d) => { for (const [k,v] of Object.entries(d)) localStorage.setItem(k,v); }", ACAI_LOCALSTORAGE)
        self.page.goto("https://acai.qianxianwanjia.com/chat", wait_until="domcontentloaded", timeout=15000)
        self.page.wait_for_timeout(5000)
        d = self.page.locator("text=我已知晓")
        if d.count() > 0: d.first.click(force=True); time.sleep(0.5)

    def generate(self, prompt: str, output_path: str = None) -> str:
        """Generate one image. Returns local file path."""
        if not self.page:
            self.start()

        # New conversation
        self.page.locator("text=新对话").first.click()
        self.page.wait_for_timeout(2500)

        # Ensure banana model
        banana = self.page.locator("button").filter(has_text="香蕉")
        if banana.count() > 0:
            pass  # Already correct model
        else:
            # Try to select it
            model_sel = self.page.locator("button").filter(has_text="Chat").first
            if model_sel.count() > 0:
                model_sel.click(force=True)
                self.page.wait_for_timeout(1000)
            opt = self.page.locator("text=Chat-香蕉-画图-Pro")
            if opt.count() > 0:
                opt.first.click()
                self.page.wait_for_timeout(1000)

        # Collect SSE
        sse_data = []
        self.page.on("response", lambda r: sse_data.append(r.text())
                     if "/api/chat/completions" in r.url and r.request.method == "POST" else None)

        # Send prompt (truncate if too long)
        if len(prompt) > 500:
            prompt = prompt[:497] + "..."
        textarea = self.page.locator("textarea").first
        textarea.fill(prompt)
        self.page.wait_for_timeout(300)
        self.page.locator("button").filter(has_text="发送").first.click()
        print(f"   → Sent: {prompt[:60]}...")

        # Wait for SSE with image URL
        img_url = None
        for i in range(60):
            self.page.wait_for_timeout(5000)
            if sse_data:
                body = sse_data[0]
                # Check for errors
                if '"error"' in body.lower() or 'failed' in body.lower():
                    # Extract error message
                    err_match = re.search(r'"message"\s*:\s*"([^"]+)"', body)
                    if err_match:
                        raise RuntimeError(f"Image generation failed: {err_match.group(1)}")
                    raise RuntimeError(f"Image generation failed: {body[:300]}")

                if "[DONE]" in body:
                    m = re.search(r"!\[image\]\((https?://[^)]+)\)", body)
                    if m:
                        img_url = m.group(1)
                        break
                if "skipped_mainline" in body and i == 0:
                    print(f"   ⏳ Queued...")

            # Also check for image appearing in DOM
            if i % 6 == 0 and i > 0:
                print(f"   {i*5}s waiting...")

        if not img_url:
            raise RuntimeError(f"No image after 5min. Last SSE: {sse_data[0][:300] if sse_data else 'none'}")

        # Download via browser context
        if not output_path:
            os.makedirs(str(BASE_DIR / "images"), exist_ok=True)
            output_path = str(BASE_DIR / "images" / f"gen_{int(time.time())}.png")

        dl = self.context.new_page()
        r = dl.goto(img_url, wait_until="networkidle", timeout=60000)
        if r and r.ok:
            with open(output_path, "wb") as f:
                f.write(r.body())
            print(f"   ✅ {output_path} ({len(r.body())} bytes)")
        else:
            raise RuntimeError(f"Download failed: HTTP {r.status if r else 'error'}")
        dl.close()
        return output_path

    def close(self):
        if self.browser: self.browser.close()
        if self.playwright: self.playwright.stop()


# ════════════════════════════════════════
# STEP 3: Markdown → WeChat HTML
# ════════════════════════════════════════

def format_wechat_html(content_md: str, title: str, image_paths: list = None) -> str:
    """Convert Markdown to WeChat-compatible HTML with 彩虹糖 theme."""
    from wechat_formatter import format_markdown
    return format_markdown(content_md, title)

# Kept for reference - old simplified formatter, replaced by wechat_formatter
def _format_wechat_html_simple(content_md: str, title: str, image_paths: list = None) -> str:
    """Convert Markdown to WeChat-compatible HTML with inline styles."""
    html = content_md

    # Headers
    html = re.sub(r"^### (.+)$", r'<h3 style="font-size:18px;font-weight:bold;color:#333;margin:20px 0 10px;">\1</h3>', html, flags=re.MULTILINE)
    html = re.sub(r"^## (.+)$", r'<h2 style="font-size:20px;font-weight:bold;color:#222;margin:24px 0 12px;">\1</h2>', html, flags=re.MULTILINE)

    # Bold / italic
    html = re.sub(r"\*\*(.+?)\*\*", r'<strong>\1</strong>', html)
    html = re.sub(r"\*(.+?)\*", r'<em>\1</em>', html)

    # Paragraphs
    parts = html.split("\n\n")
    out = []
    for p in parts:
        p = p.strip()
        if not p: continue
        if p.startswith("<h"):
            out.append(p)
        else:
            p_clean = p.replace("\n", "<br/>")
            out.append(f'<p style="font-size:16px;line-height:1.8;color:#3f3f3f;margin:0 0 20px;letter-spacing:0.5px;">{p_clean}</p>')

    body = "\n".join(out)

    # Insert images if provided
    if image_paths:
        for img_path in image_paths:
            # Placeholder insertion - in real use, images would be uploaded to WeChat CDN first
            body += f'\n<!-- IMAGE_PLACEHOLDER: {img_path} -->'

    return f"""<section style="padding:10px 0;">
<h1 style="font-size:22px;font-weight:bold;color:#1a1a1a;text-align:center;margin:10px 0 30px;line-height:1.4;">{title}</h1>
{body}
</section>"""


# ════════════════════════════════════════
# STEP 4: WeChat Official Account
# ════════════════════════════════════════

class WeChatPublisher:
    BASE = "https://api.weixin.qq.com/cgi-bin"

    def __init__(self, appid: str, secret: str, author: str = ""):
        self.appid = appid
        self.secret = secret
        self.author = author
        self._token = None
        self._token_expires = 0

    def _get_token(self) -> str:
        now = time.time()
        if self._token and now < self._token_expires - 300:
            return self._token
        resp = requests.get(f"{self.BASE}/token", params={
            "grant_type": "client_credential", "appid": self.appid, "secret": self.secret
        }, timeout=10).json()
        if "access_token" not in resp:
            raise RuntimeError(f"Token failed: {resp}")
        self._token = resp["access_token"]
        self._token_expires = now + resp.get("expires_in", 7200)
        return self._token

    def upload_image(self, path: str) -> str:
        """Upload body image → WeChat CDN URL."""
        token = self._get_token()
        with open(path, "rb") as f:
            resp = requests.post(f"{self.BASE}/media/uploadimg?access_token={token}",
                                 files={"media": f}, timeout=30).json()
        if "url" in resp: return resp["url"]
        raise RuntimeError(f"Upload image failed: {resp}")

    def upload_thumb(self, path: str) -> str:
        """Upload cover → permanent material media_id."""
        token = self._get_token()
        with open(path, "rb") as f:
            resp = requests.post(f"{self.BASE}/material/add_material?access_token={token}&type=image",
                                 files={"media": f}, timeout=30).json()
        if "media_id" in resp: return resp["media_id"]
        raise RuntimeError(f"Upload thumb failed: {resp}")

    def create_draft(self, title: str, html: str, thumb_id: str, digest: str = "") -> str:
        """Create draft → media_id."""
        payload = json.dumps({
            "articles": [{
                "title": title[:64], "author": self.author,
                "digest": digest[:128], "content": html,
                "thumb_media_id": thumb_id,
                "need_open_comment": 0, "only_fans_can_comment": 0
            }]
        }, ensure_ascii=False)
        resp = requests.post(
            f"{self.BASE}/draft/add?access_token={self._get_token()}",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=30
        ).json()
        if "media_id" in resp: return resp["media_id"]
        raise RuntimeError(f"Draft failed: {resp}")

    def mass_send(self, draft_id: str) -> dict:
        """Group send (群发) to all followers. Requires verified service account."""
        resp = requests.post(f"{self.BASE}/message/mass/sendall?access_token={self._get_token()}", json={
            "filter": {"is_to_all": True},
            "mpnews": {"media_id": draft_id},
            "msgtype": "mpnews",
            "send_ignore_reprint": 0
        }, timeout=30).json()
        if resp.get("errcode") == 0: return resp
        raise RuntimeError(f"Mass send failed: {resp}")

    def free_publish(self, draft_id: str) -> dict:
        """Publish without notification (发布). Does NOT consume daily quota."""
        payload = json.dumps({"media_id": draft_id}, ensure_ascii=False)
        resp = requests.post(
            f"{self.BASE}/freepublish/submit?access_token={self._get_token()}",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=30
        ).json()
        if resp.get("errcode") == 0:
            return resp
        raise RuntimeError(f"Free publish failed: {resp}")


# ════════════════════════════════════════
# Main Pipeline
# ════════════════════════════════════════

def run(topic: str, output_dir: str = None, gen_images: bool = True, push_wechat: bool = False):
    """
    Full pipeline:
    topic → Gemini article → AC_AI images → WeChat HTML → (optional) WeChat draft
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = Path(output_dir or BASE_DIR / f"output_{ts}")
    out.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*60}")
    print(f"🚀 Auto-publish pipeline")
    print(f"   Topic: {topic}")
    print(f"   Output: {out}")
    print(f"{'='*60}")

    # Step 1: Generate article
    from gemini_article import generate as gemini_generate
    article = gemini_generate(topic)

    (out / "article.md").write_text(f"# {article['title']}\n\n{article['content_markdown']}")
    (out / "image_prompts.txt").write_text("\n".join(article["image_prompts"]))
    if article.get("cover_prompt"):
        (out / "cover_prompt.txt").write_text(article["cover_prompt"])
    print(f"\n📄 Article saved to {out / 'article.md'}")

    # Step 2: Generate images
    images = []
    cover_image = None

    if gen_images:
        gen = AcaiImageGenerator()
        try:
            # Generate body images
            for i, prompt in enumerate(article["image_prompts"]):
                print(f"\n   Body image {i+1}/{len(article['image_prompts'])}")
                try:
                    path = gen.generate(prompt, str(out / f"image_{i+1:02d}.png"))
                    images.append(path)
                except Exception as e:
                    print(f"   ⚠️  Failed: {e}")

            # Generate cover image
            if article.get("cover_prompt"):
                print(f"\n   🎨 Cover image")
                try:
                    cover_image = gen.generate(article["cover_prompt"], str(out / "cover.png"))
                except Exception as e:
                    print(f"   ⚠️  Cover failed: {e}")

            print(f"\n   ✅ {len(images)} body + {1 if cover_image else 0} cover images")
        finally:
            gen.close()

    # Step 3: Format to WeChat HTML
    print(f"\n{'='*50}")
    print(f"📄 STEP 3: Formatting WeChat HTML")
    print(f"{'='*50}")

    html = format_wechat_html(article["content_markdown"], "", images)
    html_path = out / "article_wechat.html"
    html_path.write_text(html)
    print(f"   ✅ {html_path}")

    # Step 4: Push to WeChat (optional)
    if push_wechat:
        print(f"\n{'='*50}")
        print(f"📤 STEP 4: Publishing to WeChat")
        print(f"{'='*50}")

        if not (WECHAT_APPID and WECHAT_SECRET):
            print("   ⚠️  Set WECHAT_APPID, WECHAT_SECRET env vars")
        else:
            pub = WeChatPublisher(WECHAT_APPID, WECHAT_SECRET, WECHAT_AUTHOR)
            # Upload body images and replace placeholders
            for i, img_path in enumerate(images):
                url = pub.upload_image(img_path)
                html = html.replace(f"<!-- IMAGE_{i} -->",
                                    f'<img src="{url}" style="display:block;width:100%%;max-width:100%%;height:auto;margin:24px auto;border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.1)"/>')

            # Upload cover
            cover_path = cover_image or (images[0] if images else None)
            if not cover_path:
                print("   ⚠️  No cover image available")
            else:
                thumb_id = pub.upload_thumb(cover_path)
                draft_id = pub.create_draft(article["title"], html, thumb_id)
                print(f"   ✅ 已推送到草稿箱")

    print(f"\n{'='*60}")
    print(f"✅ Pipeline complete!")
    print(f"   Output: {out}")
    print(f"   Article: {article['title']}")
    print(f"   Images: {len(images)}")
    print(f"{'='*60}")
    return out


# ════════════════════════════════════════
# CLI
# ════════════════════════════════════════

def push_only(output_dir: str):
    """Push existing article + images to WeChat without regenerating."""
    out = Path(output_dir)
    if not out.exists():
        raise RuntimeError(f"Output directory not found: {out}")

    # Read article
    article_path = out / "article.md"
    if not article_path.exists():
        raise RuntimeError(f"article.md not found in {out}")
    content_raw = article_path.read_text()
    # Extract title from markdown
    title = content_raw.split("\n")[0].replace("# ", "").strip()
    content_md = "\n".join(content_raw.split("\n")[1:]).strip()

    # Find images
    images = sorted(out.glob("image_*.png"))
    if not images:
        raise RuntimeError(f"No image_*.png found in {out}")
    images = [str(p) for p in images]

    print(f"Title: {title}")
    print(f"Images: {len(images)}")

    # Format
    html = format_wechat_html(content_md, title, images)

    # Push
    pub = WeChatPublisher(WECHAT_APPID, WECHAT_SECRET, WECHAT_AUTHOR)
    for i, img_path in enumerate(images):
        url = pub.upload_image(img_path)
        html = html.replace(f"<!-- IMAGE_PLACEHOLDER: {img_path} -->",
                            f'<img src="{url}" style="max-width:100%;display:block;margin:16px auto;"/>')
        print(f"   Body image {i+1}/{len(images)} uploaded")

    thumb_id = pub.upload_thumb(images[0])
    draft_id = pub.create_draft(title, html, thumb_id)
    print(f"✅ 已推送到草稿箱")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Auto-publish to WeChat & social media")
    parser.add_argument("--topic", help="Article topic")
    parser.add_argument("--output", help="Output directory")
    parser.add_argument("--no-images", action="store_true", help="Skip image generation")
    parser.add_argument("--push", action="store_true", help="Push to WeChat after generation")
    parser.add_argument("--push-only", help="Push existing output directory to WeChat")
    args = parser.parse_args()

    if args.push_only:
        push_only(args.push_only)
    elif args.topic:
        run(args.topic, args.output, gen_images=not args.no_images, push_wechat=args.push)
    else:
        parser.print_help()
