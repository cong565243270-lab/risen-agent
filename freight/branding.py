"""Instance-local RiSen artwork; no modification of upstream package or other instances."""
from io import BytesIO
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont


def _font(size):
    path = Path("C:/Windows/Fonts/segoeuib.ttf")
    return ImageFont.truetype(str(path) if path.exists() else "DejaVuSans-Bold.ttf", size)


@lru_cache(maxsize=3)
def artwork(slot):
    size = (1024, 1024) if slot == "mark" else (753, 289)
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if slot == "mark":
        draw.rounded_rectangle((44, 44, 980, 980), radius=206, fill="#123A66")
        draw.rounded_rectangle((180, 710, 844, 790), radius=40, fill="#27C8AE")
        draw.text((512, 465), "R", fill="white", font=_font(610), anchor="mm")
    else:
        draw.rounded_rectangle((15, 33, 236, 254), radius=48, fill="#123A66")
        draw.text((125, 133), "R", fill="white", font=_font(141), anchor="mm")
        draw.rounded_rectangle((57, 197, 193, 211), radius=7, fill="#27C8AE")
        draw.text((257, 143), "RiSen", fill="#F4F7FE" if slot == "dark" else "#123A66", font=_font(142), anchor="lm")
    buf = BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def provision_branding(client):
    view = client.get("branding").raise_for_status().json()
    files = {s: (s + ".png", artwork(s), "image/png") for s in ("mark", "light", "dark")}
    if view.get("page_title") == "RiSen" and all(view.get(s) for s in files):
        return
    client.put("admin/app-config/branding", data={"show_version": "false", "page_title": "RiSen"}, files=files).raise_for_status()


@lru_cache(maxsize=10)
def static_art(path):
    """Only visual asset URLs; preserve upstream resources and API identifiers."""
    if path in ("/logo_horizontal_dark.png", "/logo_horizontal_white.png"):
        return artwork("light" if path.endswith("dark.png") else "dark"), "image/png"
    if path in ("/favico.svg", "/logo_mark.svg", "/logo_vertical_dark.svg", "/logo_vertical_white.svg"):
        import base64
        data = base64.b64encode(artwork("mark")).decode("ascii")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><image width="1024" height="1024" href="data:image/png;base64,{data}"/></svg>'.encode(), "image/svg+xml")
    sizes = {"/apple-touch-icon.png": 180, "/pwa-192.png": 192, "/pwa-512.png": 512,
             "/octop-mascot-empty.png": 512, "/octop-mascot-tasks.png": 512,
             "/octop-mascot-peek.webp": 512, "/octop-mascot-type.webp": 512}
    if path not in sizes:
        return None
    mark = Image.open(BytesIO(artwork("mark")))
    mark.thumbnail((sizes[path], sizes[path]), Image.Resampling.LANCZOS)
    buf = BytesIO()
    webp = path.endswith(".webp")
    mark.save(buf, format="WEBP" if webp else "PNG")
    return buf.getvalue(), "image/webp" if webp else "image/png"


def install_brand_overlay(app):
    """The freight instance only; core identifiers, legal attribution and other instances stay intact."""
    import json
    import re
    from fastapi.responses import Response

    @app.middleware("http")
    async def risen_brand(request, call_next):
        path = request.url.path
        if request.method == "GET":
            from .sidebar import ASSET, patched_bundle
            if path == ASSET:
                bundle = patched_bundle()
                if bundle is not None:
                    return Response(bundle, media_type="application/javascript", headers={"Cache-Control": "no-store"})
            asset = static_art(path)
            if asset is not None:
                data, media = asset
                return Response(data, media_type=media, headers={"Cache-Control":"no-cache"})
        locale = bool(re.fullmatch(r"/assets/(?:zh|en)\.[A-Za-z0-9_-]+\.js", path))
        manifest = path in ("/manifest.json", "/api/branding/manifest.webmanifest")
        is_dashboard = not path.startswith(("/api/", "/freight/")) and path != "/freight" and "text/html" in request.headers.get("accept", "")
        if request.method == "GET" and (locale or manifest or is_dashboard):
            # Upstream pre-compresses static JS. Rewrite only uncompressed branded responses.
            request.scope["headers"] = [(k,v) for k,v in request.scope["headers"] if k.lower() not in (b"accept-encoding", b"if-none-match", b"if-modified-since")] + [(b"accept-encoding", b"identity")]
        response = await call_next(request)
        if request.method != "GET" or response.status_code != 200 or response.headers.get("content-encoding"):
            return response
        manifest = path in ("/manifest.json", "/api/branding/manifest.webmanifest")
        dashboard = not path.startswith(("/api/", "/freight/")) and path != "/freight" and response.headers.get("content-type","").startswith("text/html")
        locale = bool(re.fullmatch(r"/assets/(?:zh|en)\.[A-Za-z0-9_-]+\.js", path))
        if not (manifest or dashboard or locale):
            return response
        body = b"".join([chunk async for chunk in response.body_iterator])
        if manifest:
            data = json.loads(body)
            data.update(name="RiSen", short_name="RiSen")
            body = json.dumps(data, ensure_ascii=False).encode("utf8")
        elif locale:
            # Only product-facing display phrases; names of upstream components, URLs and attribution stay unchanged.
            for old, new in [("欢迎使用 Octop", "欢迎使用 RiSen"), ("Welcome to Octop", "Welcome to RiSen"), ("Message Octop...", "Message RiSen..."), ("将 Octop 安装为 App", "将 RiSen 安装为 App"), ("Install Octop as an app", "Install RiSen as an app"), ("Install Octop", "Install RiSen"), ('pageTitle:"Octop"', 'pageTitle:"RiSen"')]:
                body = body.replace(old.encode("utf8"), new.encode("utf8"))
        else:
            from .sidebar import modify_html
            body = modify_html(body)
            body = body.replace(b"<title>Octop</title>", b"<title>RiSen</title>").replace(b'content="Octop"', b'content="RiSen"').replace(b'alt="Octop"', b'alt="RiSen"')
        headers = dict(response.headers)
        for name in ("content-length", "etag", "last-modified"):
            headers.pop(name, None)
        headers["cache-control"] = "no-cache, no-store"
        return Response(body, status_code=response.status_code, headers=headers)
