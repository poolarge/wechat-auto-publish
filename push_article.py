#!/usr/bin/env python3
"""One-shot: take a manually-written .md article, generate images, push to WeChat."""
import json, os, re, sys
from pathlib import Path
from acai_image import AcaiImageGenerator
from wechat_formatter import format_markdown
from wechat_publisher import Publisher

BASE_DIR = Path(__file__).parent

def parse_manual_article(md_text: str) -> dict:
    """Parse manually-written article with [配图建议 N] blocks."""
    lines = md_text.split("\n")
    title = ""
    image_prompts = []
    cover_prompt = ""
    content_lines = []

    # Extract title: first # line
    for line in lines:
        if line.startswith("# ") and not title:
            title = line.strip("# ").strip()
            continue
        content_lines.append(line)

    # Extract cover prompt
    full = "\n".join(content_lines)
    cover_match = re.search(r'封面图提示词[：:]?\s*\n*(.+)', full, re.DOTALL)
    if cover_match:
        cover_prompt = cover_match.group(1).strip()
        # Remove everything after cover section from content
        full = re.sub(r'\n*#*\s*💡\s*封面图提示词[：:]?[\s\S]*$', '', full)
        full = re.sub(r'\n*封面图提示词[：:]?[\s\S]*$', '', full)

    # Extract [配图建议 N] blocks — find 画面内容 within each block
    blocks = re.split(r'\n(?=\*\*\[配图建议\s*\d+\]\*\*)', full)
    for i, block in enumerate(blocks):
        match = re.search(r'画面内容[：:]\s*(.+?)(?:\n\s*\n|\n\*|\n---|\Z)', block, re.DOTALL)
        if match:
            desc = match.group(1).strip()
            desc = re.sub(r'\n\s+', ' ', desc)  # collapse multiline
            desc = desc.strip('*').strip()
            image_prompts.append(desc)
            # Replace the block with placeholder
            full = full.replace(block, f'\n<!-- IMAGE_{len(image_prompts)-1} -->\n', 1)

    return {
        "title": title,
        "content_md": full.strip(),
        "image_prompts": image_prompts,
        "cover_prompt": cover_prompt,
    }


def main(md_path: str, push: bool = False):
    md_text = Path(md_path).read_text()
    article = parse_manual_article(md_text)

    print(f"Title: {article['title']}")
    print(f"Images: {len(article['image_prompts'])}")
    print(f"Cover: {article['cover_prompt'][:60]}...\n")

    # Generate images
    images = []
    cover_image = None
    gen = AcaiImageGenerator()
    try:
        for i, prompt in enumerate(article["image_prompts"]):
            print(f"Image {i+1}/{len(article['image_prompts'])}: {prompt[:60]}...")
            path = gen.generate(prompt, str(BASE_DIR / f"test_img_{i+1}.png"))
            images.append(path)

        if article["cover_prompt"]:
            print(f"Cover: {article['cover_prompt'][:60]}...")
            cover_image = gen.generate(article["cover_prompt"], str(BASE_DIR / "test_cover.png"))
    finally:
        gen.close()

    print(f"\n✅ {len(images)} body + {1 if cover_image else 0} cover")

    # Format HTML
    html = format_markdown(article["content_md"], title="")

    # Replace IMAGE_N placeholders with actual images if not pushing
    if not push:
        for i, img_path in enumerate(images):
            html = html.replace(f"<!-- IMAGE_{i} -->",
                               f'<img src="{img_path}" style="display:block;width:100%;max-width:100%;margin:24px auto;border-radius:12px"/>')

    html_path = str(BASE_DIR / "test_article_output.html")
    with open(html_path, "w") as f:
        f.write(html)
    print(f"HTML: {html_path}")

    # Push to WeChat
    if push:
        appid = os.environ.get("WECHAT_APPID")
        secret = os.environ.get("WECHAT_SECRET")
        author = os.environ.get("WECHAT_AUTHOR", "")
        if not appid or not secret:
            print("⚠️  Missing WeChat credentials")
            return

        pub = Publisher(appid, secret, author)
        for i, img_path in enumerate(images):
            url = pub.upload_body_image(img_path)
            html = html.replace(f"<!-- IMAGE_{i} -->",
                               f'<img src="{url}" style="display:block;width:100%;max-width:100%;margin:24px auto;border-radius:12px"/>')
        cover_path = cover_image or (images[0] if images else None)
        if cover_path:
            thumb_id = pub.upload_cover(cover_path)
            draft_id = pub.create_draft(article["title"], html, thumb_id)
            print(f"✅ Pushed to draft: {draft_id}")


if __name__ == "__main__":
    md_path = sys.argv[1] if len(sys.argv) > 1 else str(BASE_DIR / "test_format.md")
    do_push = "--push" in sys.argv
    main(md_path, push=do_push)
