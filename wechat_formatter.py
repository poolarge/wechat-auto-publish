#!/usr/bin/env python3
"""
WeChat HTML formatter — Markdown → 彩虹糖主题 HTML.
Ported from raphael-publish (github.com/liuxiaopai-ai/raphael-publish).
"""
import re
import markdown
from bs4 import BeautifulSoup

# ─── 彩虹糖 (Pastel / Rainbow Candy) theme ──────────────────────
RAINBOW_CANDY = {
    "id": "pastel",
    "name": "彩虹糖",
    "styles": {
        "container": "max-width:100%;margin:0 auto;padding:24px 20px 48px 20px;"
                     "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;"
                     "font-size:16px;line-height:1.75;color:#4a4a5a;background-color:#fefcf8;word-wrap:break-word",
        "h1": "font-size:32px;font-weight:700;color:#e07a94;line-height:1.3;margin:38px 0 16px;letter-spacing:-0.015em",
        "h2": "font-size:26px;font-weight:600;color:#7ab8d0;line-height:1.35;margin:32px 0 16px",
        "h3": "font-size:21px;font-weight:600;color:#85b882;line-height:1.4;margin:28px 0 14px",
        "h4": "font-size:18px;font-weight:600;color:#d4a76a;line-height:1.4;margin:24px 0 12px",
        "p": "margin:18px 0;line-height:1.75;color:#4a4a5a",
        "strong": "font-weight:700;color:#e07a94",
        "em": "font-style:italic;color:#9b8ec4",
        "a": "color:#7ab8d0;text-decoration:none;border-bottom:1px solid rgba(122,184,208,0.4);padding-bottom:1px",
        "ul": "margin:16px 0;padding-left:28px",
        "ol": "margin:16px 0;padding-left:28px",
        "li": "margin:8px 0;line-height:1.75;color:#4a4a5a",
        "blockquote": "margin:24px 0;padding:16px 20px;background-color:#f0ecff;"
                       "border-left:4px solid #b8a9e0;color:#5a5a6a;border-radius:12px",
        "code": "font-family:'SF Mono',Consolas,monospace;padding:3px 6px;"
                "background-color:#fff0f3;color:#e07a94;border-radius:6px;font-size:12px;line-height:1.5",
        "pre": "margin:24px 0;padding:20px;background-color:#f0f7ff;border-radius:12px;"
               "overflow-x:auto;font-size:12px;line-height:1.5",
        "hr": "margin:36px auto;border:none;height:2px;"
              "background:linear-gradient(90deg,#e07a94,#7ab8d0,#85b882,#d4a76a);width:100%;border-radius:2px",
        "img": "max-width:100%;height:auto;display:block;margin:24px auto;border-radius:12px",
        "table": "width:100%;margin:24px 0;border-collapse:collapse;font-size:15px",
        "th": "background-color:#f0ecff;padding:12px 16px;text-align:left;font-weight:600;color:#4a4a5a;border:1px solid #e8e0f0",
        "td": "padding:12px 16px;border:1px solid #e8e0f0;color:#4a4a5a",
    }
}

# ─── apply theme styles to HTML ─────────────────────────────────
def apply_theme(html: str, theme: dict = None) -> str:
    """Inject inline styles from theme into HTML. Returns themed HTML string."""
    if theme is None:
        theme = RAINBOW_CANDY
    styles = theme["styles"]
    soup = BeautifulSoup(html, "html.parser")

    # Apply container style: wrap everything in a styled div
    container = soup.new_tag("div", style=styles.get("container", ""),
                             id="raphael-container")
    # Actually let's apply per-element then wrap

    # Apply element-level styles
    tag_map = {
        "h1": "h1", "h2": "h2", "h3": "h3", "h4": "h4",
        "p": "p", "strong": "strong", "em": "em", "a": "a",
        "ul": "ul", "ol": "ol", "li": "li",
        "blockquote": "blockquote", "pre": "pre",
        "table": "table", "th": "th", "td": "td",
        "img": "img", "hr": "hr",
    }

    for tag, key in tag_map.items():
        if key not in styles:
            continue
        style_str = styles[key]
        for el in soup.find_all(tag):
            current = el.get("style", "")
            if current and not current.endswith(";"):
                current += "; "
            el["style"] = current + style_str

    # Handle <code> separately: skip those inside <pre>
    code_style = styles.get("code", "")
    for el in soup.find_all("code"):
        if el.parent and el.parent.name == "pre":
            continue
        current = el.get("style", "")
        el["style"] = (current + "; " + code_style) if current else code_style

    # handle <hr> with gradient - use border-image workaround for WeChat
    for hr in soup.find_all("hr"):
        gradient = "#e07a94,#7ab8d0,#85b882,#d4a76a"
        hr["style"] = (hr.get("style", "") +
                       f"margin:36px auto;border:none;height:3px;"
                       f"background:linear-gradient(90deg,{gradient});width:100%;border-radius:2px")

    # Image styling
    for img in soup.find_all("img"):
        img["style"] = (img.get("style", "") +
                        "display:block;max-width:100%;height:auto;margin:24px auto;"
                        "border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.1)")

    # Wrap in container
    wrapper = soup.new_tag("div", style=styles.get("container", ""),
                           id="raphael-container")
    wrapper.extend(list(soup.children))
    soup.clear()
    soup.append(wrapper)

    return str(soup)


# ─── Markdown → WeChat HTML ─────────────────────────────────────
def format_markdown(md_text: str, title: str = "", theme: dict = None) -> str:
    """
    Convert Markdown to WeChat-compatible HTML with 彩虹糖 theme.

    Args:
        md_text: Markdown content
        title: Article title (rendered as h1)
        theme: Theme dict, defaults to RAINBOW_CANDY
    Returns:
        Full HTML string with inline styles
    """
    # Preprocess markdown (port of preprocessMarkdown from raphael-publish)
    md = md_text
    # Strip leading # Title from body if a separate title is provided
    if title:
        md = re.sub(r'^#{1,2}\s*[^\n]+\n*', '', md, count=1).strip()
    # Strip cover prompt section (everything from "封面图提示词" to end)
    md = re.sub(r'\n*#*\s*💡\s*封面图提示词[：:]?[\s\S]*$', '', md)
    md = re.sub(r'\n*封面图提示词[：:]?[\s\S]*$', '', md)
    # Fix bold fragmentation
    md = re.sub(r'\*\*[ \t]+\*\*', ' ', md)

    # Render Markdown → HTML (use extra extensions for compatibility)
    html_body = markdown.markdown(md, extensions=["extra", "codehilite", "tables", "fenced_code"],
                                  tab_length=2)

    # Apply theme
    html_body = apply_theme(html_body, theme)

    # Do NOT render title in body — WeChat sets it separately
    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0">
<section style="padding:10px 0;">
{html_body}
</section>
</body></html>"""

    return full_html


# ─── test ───────────────────────────────────────────────────────
if __name__ == "__main__":
    test_md = """## 测试标题

这是一段**粗体**和*斜体*的测试文字。

- 列表项 1
- 列表项 2

> 这是一段引用文字

这是 `行内代码` 测试。
"""
    result = format_markdown(test_md, title="彩虹糖主题测试")
    print(result)
