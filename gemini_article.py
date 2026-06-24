#!/usr/bin/env python3
"""Gemini 3.5 Flash article generator — standalone module."""
import os, re, sys, requests

SYSTEM_PROMPT = """你是一个专业的中文自媒体写手，擅长撰写公众号文章。
要求：
1. 文章标题吸引人，长度15-25字
2. 正文800-1500字，用Markdown格式
3. 文章需要3-5个配图位置，每个位置用 [IMAGE:中文图片描述词] 标记
4. 图片描述词用中文，控制在100字以内，适合AI图片生成，如 "一只可爱的橘猫坐在窗台上，阳光洒在毛上，温馨的午后氛围"
5. 描述词要简洁直接，包含核心元素（主体、场景、风格），不要过度描写
6. 文章结构：吸引眼球的标题 → 开头引发共鸣 → 主体2-3段干货 → 结尾总结
7. 语言风格通俗易懂、有温度、避免AI腔"""


def generate(topic: str, api_key: str = None, style: str = "") -> dict:
    """
    Generate a WeChat article. Returns {title, content_md, image_prompts, model}.

    Args:
        topic: Article topic in Chinese
        api_key: Gemini API key (default: GEMINI_API_KEY env var)
        style: Optional style hint
    """
    if api_key is None:
        api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY env var or pass api_key")

    prompt = f"请写一篇关于「{topic}」的公众号文章。"
    if style:
        prompt += f" 风格要求：{style}"

    # Try 3.5 Flash first, fall back to 2.5 Flash
    models = ["gemini-3.5-flash", "gemini-2.5-flash"]
    data = None

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 4096}
        }
        try:
            resp = requests.post(url, json=payload, timeout=90)
            data = resp.json()
        except Exception as e:
            print(f"   ⚠️  {model}: {e}")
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
        raise RuntimeError(f"All models failed: {data.get('error') if data else 'no response'}")

    text = data["candidates"][0]["content"]["parts"][0]["text"]
    print(f"   ✅ {len(text)} chars via {model}")

    # Parse title
    title = topic
    title_match = re.search(r'##\s*标题[：:]\s*(.+)', text)
    if title_match:
        title = title_match.group(1).strip()
        text = text.replace(title_match.group(0), "").strip()

    # Extract image prompts & clean markdown
    image_prompts = re.findall(r'\[IMAGE:(.+?)\]', text)
    content_md = re.sub(r'\[IMAGE:[^\]]+\]\n?', '', text).strip()

    return {
        "title": title,
        "content_markdown": content_md,
        "image_prompts": image_prompts,
        "model": model
    }


if __name__ == "__main__":
    topic = sys.argv[1] if len(sys.argv) > 1 else "AI如何帮助自媒体创作"
    print(f"Topic: {topic}\n")
    article = generate(topic)
    print(f"\nTitle: {article['title']}")
    print(f"Model: {article['model']}")
    print(f"Images: {len(article['image_prompts'])}")
    print(f"\nContent preview:\n{article['content_markdown'][:500]}...")
