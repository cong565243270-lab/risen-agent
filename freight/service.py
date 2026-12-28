"""Conversation orchestration, review checks and idempotent local handoff."""

import json
import re
import secrets

from . import ai, knowledge, tickets, tracking
from .store import Problem, audit, clean, digest, dump, many, now, one, setting


def chat_row(c, chat):
    x = one(c, "SELECT * FROM chats WHERE id=?", (chat,))
    if not x:
        raise Problem("会话不存在", 404)
    return x


def open_chat(c, code=None, channel="desk"):
    order = tracking.snapshot(c, code) if code else {}
    return c.execute(
        "INSERT INTO chats(code,customer,channel,state,updated) VALUES(?,?,?,'bot',?)",
        (code, order.get("customer"), channel, now()),
    ).lastrowid


def message(c, chat, role, body, nonce=None, meta=None):
    cur = c.execute(
        "INSERT OR IGNORE INTO messages(chat,role,body,meta,created,nonce) VALUES(?,?,?,?,?,?)",
        (
            chat,
            role,
            clean(body, 5000),
            dump(meta or {}),
            now(),
            nonce or secrets.token_hex(14),
        ),
    )
    if cur.rowcount:
        c.execute(
            "UPDATE chats SET updated=?,revision=revision+1 WHERE id=?", (now(), chat)
        )
        return cur.lastrowid


def get_thread(c, chat, public=False):
    x = chat_row(c, chat)
    rows = many(
        c, "SELECT * FROM messages WHERE chat=? ORDER BY id DESC LIMIT 100", (chat,)
    )[::-1]
    if public:
        return {
            "state": x["state"],
            "messages": [
                {k: m[k] for k in ("role", "body", "created", "id")}
                for m in rows
                if m["role"] in ("customer", "staff", "bot", "notice")
            ],
        }
    for m in rows:
        m["meta"] = json.loads(m["meta"])
    t = many(
        c,
        "SELECT t.* FROM tickets t JOIN bindings b ON t.id=b.ticket WHERE b.chat=? ORDER BY id DESC",
        (chat,),
    )
    return dict(
        **x,
        messages=rows,
        tickets=t,
        shipment=tracking.snapshot(c, x["code"]) if x["code"] else None,
    )


def handoff(c, chat, category, actor, note=""):
    row = chat_row(c, chat)
    tid = tickets.create(c, row["code"], chat, category, actor, note)
    if row["state"] != "human":
        message(
            c, chat, "notice", f"人工队列已受理 · 工单 F{tid:05} / Queued for review."
        )
    return tid


def back(c, chat, actor):
    if one(
        c,
        "SELECT t.id FROM tickets t JOIN bindings b ON b.ticket=t.id WHERE b.chat=? AND t.state!='closed'",
        (chat,),
    ):
        raise Problem("请先完结关联工单")
    c.execute(
        "UPDATE chats SET state='bot',revision=revision+1,updated=? WHERE id=?",
        (now(), chat),
    )
    audit(c, actor, "交回客服助手", chat)


def special(q):
    for pattern, category in [
        (
            r"转人工|人工客服|找人工|人工服务|活人|human|real agent|representative",
            "人工咨询",
        ),
        (r"签收.*没(有)?收|未收到|误投|not received|never received", "签收争议"),
        (
            r"改址|改地址|改收件|索赔|理赔|退款|赔偿|破损|投诉|退货|损坏|damage|refund|change.*address|claim|complaint",
            "索赔或改址",
        ),
        (
            r"敏感|电池|危险|违禁|禁运|关税|补料|放行|报关|税费|battery|batteries|hazard|customs|duty",
            "敏感货或关务",
        ),
    ]:
        if re.search(pattern, q, re.IGNORECASE):
            return category
    return ""


def detect_lang(text):
    return "zh" if re.search("[一-龥]", text) else "en"


def inbound(store, chat, body, nonce, actor):
    """Commit inbound text before processing. Never hold the writer lock across inference."""
    q = clean(body, 1200)
    with store.db(True) as c:
        x = chat_row(c, chat)
        mid = message(c, chat, "customer", q, "in:" + clean(nonce, 100))
        if not mid:
            return {"duplicate": True}
        if x["state"] == "human":
            return {"manual": True}
        category = special(q)
        if category:
            return {
                "ticket": handoff(
                    c, chat, category, actor, "客户要求专员处理或触发审核规则"
                )
            }
    return compose(store, chat, detect_lang(q), mid, actor)


def compose(store, chat, lang, mid=None, actor="坐席"):
    en = lang == "en"
    with store.task("support"):
        with store.db() as c:
            x = chat_row(c, chat)
            m = one(
                c,
                "SELECT * FROM messages WHERE chat=? AND role='customer' ORDER BY id DESC LIMIT 1",
                (chat,),
            )
            if not m:
                raise Problem("请先录入客户问题")
            if mid and (m["id"] != mid or x["state"] != "bot"):
                return {"stale": True}
            q = m["body"]
            code = x["code"]
            llm = setting(c, "model", "1") == "1" and ai.ready()
        info = None
        invalid = False
        if code:
            with store.task("tracking"), store.db() as c:
                scope = (x["customer"], code)
                for ref in re.findall(
                    r"(?<![a-zA-Z0-9])[a-zA-Z0-9][a-zA-Z0-9._/-]{4,62}[a-zA-Z0-9]", q
                ):
                    if sum(k.isdigit() for k in ref) < 3:
                        continue
                    try:
                        tracking.resolve(c, ref, scope)
                    except Problem:
                        invalid = True
                if not invalid:
                    info = tracking.snapshot(c, tracking.resolve(c, code, scope))
        with store.task("policy"), store.db() as c:
            docs = knowledge.search(c, q, info["destination"] if info else "")
        category = special(q)
        ask_tracking = bool(
            re.search(
                r"轨迹|物流|快递|查单|查件|查货|运单|单号|签收|收到|到哪|什么时候到|哪里|包裹|多久|送达|派送|tracking|where|parcel|deliver|shipment|[a-z]{2,}[-0-9]{3,}",
                q,
                re.IGNORECASE,
            )
        )
        intent = ""
        if llm and not invalid and not category:
            with store.task("model"):
                intent = ai.classify(q)
        if intent in ("customs", "claim", "person"):
            category = {
                "customs": "敏感货或关务",
                "claim": "索赔或改址",
                "person": "人工咨询",
            }[intent]
        is_track = (
            ask_tracking
            or intent == "tracking"
            or (info and not docs and intent not in ("other", "policy"))
        )
        generic = bool(
            re.search(
                "换单|新单号|变.*单号|new tracking|different tracking|计费|如何|怎么算|how (is|do)",
                q,
                re.IGNORECASE,
            )
        )
        denied = invalid or (not code and is_track and not (generic and docs))
        if denied:
            info = None
            docs = []
            text = (
                "Please verify this order with customer support. No shipment details can be shown yet."
                if en
                else "请先通过客服核实订单归属。验证完成后才能查询这票货的进度。"
            )
        elif category:
            text = (
                "This request requires specialist review. Please avoid sharing identity documents in chat."
                if en
                else "此问题需要专员核实，请勿在聊天窗口提交身份证件。"
            )
            docs = []
        elif info and is_track and not generic:
            text = tracking.description(info, en)
            if info["alerts"]:
                category = info["alerts"][0]
        elif docs and (len(docs) == 1 or docs[0]["score"] > docs[1]["score"]):
            a = docs[0]
            text = (a["english"] if en else a["content"]) or ""
            # Use a relevant passage from long manuals, never dump an entire file into the reply.
            if (
                len(text) > 1200
                and a["excerpt"] in text
                and len(knowledge.terms(q) & knowledge.terms(a["excerpt"])) >= 2
            ):
                text = a["excerpt"]
            if not text or len(text) > 1200:
                text = (
                    "Please ask a specialist to confirm the applicable terms."
                    if en
                    else "需要专员核对适用条款后回复。"
                )
                category = "资料待核实"
            docs = docs[:1]
        else:
            category = "资料待核实"
            text = (
                "Please clarify your route and service so we can verify the applicable rules."
                if en
                else "目前没有找到唯一适用的服务说明，请补充目的地和服务产品，以便专员核实。"
            )
        citations = [
            {k: a[k] for k in ("id", "title", "version", "source", "excerpt")}
            for a in docs[:2]
        ]
        # Keep tracking data immutable. The model writes a separate advisory sentence only.
        actual = False
        if llm and not denied and not category:
            is_facts = info and is_track and not generic
            prompt_q = q
            evidence = text
            if is_facts:
                prompt_q = (
                    "Offer to ask a specialist to follow up IF the customer wants. One question only. Do not repeat any tracking details or numbers. "
                    + q
                )
            with store.task("model"):
                rendered = ai.draft(prompt_q, evidence, en)
            if rendered and (not is_facts or not re.search(r"\d", rendered)):
                actual = True
                text = text + "\n" + rendered if is_facts else rendered
        metadata = {
            "lang": lang,
            "ai": actual,
            "classified": bool(intent),
            "intent": intent,
            "reason": category,
            "denied": denied,
            "citations": citations,
            "shipment": info["revision"] if info else None,
            "question": m["id"],
            "facts": digest(tracking.description(info, en)) if info else None,
        }
        with store.db(True) as c:
            latest = chat_row(c, chat)
            if latest["revision"] != x["revision"] or latest["state"] != x["state"]:
                return {"stale": True}
            if not valid(c, latest, metadata):
                return {"stale": True}
            message(c, chat, "draft", text, meta=metadata)
            audit(c, actor, "生成草稿", chat)
            if mid and category and not denied and x["state"] == "bot":
                return {
                    "ticket": handoff(
                        c, chat, category, actor, "需人工核实，详见会话依据"
                    )
                }
            if (
                mid
                and x["channel"] == "portal"
                and not category
                and not denied
                and setting(c, "auto") == "1"
                and info
                and is_track
                and not generic
                and not info["alerts"]
                and info["signed"] == 0
                and not docs
                and intent == "tracking"
            ):
                # Only a verified, unambiguous factual card. Model prose is never auto-sent.
                message(
                    c, chat, "bot", tracking.description(info, en), "auto:" + str(mid)
                )
                audit(c, "系统", "自动回复事实卡", chat)
        return {"draft": True}


def valid(c, row, meta):
    if meta.get("shipment"):
        s = tracking.snapshot(c, row["code"])
        if s["revision"] != meta["shipment"] or s["customer"] != row["customer"]:
            return False
        if (
            meta.get("facts")
            and digest(tracking.description(s, meta["lang"] == "en")) != meta["facts"]
        ):
            return False
    for doc in meta.get("citations", []):
        if not one(
            c,
            "SELECT id FROM articles WHERE id=? AND state='published' AND scope='public' AND start<=date('now') AND (stop='' OR stop>=date('now'))",
            (doc["id"],),
        ):
            return False
    return True


def send(c, chat, version, body, actor):
    row = chat_row(c, chat)
    if row["revision"] != version:
        raise Problem("会话已变化，请刷新后再提交", 409)
    latest = one(
        c, "SELECT * FROM messages WHERE chat=? ORDER BY id DESC LIMIT 1", (chat,)
    )
    if (
        latest
        and latest["role"] == "draft"
        and not valid(c, row, json.loads(latest["meta"]))
    ):
        raise Problem("依据已更新或失效，请重新生成草稿", 409)
    message(
        c, chat, "staff", clean(body, 4000), "reply:" + str(version), {"actor": actor}
    )
    audit(c, actor, "坐席回复", chat)
