"""Version-scoped host sidebar extension; never edits the shared Octop installation."""
import hashlib
import logging
from functools import lru_cache
from pathlib import Path

ASSET = "/assets/index.BWw8Ef3W.js"
SHA256 = "17694f5e8cca6acb5caabb45861ec494bcb79293a74075ae5a0f932149158363"
ANCHOR = 'function NavItemButton({item,active,isMobile,onNavigate,onToggleChatRail,showChatRailToggle,chatRailOpen,role,hasUpdate,t}){'
REVISION = "risen-freight-sidebar-v2"


@lru_cache(maxsize=1)
def patched_bundle():
    import octop
    file = Path(octop.__file__).parent / "dashboard" / ASSET.lstrip("/")
    try:
        raw = file.read_bytes()
        if hashlib.sha256(raw).hexdigest() != SHA256:
            raise ValueError("Octop host bundle version differs")
        src = raw.decode("utf8")
        if src.count(ANCHOR) != 1:
            raise ValueError("host navigation hook is not unique")
        extension = (Path(__file__).parent / "web" / "host-sidebar.js").read_text(encoding="utf8")
        hook = 'if(item.path===RISEN_FREIGHT_BASE)return jsxRuntimeExports.jsx(RiSenFreightNav,{item,onNavigate,isMobile,t});'
        return src.replace(ANCHOR, extension + "\n" + ANCHOR + hook, 1).encode("utf8")
    except (OSError, ValueError):
        logging.getLogger(__name__).warning("RiSen parent/child navigation unavailable for this dashboard build; using application-local navigation")
        return None


def modify_html(body):
    if patched_bundle() is None:
        return body
    # Import map gives the patched entry a distinct cache key, including relative
    # imports from lazily-loaded host modules. It keeps a single React module graph.
    import json
    target = ASSET + "?" + REVISION
    mapping = json.dumps({"imports": {ASSET: target}}, separators=(",", ":"))
    tag = ('<script type="importmap">' + mapping + '</script>').encode("utf8")
    return body.replace(b'<script type="module" crossorigin', tag + b'<script type="module" crossorigin', 1)
