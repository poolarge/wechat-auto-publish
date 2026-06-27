#!/usr/bin/env python3
"""Gemini 3.5 Flash article generator — standalone module."""
import os, re, sys, requests

SYSTEM_PROMPT = """你是一个专业的母婴科普写手，擅长为微信公众号撰写新生儿护理/生长发育类科普文章。

按以下格式严格输出文章，不得遗漏任何部分：

## 文章格式（必须严格遵守）

1. **第一行是标题**（15-25字），不要加 # 号
2. **开篇引子**：用妈妈的真实感受或场景引入话题，引发共鸣
3. **配图建议**：正文至少插入3个，格式如下（前后各空一行）：

[配图建议 1]
* **位置**：说明该图在文章中的位置
  * **画面内容**：中文图片描述（50-100字，必须包含"动画"二字，使用卡通/动画风格、不要真人，包含主体、场景、风格、色调），比例9:16

4. **正文结构**：用 ### 和 #### 划分章节层级
5. **科学引用**：引用真实论文时用 > 引用块格式
6. **结语**：用 ### 结语 收尾
7. **参考文献**：### 📚 科学文献引用与全文在线阅读链接，每条格式：
   * **[N] 简短说明：**
     * **文献名称**：*英文标题* (Author: xxx)
     * **PMC 在线免费全文链接**：https://...
   必须是PubMed/PMC公开可查的免费全文
8. **检索关键字**：### 🔍 论文检索关键字，每条格式：
   * **针对文献 [N]（主题）**：`"关键词" AND "关键词"`
9. **封面图提示词**：### 💡 封面图提示词，下一行写英文动画风格描述 --ar 5:2

## 风格要求
- 语言温暖有温度，像妈妈朋友间的分享
- 科学依据引述要通俗易懂
- Markdown格式，2000-3000字"""


def parse_article(text: str, topic: str) -> dict:
    """Parse Gemini output into structured article data."""
    title = topic
    cover_prompt = ""
    image_prompts = []
    content_md = text

    # Extract title: first non-empty line, 10-35 chars
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped or stripped.startswith("[配图"):
            continue
        if 10 <= len(stripped) <= 35:
            title = stripped
            content_md = content_md.replace(stripped, "", 1).strip()
            break

    # Extract cover prompt (### 💡 封面图提示词 → end)
    cover_match = re.search(r'封面图提示词\s*\n+(.+)', content_md, re.DOTALL)
    if cover_match:
        cover_prompt = cover_match.group(1).strip()
        content_md = re.sub(r'\n*#*\s*💡\s*封面图提示词[\s\S]*$', '', content_md)
        content_md = re.sub(r'\n*封面图提示词[\s\S]*$', '', content_md)

    # Extract [配图建议 N] blocks → replace each with IMAGE_N placeholder
    def replace_image_block(match):
        block = match.group(0)
        desc_match = re.search(r'\* \*\*画面内容\*\*[：:]\s*(.+?)(?:\n\*|$)', block, re.DOTALL)
        if desc_match:
            desc = desc_match.group(1).strip()
            desc = re.sub(r'\n\s+', ' ', desc)
            image_prompts.append(desc)
        return f'\n<!-- IMAGE_{len(image_prompts)-1} -->\n'

    content_md = re.sub(
        r'\n?\[配图建议\s*\d+\][\s\S]*?(?=\n\[配图建议|\n###|\n---\n|\Z)',
        replace_image_block,
        content_md
    )

    return {
        "title": title,
        "content_markdown": content_md,
        "image_prompts": image_prompts,
        "cover_prompt": cover_prompt
    }


def generate(topic: str, api_key: str = None, style: str = "") -> dict:
    """
    Generate a WeChat article. Returns {title, content_md, image_prompts, cover_prompt, model}.
    """
    if api_key is None:
        api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY env var or pass api_key")

    prompt = f"请写一篇关于「{topic}」的母婴科普公众号文章。文章目的：科普相关生长发育/护理知识。"

    models = ["gemini-flash-lite-latest"]
    data = None

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 8192}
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
        elif data["error"].get("code") in (503, 429):
            print(f"   ⚠️  {model} overloaded/quota, trying next...")
        else:
            raise RuntimeError(f"Gemini API error: {data['error']}")

    if data is None or "error" in data:
        raise RuntimeError(f"All models failed: {data.get('error') if data else 'no response'}")

    text = data["candidates"][0]["content"]["parts"][0]["text"]
    print(f"   ✅ {len(text)} chars via {model}")

    result = parse_article(text, topic)
    result["model"] = model
    result["raw"] = text
    return result


if __name__ == "__main__":
    topic = sys.argv[1] if len(sys.argv) > 1 else "两周猛涨期来袭，宝宝出现这4个信号要配合"
    print(f"Topic: {topic}\n")
    article = generate(topic)
    print(f"\nTitle: {article['title']}")
    print(f"Model: {article['model']}")
    print(f"Body images: {len(article['image_prompts'])}")
    print(f"Cover: {article['cover_prompt'][:60] if article['cover_prompt'] else 'NONE'}...")
    print(f"\nContent preview:\n{article['content_markdown'][:500]}...")
