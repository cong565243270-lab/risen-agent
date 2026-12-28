"""Octop extension. Authenticated staff APIs and separate, capability-scoped local views."""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import threading
from contextlib import nullcontext
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from octop.api.deps import current_user
from octop.infra.users.groups import RESOURCE_PLUGIN, GroupAccess
from octop.infra.users.permissions import user_has_permission

from . import ai, integrations, knowledge, seed, service, tickets, tracking
from .store import (
    HOME,
    Problem,
    Store,
    audit,
    clean,
    digest,
    dump,
    issue,
    many,
    now,
    one,
    put,
    setting,
    use,
)
from .ui import render

PILOT = os.getenv("FREIGHT_PROFILE", "pilot") == "pilot"
HQ = Path(
    os.getenv(
        "AGENT_HQ_HTML",
        Path.home() / "Documents/Codex/2026-12-15/wo/outputs/agent-hq/docs/index.html",
    )
)
db = Store(HOME / "freight.sqlite")
server_ref = None
router = APIRouter()
staff_api = APIRouter(prefix="/api/freight")
if PILOT:
    seed.seed(db)
sessions = {}
limits = {}
guard = threading.Lock()


def allowed(user):
    if not user or not user_has_permission(user, "plugin_app:freight:desk"):
        return False
    if not server_ref.plugin_manager.get_enabled_app("freight", "desk"):
        return False
    return GroupAccess(server_ref.services.repos).allows(
        user_id=user.id,
        is_admin=user.is_admin,
        resource_type=RESOURCE_PLUGIN,
        resource_key="freight",
        is_owner=False,
    )


current_identity = Depends(current_user)


def staff(user=current_identity):
    if not allowed(user):
        raise HTTPException(403, "请联系管理员开通物流工作台")
    return user


staff_identity = Depends(staff)


def throttle(name, count):
    with guard:
        old = now() - 60
        if len(limits) > 1000:
            for k in list(limits):
                if not limits[k] or limits[k][-1] < old:
                    limits.pop(k)
        recent = [t for t in limits.get(name, []) if t > old]
        if len(recent) >= count:
            raise Problem("操作频繁，请稍后再试", 429)
        limits[name] = recent + [now()]


def tool(kind, q, destination=""):
    """LangGraph supplies the authenticated API user. No IM fallback to the owner's ID."""
    from langgraph.config import get_config

    try:
        uid = (get_config().get("configurable") or {}).get("octop_api_user")
        if not uid or not allowed(server_ref.user_manager.get_by_id(int(uid))):
            return "请使用已授权的 RiSen 员工账号在网页内查询。"
        with db.task(kind), db.db() as c:
            audit(c, uid, "专家工具 " + kind)
            if kind == "tracking":
                s = tracking.snapshot(c, tracking.resolve(c, q))
                return ("练习库 · " if PILOT else "") + tracking.description(s)
            if kind == "ticket":
                return dump(
                    many(
                        c,
                        "SELECT category,team,count(*) n FROM tickets WHERE state!='closed' GROUP BY category,team",
                    )
                )
            hits = knowledge.search(c, q, destination, True)[:3]
            return (
                dump(
                    [
                        {
                            k: a[k]
                            for k in ("title", "version", "source", "scope", "excerpt")
                        }
                        for a in hits
                    ]
                )
                if hits
                else "未找到有效资料"
            )
    except Problem as e:
        return e.msg


@router.get("/freight/status")
def status():
    return {"instance": digest(str(HOME))[:16], "service": "freight"}


@router.get("/freight")
def desk():
    return HTMLResponse(render("desk"), headers={"Cache-Control": "no-store"})


@staff_api.post("/desktop")
def desktop(req: Request, user=staff_identity):
    if not user.is_admin or req.client.host != "127.0.0.1":
        raise HTTPException(403)
    ticket = secrets.token_urlsafe(36)
    with guard:
        for k in list(sessions):
            if sessions[k][0] < now():
                sessions.pop(k)
        sessions[digest(ticket)] = (now() + 45, req.headers["authorization"][7:])
    return {"ticket": ticket}


@router.post("/freight/desktop")
def exchange(d: dict, req: Request):
    if req.client.host != "127.0.0.1":
        raise HTTPException(403)
    with guard:
        exp, token = sessions.pop(digest(d.get("ticket", "")), (0, None))
    if exp < now():
        raise Problem("快捷登录已过期，请重新运行启动程序", 401)
    return JSONResponse({"token": token}, headers={"Cache-Control": "no-store"})


def recent_chats(c):
    return many(
        c,
        """SELECT c.*, (SELECT body FROM messages WHERE chat=c.id AND role='customer' ORDER BY id DESC LIMIT 1) AS question,
               (SELECT role FROM messages WHERE chat=c.id ORDER BY id DESC LIMIT 1) AS lastrole
               FROM chats c ORDER BY c.updated DESC,c.id DESC LIMIT 200""",
    )


@staff_api.get("/chats")
def chat_updates(user=staff_identity):
    with db.db() as c:
        return recent_chats(c)


@staff_api.get("/overview")
def overview(user=staff_identity):
    with db.db() as c:
        chats = recent_chats(c)
        orders = many(c, "SELECT code FROM orders ORDER BY updated DESC,code LIMIT 300")
        cards = [tracking.card(tracking.snapshot(c, r["code"])) for r in orders]
        queue = many(
            c,
            "SELECT * FROM tickets ORDER BY (state='closed'),priority,due,id LIMIT 500",
        )
        kb = many(
            c,
            "SELECT id,title,version,scope,lane,source,keywords,start,stop,state,updated,owner,reviewer FROM articles ORDER BY id DESC LIMIT 300",
        )
        events = read_events(c, 0, 50, True)
        audit_log = (
            many(c, "SELECT * FROM audit ORDER BY id DESC LIMIT 60")
            if user.is_admin
            else []
        )
        return {
            "pilot": PILOT,
            "user": user.label,
            "admin": user.is_admin,
            "chats": chats,
            "orders": cards,
            "tickets": queue,
            "articles": kb,
            "hq": HQ.is_file(),
            "events": events,
            "audit": audit_log,
            "auto": setting(c, "auto") == "1",
            "model": setting(c, "model", "1") == "1",
            "tms": bool(os.getenv("FREIGHT_TMS_SECRET")),
            "track": bool(os.getenv("FREIGHT_TRACK_KEY")),
            "teams": tickets.TEAMS,
            "flow": tickets.FLOW,
            "columns": tracking.COLUMNS,
            "labels": tracking.LABELS,
            "states": tracking.STATES,
        }


@staff_api.get("/health")
def health(user=staff_identity):
    return {"ready": ai.ready()}


@staff_api.get("/events")
def read_feed(user=staff_identity):
    with db.db() as c:
        return read_events(c, 0, 80, True)


def read_events(c, after, limit, desc=False):
    order = "DESC" if desc else "ASC"
    rows = many(
        c,
        "SELECT * FROM board WHERE id>? ORDER BY id " + order + " LIMIT ?",
        (after, limit),
    )
    return [dict(**json.loads(r["body"]), seq=r["id"], ts=r["created"]) for r in rows]


def number(value):
    try:
        n = int(value)
        if n < 1 or n > 2**50:
            raise ValueError()
        return n
    except (TypeError, ValueError):
        raise Problem("记录编号无效")


@staff_api.post("/action")
def action(d: dict, req: Request, user=staff_identity):
    op = d.get("op")
    actor = user.username
    if (
        op in ("ingest", "publish", "settings", "provider", "threshold", "revoke")
        and not user.is_admin
    ):
        raise Problem("该操作仅管理员可用", 403)
    if op == "extract":
        return {
            "text": knowledge.extract(clean(d.get("name"), 180), d.get("encoded", ""))
        }
    if op == "provider":
        return integrations.pull(db, d.get("ref"), d.get("action"))
    if op == "ingest":
        rows = (
            tracking.csv_rows(clean(d.get("csv"), 4_000_000))
            if "csv" in d
            else d.get("rows")
        )
        with db.task("import"), db.db(True) as c:
            result = tracking.ingest(c, rows, actor)
            return dict(**result, tickets=tickets.detect(c))
    if op == "draft":
        return service.compose(
            db, number(d.get("chat")), d.get("lang", "zh"), actor=actor
        )
    if op == "ask":
        chat = d.get("chat")
        if not chat:
            with db.db(True) as c:
                code = tracking.resolve(c, d.get("ref")) if d.get("ref") else None
                chat = service.open_chat(c, code)
        result = service.inbound(db, number(chat), d.get("body"), d.get("nonce"), actor)
        return dict(**result, chat=chat)
    if op == "lookup":
        with db.task("tracking"), db.db() as c:
            code = tracking.resolve(c, d.get("ref"))
            audit(c, actor, "查件", code)
            return tracking.snapshot(c, code)
    if op == "search":
        with db.task("policy"), db.db() as c:
            return knowledge.search(
                c, clean(d.get("query"), 1200), d.get("lane", ""), True
            )
    monitor = (
        db.task("ticket")
        if op in ("handoff", "ticket", "process", "detect", "back")
        else nullcontext()
    )
    with monitor, db.db(op not in ("thread", "ticket_detail", "article")) as c:
        if op == "thread":
            return service.get_thread(c, number(d.get("chat")))
        if op == "send":
            service.send(
                c,
                number(d.get("chat")),
                int(d.get("revision", -1)),
                d.get("body"),
                actor,
            )
        elif op == "handoff":
            return {
                "ticket": service.handoff(
                    c,
                    number(d.get("chat")),
                    d.get("category", "人工咨询"),
                    actor,
                    d.get("note", ""),
                )
            }
        elif op == "back":
            service.back(c, number(d.get("chat")), actor)
        elif op == "ticket":
            code = tracking.resolve(c, d.get("code"))
            return {
                "ticket": tickets.create(
                    c, code, None, d.get("category"), actor, d.get("note", "")
                )
            }
        elif op == "ticket_detail":
            tid = number(d.get("id"))
            return {
                "notes": many(
                    c, "SELECT * FROM notes WHERE ticket=? ORDER BY id", (tid,)
                ),
                "chats": many(c, "SELECT chat FROM bindings WHERE ticket=?", (tid,)),
            }
        elif op == "process":
            tickets.transition(
                c,
                number(d.get("id")),
                d.get("state"),
                clean(d.get("note"), 1200, False),
                actor,
            )
        elif op == "detect":
            return {"new": tickets.detect(c)}
        elif op == "threshold":
            code = tracking.resolve(c, d.get("code"))
            value = number(d.get("hours"))
            if value > 8760:
                raise Problem("最长 8760 小时")
            c.execute("UPDATE orders SET threshold=? WHERE code=?", (value, code))
            audit(c, actor, "修改停滞时限", code)
            tickets.detect(c)
        elif op == "article":
            a = one(c, "SELECT * FROM articles WHERE id=?", (number(d.get("id")),))
            if not a:
                raise Problem("资料不存在")
            return a
        elif op == "save":
            return {"id": knowledge.new_article(c, d, actor)}
        elif op == "publish":
            knowledge.publish(c, number(d.get("id")), d.get("state"), actor)
        elif op == "settings":
            if d.get("key") not in ("model", "auto") or not isinstance(
                d.get("value"), bool
            ):
                raise Problem("开关参数无效")
            put(c, d["key"], int(d["value"]))
            audit(c, actor, "调整配置 " + d["key"], int(d["value"]))
        elif op == "invite":
            code = tracking.resolve(c, d["code"]) if d.get("code") else ""
            if code and d.get("verified") is not True:
                raise Problem("请先核验客户归属")
            token = issue(c, "invite", code, 900)
            audit(c, actor, "签发客户单次链接", code or "访客")
            return {"link": str(req.base_url) + "freight/customer#" + token}
        elif op == "revoke":
            c.execute("DELETE FROM access WHERE kind IN ('invite','portal')")
            audit(c, actor, "撤销客户会话")
        elif op == "board":
            return {
                "link": str(req.base_url)
                + "freight/board#"
                + issue(c, "board-pass", user.id, 60)
            }
        else:
            raise Problem("未知操作")
    return {"ok": True}


@router.get("/freight/customer")
def portal():
    return HTMLResponse(
        render("customer"),
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


@router.post("/freight/customer")
def portal_call(d: dict, req: Request):
    op = d.get("op")
    if op == "connect":
        throttle("connect:" + req.client.host, 50)
        with db.db(True) as c:
            code = use(c, clean(d.get("ticket"), 120), "invite", True) or None
            chat = service.open_chat(c, code, "portal")
            token = issue(c, "portal", chat, 7200)
            return {"token": token}
    with db.db() as c:
        chat = int(use(c, req.headers.get("x-freight-session"), "portal"))
        row = service.chat_row(c, chat)
        if op == "read":
            data = service.get_thread(c, chat, True)
            if row["code"]:
                code = tracking.resolve(c, row["code"], (row["customer"], row["code"]))
                data["shipment"] = tracking.public_tracking(tracking.snapshot(c, code))
            return dict(**data, pilot=PILOT)
    throttle("chat:" + str(chat), 12)
    if op == "ask":
        return service.inbound(db, chat, d.get("body"), d.get("nonce"), "客户")
    if op == "handoff":
        with db.task("ticket"), db.db(True) as c:
            if service.chat_row(c, chat)["state"] == "human":
                return {"manual": True}
            return {"ticket": service.handoff(c, chat, "人工咨询", "客户")}
    raise Problem("未知操作")


@router.post("/freight/hook/{kind}")
async def hook(kind: str, req: Request):
    raw = bytearray()
    async for chunk in req.stream():
        raw.extend(chunk)
        if len(raw) > 4_000_000:
            raise Problem("报文过大", 413)
    try:
        return await asyncio.to_thread(
            integrations.webhook, db, kind, bytes(raw), req.headers
        )
    except (ValueError, TypeError, AttributeError, KeyError):
        raise Problem("报文格式有误")


@router.get("/freight/board")
def board():
    return HTMLResponse("""<!doctype html><html lang=zh-CN><meta charset=utf-8><title>物流运营 · Agent HQ</title>
<style>body{margin:0;display:flex;height:100vh;flex-direction:column;color:white;background:#102235;font:14px Microsoft YaHei}header{padding:12px 20px}span{color:#8fe7ca}iframe{border:0;flex:1;width:100%}</style>
<header>国际物流 · 岗位运行监控　<span id="status">正在验证会话</span>　仅展示已脱敏的任务，进度和消耗以工作台记录为准</header>
<script>(async()=>{const el=document.querySelector('span'),t=location.hash.slice(1);history.replaceState(null,'',location.pathname);
if(t){let r=await fetch('/freight/board/open',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ticket:t})});if(!r.ok){el.textContent='链接已过期，请从工作台重新打开';return}}
let f=document.createElement('iframe');f.src='/freight/board/view?live=/freight/board/events&noboot=1&noroam=1&q=1';document.body.append(f);
el.textContent='通过 SSE 连接真实工作事件 · 30 分钟内有效';})();</script>""")


@router.post("/freight/board/open")
def board_open(d: dict):
    with db.db(True) as c:
        uid = use(c, clean(d.get("ticket"), 120), "board-pass", True)
        key = issue(c, "board", uid, 1800)
    res = JSONResponse({"ok": True})
    res.set_cookie(
        "freight_board",
        key,
        httponly=True,
        samesite="strict",
        max_age=1800,
        path="/freight/board",
    )
    return res


def check_screen(req):
    with db.db() as c:
        uid = use(c, req.cookies.get("freight_board"), "board")
    if not allowed(server_ref.user_manager.get_by_id(int(uid))):
        raise Problem("无权限", 403)


@router.get("/freight/board/view")
def view(req: Request):
    check_screen(req)
    if not HQ.is_file():
        raise Problem("本机未找到 Agent HQ，可在工作台查看实时任务列表", 404)
    return HTMLResponse(
        HQ.read_bytes(),
        headers={
            "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src data: blob: 'self'; connect-src 'self'; frame-ancestors 'self'"
        },
    )


@router.get("/freight/board/events")
async def stream(req: Request):
    check_screen(req)

    async def generate():
        with db.db() as c:
            lastid = one(c, "SELECT COALESCE(MAX(id),0) n FROM board")["n"]
        # Reset and replay the short window once per connection to avoid double counting.
        cursor = max(0, lastid - 90)
        yield 'data: {"type":"reset"}\n\n'
        beats = 0
        while not await req.is_disconnected():
            if beats % 20 == 0:
                try:
                    check_screen(req)
                except Problem:
                    return
            with db.db() as c:
                events = read_events(c, cursor, 100)
            for e in events:
                cursor = e.pop("seq")
                yield f"id: {cursor}\ndata: {dump(e)}\n\n"
            if beats % 20 == 0:
                yield ": connected\n\n"
            beats += 1
            await asyncio.sleep(0.6)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


class Extension:
    def configure_app(self, app, server):
        global server_ref
        server_ref = server
        app.include_router(router)
        app.include_router(staff_api)
        from .branding import install_brand_overlay
        install_brand_overlay(app)

        @app.exception_handler(Problem)
        async def handle(request, exc):
            return JSONResponse(
                {"detail": exc.msg, "message": exc.msg}, status_code=exc.status
            )

    async def on_startup(self, server):
        self.scanner = asyncio.create_task(self.monitor())

    async def on_shutdown(self, server):
        if hasattr(self, "scanner"):
            self.scanner.cancel()

    async def monitor(self):
        def run():
            with db.db(True) as c:
                tickets.detect(c)

        while True:
            await asyncio.sleep(300)
            try:
                await asyncio.to_thread(run)
            except Exception:
                import logging

                logging.getLogger("freight").exception("Anomaly scan failed")


extension = Extension()
