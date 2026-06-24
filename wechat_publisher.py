#!/usr/bin/env python3
"""WeChat Official Account publisher — standalone module."""
import json, time, requests


class Publisher:
    """Publish to WeChat Official Account via official API."""

    BASE = "https://api.weixin.qq.com/cgi-bin"

    def __init__(self, appid: str, secret: str, author: str = ""):
        self.appid = appid
        self.secret = secret
        self.author = author
        self._token = None
        self._token_expires = 0

    # ── token ────────────────────────────
    def _get_token(self) -> str:
        now = time.time()
        if self._token and now < self._token_expires - 300:
            return self._token
        resp = requests.get(f"{self.BASE}/token", params={
            "grant_type": "client_credential",
            "appid": self.appid,
            "secret": self.secret
        }, timeout=10).json()
        if "access_token" not in resp:
            raise RuntimeError(f"Token failed: {resp}")
        self._token = resp["access_token"]
        self._token_expires = now + resp.get("expires_in", 7200)
        return self._token

    # ── upload images ────────────────────
    def upload_body_image(self, path: str) -> str:
        """Upload body image → WeChat CDN URL."""
        token = self._get_token()
        with open(path, "rb") as f:
            resp = requests.post(
                f"{self.BASE}/media/uploadimg?access_token={token}",
                files={"media": f}, timeout=30
            ).json()
        if "url" in resp: return resp["url"]
        raise RuntimeError(f"Body image upload failed: {resp}")

    def upload_cover(self, path: str) -> str:
        """Upload cover image → permanent material media_id."""
        token = self._get_token()
        with open(path, "rb") as f:
            resp = requests.post(
                f"{self.BASE}/material/add_material?access_token={token}&type=image",
                files={"media": f}, timeout=30
            ).json()
        if "media_id" in resp: return resp["media_id"]
        raise RuntimeError(f"Cover upload failed: {resp}")

    # ── draft ────────────────────────────
    def create_draft(self, title: str, content_html: str,
                     cover_media_id: str, digest: str = "") -> str:
        """Create draft → media_id. Uses ensure_ascii=False for Chinese."""
        payload = json.dumps({
            "articles": [{
                "title": title[:64],
                "author": self.author,
                "digest": digest[:128],
                "content": content_html,
                "thumb_media_id": cover_media_id,
                "need_open_comment": 0,
                "only_fans_can_comment": 0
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

    # ── mass send ────────────────────────
    def mass_send(self, draft_media_id: str) -> dict:
        """Mass send (群发) to all followers."""
        resp = requests.post(
            f"{self.BASE}/message/mass/sendall?access_token={self._get_token()}",
            json={
                "filter": {"is_to_all": True},
                "mpnews": {"media_id": draft_media_id},
                "msgtype": "mpnews",
                "send_ignore_reprint": 0
            }, timeout=30
        ).json()
        if resp.get("errcode") == 0:
            return resp
        raise RuntimeError(f"Mass send failed: {resp}")


# ── quick test ──────────────────────────
if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2 or sys.argv[1] != "test":
        print("Usage: python wechat_publisher.py test")
        sys.exit(1)

    pub = Publisher(
        appid=os.environ.get("WECHAT_APPID", ""),
        secret=os.environ.get("WECHAT_SECRET", ""),
        author=os.environ.get("WECHAT_AUTHOR", "")
    )
    token = pub._get_token()
    print(f"✅ Token: {token[:20]}...")
