"""
AC_AI Image Generation via Chat-香蕉-画图-Pro
=============================================
Uses Playwright to automate Nano Banana image generation through the Chat interface.
"""
import json, os, re, time
from playwright.sync_api import sync_playwright

TOKEN = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOjQxNjkzLCJzaWduIjoiMzhkOTE1Y2YzOWRjYzU2YzUyMzUwNDcwODRkNTE2NTMiLCJyb2xlIjoidXNlciIsImV4cCI6MTc4NDkzNTIyNiwibmJmIjoxNzgyMjU2ODI2LCJpYXQiOjE3ODIyNTY4MjZ9.2D0df-Gx21zV8CkuMTS2WV_LPgydDZs44u7rInxqz8g'

LOCALSTORAGE = {'userStore': json.dumps({
    'auth': {'token': TOKEN, 'email': '', 'phone': '18968996657', 'role': 'user', 'registerTime': '2025-10-21 13:38:53'},
    'locales': 'zh-CN', 'balance': None, 'useDomainIndex': 0, 'lastDomainCount': 1, 'colorMode': 'auto',
    'info': {'id': 41693, 'nickname': '注册用户Krd0v0', 'email': '', 'phone': '18968996657', 'avatar': 'b1', 'hasPassword': True, 'customAvatar': True, 'oauthList': []},
    '_sysDarkMode': False, 'sys': {'sCollapsed': False}, 'openid': {}, 'pdf': {}, 'temp': {'noticeId': '1'},
    'localSet': {'sendKey': 'enter'}, 'invite': ''
})}


class AcaiImageGenerator:
    """Generate images using AC_AI Chat-香蕉-画图-Pro."""

    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.model_set = False

    def start(self):
        """Launch browser and login via localStorage injection."""
        self.playwright = sync_playwright().start()
        # Unset DISPLAY to avoid X11 forwarding via Xshell
        launch_env = {"DISPLAY": ""}
        self.browser = self.playwright.chromium.launch(
            headless=True, args=['--no-sandbox'], env=launch_env
        )
        self.context = self.browser.new_context()
        self.page = self.context.new_page()

        self.page.goto('https://acai.qianxianwanjia.com/',
                       wait_until='domcontentloaded', timeout=15000)
        self.page.wait_for_timeout(1000)
        self.page.evaluate(
            '(d) => { for (const [k,v] of Object.entries(d)) localStorage.setItem(k,v); }',
            LOCALSTORAGE
        )

        self.page.goto('https://acai.qianxianwanjia.com/chat',
                       wait_until='domcontentloaded', timeout=15000)
        self.page.wait_for_timeout(5000)

        dismiss = self.page.locator('text=我已知晓')
        if dismiss.count() > 0:
            dismiss.first.click(force=True)
            time.sleep(0.5)

    def _ensure_banana_model(self):
        """Make sure Chat-香蕉-画图-Pro is selected."""
        if self.model_set:
            return

        # Check current model button
        model_btn = self.page.locator('button').filter(has_text='香蕉')
        if model_btn.count() > 0:
            self.model_set = True
            print(f'   Model already: {model_btn.first.inner_text().strip()}')
            return

        # Model selector might be in different forms:
        # 1. Look for model selector button (might show default model name)
        selectors = [
            'button:has-text("模型")',
            'button:has-text("Chat")',
            '[class*=model-select]',
            '[class*=model] button',
        ]
        for sel in selectors:
            btn = self.page.locator(sel).first
            if btn.count() > 0:
                try:
                    btn.click(force=True)
                    self.page.wait_for_timeout(1500)
                    break
                except:
                    continue

        # Click "Chat-香蕉-画图-Pro" in dropdown
        banana_opt = self.page.locator('text=Chat-香蕉-画图-Pro')
        if banana_opt.count() > 0:
            banana_opt.first.click()
            self.page.wait_for_timeout(1000)
            self.model_set = True
            print('   ✅ Selected Chat-香蕉-画图-Pro')
        else:
            print('   ⚠️  Could not select banana model, trying with current model')

    def generate(self, prompt: str, output_path: str = None) -> str:
        """
        Generate an image. Returns local file path.
        Handles queueing by waiting for image to appear on page.
        """
        if not self.page:
            self.start()

        # 1. Start new conversation
        new_chat = self.page.locator('text=新对话').first
        if new_chat.count() > 0:
            new_chat.click()
            self.page.wait_for_timeout(3000)
            print('   ✅ New conversation')

        # 2. Ensure correct model
        self._ensure_banana_model()

        # 3. Collect SSE streaming and page image URLs
        sse_data = []

        def capture_sse(r):
            if '/api/chat/completions' in r.url and r.request.method == 'POST':
                sse_data.append(r.text())
        self.page.on('response', capture_sse)

        # 4. Type and send
        textarea = self.page.locator('textarea[placeholder="输入消息内容"]')
        if textarea.count() == 0:
            textarea = self.page.locator('textarea').first
        textarea.fill(prompt)
        self.page.wait_for_timeout(500)

        send_btn = self.page.locator('button').filter(has_text='发送')
        if send_btn.count() > 0:
            send_btn.first.click()
            print(f'   Sent: {prompt[:60]}...')
        else:
            raise RuntimeError('Send button not available')

        # 5. Wait for image - ONLY trust SSE response, not page DOM
        img_url = None
        for i in range(60):  # up to 5 minutes
            self.page.wait_for_timeout(5000)

            if sse_data:
                body = sse_data[0]
                if '[DONE]' in body:
                    match = re.search(r'!\[image\]\((https?://[^)]+)\)', body)
                    if match:
                        img_url = match.group(1)
                        print(f'   SSE: {img_url[:80]}...')
                        break
                    # Alternative URL pattern
                    match2 = re.search(r'https?://(?:tutu\.4933ai\.vip|files\.achuanai\.cn)[^\s<>"\']+\.(?:png|jpg|jpeg)[^\s<>"\']*', body)
                    if match2:
                        img_url = match2.group(0)
                        print(f'   SSE alt: {img_url[:80]}...')
                        break

                # Check for queue/skipped
                if 'skipped_mainline' in body and i == 0:
                    print('   ⏳ Queued, waiting...')

            if i > 0 and i % 6 == 0:
                print(f'   {i*5}s...')

        if not img_url:
            raise RuntimeError(f'No image after 5min. SSE: {sse_data[0][:500] if sse_data else "none"}')

        # 6. Download image via Playwright
        if output_path is None:
            os.makedirs('/home/monero/media/images', exist_ok=True)
            output_path = f'/home/monero/media/images/gen_{int(time.time())}.png'

        dl_page = self.context.new_page()
        resp = dl_page.goto(img_url, wait_until='networkidle', timeout=60000)
        if resp and resp.ok:
            with open(output_path, 'wb') as f:
                f.write(resp.body())
            print(f'   ✅ Saved: {output_path} ({len(resp.body())} bytes)')
        else:
            raise RuntimeError(f'Download failed: HTTP {resp.status if resp else "error"}')
        dl_page.close()

        return output_path

    def close(self):
        """Clean up browser resources."""
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()


if __name__ == '__main__':
    gen = AcaiImageGenerator()
    try:
        path = gen.generate(
            'A photorealistic golden retriever puppy in a sunlit meadow, shallow depth of field, warm golden hour lighting, 4K'
        )
        print(f'\n✅ Generated: {path}')
    finally:
        gen.close()
