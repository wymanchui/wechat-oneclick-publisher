#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Markdown -> WeChat formatted HTML preview / official-account draft.
Never sends to readers. Requires explicit --confirm-upload for API writes.
"""
from __future__ import annotations
import argparse
import html
import ipaddress
import json
import mimetypes
import os
import re
import socket
import sys
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

try:
    import mistune
    import requests
    from bs4 import BeautifulSoup, NavigableString
    from PIL import Image, ImageOps, UnidentifiedImageError
except ImportError as e:
    raise SystemExit(f"缺少依赖 {e.name}；请先在 Skill 根目录执行：python -m pip install -r requirements.txt")

BASE_URL = "https://api.weixin.qq.com"
MAX_DOWNLOAD = 12 * 1024 * 1024
MAX_INLINE = 950 * 1024
MAX_COVER = 950 * 1024
USER_AGENT = "wechat-oneclick-publisher/1.0"
ALLOW_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "strong", "b", "em", "i", "u", "s", "del", "code", "pre", "ul", "ol", "li", "a", "img", "hr", "br", "table", "thead", "tbody", "tr", "th", "td", "div", "span"}
DROP_TAGS = {"script", "style", "iframe", "object", "embed", "video", "audio", "form", "input", "button", "svg", "math", "link", "meta", "base"}

class PublishError(Exception):
    pass


def read_env_file(path: str | None) -> None:
    if not path:
        return
    env_path = Path(path).expanduser()
    if not env_path.is_file():
        raise PublishError("配置文件不存在，请确认 --env-file 路径")
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, val = s.split("=", 1)
        k = k.strip()
        if k not in ("WECHAT_APP_ID", "WECHAT_APP_SECRET"):
            continue
        val = val.strip().strip('"').strip("'")
        if k not in os.environ:
            os.environ[k] = val


def parse_frontmatter(content: str):
    # Deliberately limited simple front matter; no YAML execution.
    meta = {}
    s = content.lstrip("\ufeff")
    if not s.startswith("---\n"):
        return meta, s
    end = s.find("\n---\n", 4)
    if end < 0:
        return meta, s
    front = s[4:end]
    for row in front.splitlines():
        m = re.match(r"^([\w-]+)\s*:\s*(.*?)\s*$", row)
        if m and m.group(1) in {"title", "author", "digest", "cover", "source_url"}:
            meta[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return meta, s[end + 5:]


def find_title(markdown_body: str, supplied: str | None):
    if supplied:
        fixed_title = supplied.strip()
        lines = markdown_body.splitlines()
        for i, line in enumerate(lines):
            if line.strip():
                if line.startswith("# ") and line[2:].strip() == fixed_title:
                    lines.pop(i)
                    return fixed_title, "\n".join(lines)
                break
        return fixed_title, markdown_body
    lines = markdown_body.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("# "):
            title = line[2:].strip()
            return title, "\n".join(lines[:i] + lines[i+1:])
    return "", markdown_body


def render_md(md_text: str) -> str:
    renderer = mistune.create_markdown(escape=False, plugins=["table", "strikethrough", "url", "task_lists"])
    return renderer(md_text)


def clean_html(raw: str) -> BeautifulSoup:
    soup = BeautifulSoup(raw, "html.parser")
    for tag in list(soup.find_all(True)):
        if tag.name is None:  # Ancestor may already have been decomposed.
            continue
        if tag.name in DROP_TAGS:
            tag.decompose()
            continue
        if tag.name not in ALLOW_TAGS:
            tag.unwrap()
            continue
        attrs = {}
        if tag.name == "img":
            for k in ("src", "alt", "title"):
                if isinstance(tag.get(k), str):
                    attrs[k] = tag.get(k)
        elif tag.name == "a":
            href = tag.get("href", "")
            if href.startswith(("https://", "http://", "mailto:")):
                attrs["href"] = href
        tag.attrs = attrs
        if tag.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            tag["style"] = "font-size:19px;line-height:1.6;color:#17222b;font-weight:700;margin:22px 0 10px;"
        elif tag.name == "p":
            tag["style"] = "font-size:16px;line-height:1.85;color:#28323d;margin:10px 0;letter-spacing:.2px;"
        elif tag.name == "blockquote":
            tag["style"] = "border-left:3px solid #07a37a;background:#f4f8f7;padding:10px 14px;margin:16px 0;color:#51616b;"
        elif tag.name in {"ul", "ol"}:
            tag["style"] = "padding-left:22px;margin:12px 0;line-height:1.85;"
        elif tag.name in {"th", "td"}:
            tag["style"] = "padding:7px 9px;border:1px solid #dce5e9;font-size:14px;word-break:break-word;"
        elif tag.name == "table":
            tag["style"] = "border-collapse:collapse;width:100%;margin:16px 0;"
        elif tag.name == "pre":
            tag["style"] = "overflow-wrap:anywhere;white-space:pre-wrap;background:#f5f7f9;padding:12px;border-radius:5px;font-size:13px;"
        elif tag.name == "img":
            tag["style"] = "display:block;width:100%;height:auto;margin:16px auto;"
    return soup


def ensure_public_https(url: str):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise PublishError("远程图片只接受可公开访问的 HTTPS URL")
    host = parsed.hostname
    if host.lower() in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise PublishError("禁止访问本地或内网地址")
    try:
        ip = ipaddress.ip_address(host)
        ips = [ip]
    except ValueError:
        try:
            answers = socket.getaddrinfo(host, parsed.port or 443)
        except socket.gaierror as e:
            raise PublishError(f"图片域名无法解析：{host}") from e
        ips = [ipaddress.ip_address(r[4][0]) for r in answers]
    if not ips or any(not addr.is_global for addr in ips):
        raise PublishError("禁止下载指向私有、保留或回环地址的图片")


def download_remote(url: str, session: requests.Session) -> bytes:
    next_url = url
    for _ in range(4):
        ensure_public_https(next_url)
        r = session.get(next_url, timeout=(6, 20), stream=True, allow_redirects=False, headers={"User-Agent": USER_AGENT})
        try:
            if r.status_code in (301, 302, 303, 307, 308):
                redirect = r.headers.get("Location")
                if not redirect:
                    raise PublishError("图片重定向未提供 Location")
                from urllib.parse import urljoin
                next_url = urljoin(next_url, redirect)
                continue
            r.raise_for_status()
            data = BytesIO()
            for block in r.iter_content(chunk_size=65536):
                data.write(block)
                if data.tell() > MAX_DOWNLOAD:
                    raise PublishError("图片文件过大（限制 12MB）")
            return data.getvalue()
        except requests.RequestException as e:
            raise PublishError("下载远程图片失败，请检查图片链接") from e
        finally:
            r.close()
    raise PublishError("图片重定向次数过多")


def image_bytes(src: str, markdown_dir: Path, session: requests.Session, *, explicit: bool = False):
    if src.startswith("https://"):
        return download_remote(src, session)
    if src.startswith(("http://", "data:", "file:", "//")):
        raise PublishError("仅支持本地图片路径或 HTTPS 远程图片")
    if src.startswith("/") and not explicit:
        raise PublishError("Markdown 中的图片必须使用相对路径，不能引用系统绝对路径")
    image_path = Path(src).expanduser()
    if not image_path.is_absolute():
        image_path = markdown_dir / image_path
    image_path = image_path.resolve()
    if not explicit and not image_path.is_relative_to(markdown_dir.resolve()):
        raise PublishError("文章图片不能读取文章目录之外的文件")
    if not image_path.is_file():
        raise PublishError(f"本地图片不存在：{html.escape(src)}")
    if image_path.stat().st_size > MAX_DOWNLOAD:
        raise PublishError("本地图片过大（限制 12MB）")
    return image_path.read_bytes()


def normalize_image(raw: bytes, *, cover: bool = False):
    # WeChat inline uploads accept JPG/PNG. GIF is converted to static frame.
    try:
        image = Image.open(BytesIO(raw))
        fmt = image.format
        frame = ImageOps.exif_transpose(image).convert("RGBA")
        if getattr(image, "is_animated", False):
            frame.seek(0)
    except (UnidentifiedImageError, OSError, ValueError) as e:
        raise PublishError("图片格式无法识别，请使用 JPG、PNG 或 GIF") from e
    maxbytes = MAX_COVER if cover else MAX_INLINE
    # JPEG covers both regular images and transparent graphics (flatten white).
    scale = min(1.0, 1800 / max(frame.size))
    if scale < 1:
        frame = frame.resize((max(1, round(frame.width*scale)), max(1, round(frame.height*scale))), Image.Resampling.LANCZOS)
    background = Image.new("RGB", frame.size, (255,255,255))
    background.paste(frame, mask=frame.getchannel("A"))
    for max_dim in (1800, 1500, 1200, 900, 700, 500):
        img = background.copy()
        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        for quality in (88, 78, 68, 58, 45):
            buf = BytesIO()
            img.save(buf, format="JPEG", quality=quality, optimize=True)
            if buf.tell() <= maxbytes:
                warning = "GIF 动图将转换为静态首帧" if fmt == "GIF" else None
                return buf.getvalue(), "image/jpeg", ".jpg", warning
    raise PublishError("图片无法压缩到公众号限制，请自行缩小后重试")


class WeChatApi:
    def __init__(self, session=None):
        self.session = session or requests.Session()
        self.token = None

    def _request(self, method, endpoint, **kwargs):
        try:
            resp = self.session.request(method, BASE_URL + endpoint, timeout=(6, 30), **kwargs)
            resp.raise_for_status()
            payload = resp.json()
        except (requests.RequestException, ValueError) as e:
            raise PublishError("微信接口网络或响应异常；请检查网络、公众号后台的 IP 白名单及接口权限") from e
        if payload.get("errcode", 0) not in (0, None):
            code = payload.get("errcode")
            msg = str(payload.get("errmsg", ""))[:200]
            raise PublishError(f"微信接口失败：errcode={code}，errmsg={msg}。请检查接口权限、IP 白名单及素材限制")
        return payload

    def get_token(self):
        appid = os.environ.get("WECHAT_APP_ID", "").strip()
        appsecret = os.environ.get("WECHAT_APP_SECRET", "").strip()
        if not appid or not appsecret:
            raise PublishError("缺少 WECHAT_APP_ID / WECHAT_APP_SECRET。请在本机环境变量或 --env-file 中配置，切勿发送到聊天或上传到 ZIP")
        p = self._request("GET", "/cgi-bin/token", params={"grant_type": "client_credential", "appid": appid, "secret": appsecret})
        self.token = p.get("access_token")
        if not self.token:
            raise PublishError("微信没有返回 access_token")
        return self.token

    def upload_image(self, raw: bytes, fname: str, type_: str):
        endpoint = "/cgi-bin/media/uploadimg" if type_ == "inline" else "/cgi-bin/material/add_material"
        params = {"access_token": self.token}
        if type_ == "cover":
            params["type"] = "image"
        p = self._request("POST", endpoint, params=params, files={"media": (fname, raw, "image/jpeg")})
        field = "url" if type_ == "inline" else "media_id"
        result = p.get(field)
        if not result:
            raise PublishError(f"微信上传素材未返回 {field}。请检查公众号接口权限")
        return result

    def create_draft(self, *, title, author, digest, content, source_url, cover_id):
        body = {"articles": [{
            "article_type": "news", "title": title, "author": author,
            "digest": digest, "content": content, "content_source_url": source_url,
            "thumb_media_id": cover_id, "need_open_comment": 0, "only_fans_can_comment": 0,
        }]}
        p = self._request("POST", "/cgi-bin/draft/add", params={"access_token": self.token}, json=body)
        if not p.get("media_id"):
            raise PublishError("微信创建草稿成功响应中没有 media_id")
        return p["media_id"]


def content_intro(soup) -> str:
    s = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
    return s[:110]


def generate(args, *, api: WeChatApi | None = None):
    md_path = Path(args.markdown).expanduser().resolve()
    if not md_path.is_file():
        raise PublishError("找不到 Markdown 文件")
    md_dir = md_path.parent
    meta, md_body = parse_frontmatter(md_path.read_text(encoding="utf-8-sig"))
    title, md_body = find_title(md_body, args.title or meta.get("title"))
    title = title.strip()
    if not title:
        raise PublishError("无法提取标题，请在文章首行使用 # 标题 或提供 --title")
    if len(title) > 64:
        raise PublishError("标题过长，请保持在 64 字以内")
    soup = clean_html(render_md(md_body))
    digest = (args.digest or meta.get("digest") or content_intro(soup)).strip()[:120]
    author = (args.author or meta.get("author") or "").strip()
    if len(author) > 16:
        raise PublishError("作者长度不能超过 16 字")
    source_url = (args.source_url or meta.get("source_url") or "").strip()
    if source_url and not source_url.startswith("https://"):
        raise PublishError("阅读原文 URL 必须是 HTTPS 链接")
    cover = args.cover or meta.get("cover")
    out_dir = Path(args.output).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    asset_dir = out_dir / "assets"
    asset_dir.mkdir(exist_ok=True)
    session = requests.Session()
    warnings = []
    uploads = {}
    upload_mode = args.mode == "draft"
    if upload_mode and not args.confirm_upload:
        raise PublishError("上传草稿需要显式传入 --confirm-upload；正式群发不在本 Skill 的功能范围")
    if upload_mode and not cover:
        raise PublishError("上传草稿必须指定封面：--cover 图片路径 或 Markdown frontmatter 的 cover 字段")
    api = api or WeChatApi()
    # Request token only after full local validation of article basics.
    for i, img in enumerate(soup.find_all("img"), start=1):
        src = img.get("src", "")
        if not src:
            raise PublishError(f"第 {i} 张图片缺少 src")
        if src not in uploads:
            raw = image_bytes(src, md_dir, session)
            data, media_type, ext, warning = normalize_image(raw)
            path = asset_dir / f"inline-{len(uploads)+1:03d}{ext}"
            path.write_bytes(data)
            if warning:
                warnings.append(f"第 {i} 张：{warning}（需保留 GIF 动效时请手动在公众号编辑器处理）")
            uploads[src] = (path, data)
        img["src"] = uploads[src][0].relative_to(out_dir).as_posix()
    content = str(soup)
    preview_html = f'''<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title></head><body style="margin:0;background:#f4f6f8;"><main style="max-width:720px;margin:32px auto;background:white;padding:32px;box-sizing:border-box;font-family:system-ui,-apple-system,sans-serif;"><h1 style="font-size:26px;">{html.escape(title)}</h1>{content}</main></body></html>'''
    (out_dir / "preview.html").write_text(preview_html, encoding="utf-8")
    result = {"success": True, "mode": args.mode, "title": title, "images": len(uploads), "preview": str(out_dir / "preview.html"), "warnings": warnings}
    if upload_mode:
        api.get_token()
        # Upload images, and replace sources with WeChat-hosted URLs.
        for src, (local_path, data) in uploads.items():
            wechat_url = api.upload_image(data, local_path.name, "inline")
            for img in soup.find_all("img"):
                if img.get("src") == local_path.relative_to(out_dir).as_posix():
                    img["src"] = wechat_url
        cover_data, _, _, cover_warning = normalize_image(image_bytes(cover, md_dir, session, explicit=True), cover=True)
        if cover_warning:
            warnings.append("封面 GIF 已转换为静态图")
        cover_media_id = api.upload_image(cover_data, "cover.jpg", "cover")
        media_id = api.create_draft(title=title, author=author, digest=digest, content=str(soup), source_url=source_url, cover_id=cover_media_id)
        result.update({"draft_media_id": media_id, "message": "草稿已创建，请到公众号后台草稿箱检查排版并人工发表。未向粉丝群发。"})
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Markdown -> 公众号预览与草稿箱")
    parser.add_argument("markdown", help="Markdown 文件路径")
    parser.add_argument("--mode", choices=("preview", "draft"), default="preview", help="默认仅预览")
    parser.add_argument("--confirm-upload", action="store_true", help="明确同意向公众号草稿箱写入")
    parser.add_argument("--cover", help="封面文件路径或 HTTPS 图片 URL")
    parser.add_argument("--title", help="覆盖标题")
    parser.add_argument("--author", help="作者，最多 16 字")
    parser.add_argument("--digest", help="摘要")
    parser.add_argument("--source-url", help="阅读原文链接")
    parser.add_argument("--env-file", help="凭证配置文件位置（只能在用户私有目录）")
    parser.add_argument("--output", default="wechat-output", help="预览及操作记录的输出文件夹")
    args = parser.parse_args(argv)
    try:
        read_env_file(args.env_file)
        print(json.dumps(generate(args), ensure_ascii=False, indent=2))
        return 0
    except PublishError as exc:
        print(json.dumps({"success": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
