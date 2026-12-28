from .store import Problem, audit, clean, many, now, one, put, setting
from .tracking import snapshot

TEAMS = {
    "清关待补料": "关务组",
    "运输异常": "运输组",
    "记录冲突": "运输组",
    "停滞待查": "运输组",
    "退回中": "售后组",
    "签收争议": "尾程组",
    "索赔或改址": "售后组",
    "敏感货或关务": "关务组",
    "人工咨询": "客服组",
    "资料待核实": "知识组",
}
FLOW = {
    "open": ["working"],
    "working": ["waiting", "followup", "closed"],
    "waiting": ["working", "followup"],
    "followup": ["working", "closed"],
    "closed": ["working"],
}


def create(c, code, chat, category, actor, reason=""):
    if category not in TEAMS:
        raise Problem("无效的工单分类")
    subject = code or f"chat-{chat}"
    ticket = one(
        c,
        "SELECT * FROM tickets WHERE subject=? AND category=? AND state!='closed'",
        (subject, category),
    )
    if not ticket:
        urgent = category in (
            "签收争议",
            "记录冲突",
            "清关待补料",
            "索赔或改址",
            "敏感货或关务",
        )
        tid = c.execute(
            """INSERT INTO tickets VALUES(NULL,?,?,?,?,?,?,'open','',?,?,?,'')""",
            (
                subject,
                code,
                chat,
                category,
                TEAMS[category],
                1 if urgent else 2,
                now() + (3600 if urgent else 14400),
                now(),
                now(),
            ),
        ).lastrowid
        audit(c, actor, "建立工单", tid)
        if reason:
            note(c, tid, actor, reason)
    else:
        tid = ticket["id"]
    if chat:
        c.execute("INSERT OR IGNORE INTO bindings VALUES(?,?)", (chat, tid))
        c.execute(
            "UPDATE chats SET state='human',revision=revision+1,updated=? WHERE id=? AND state!='human'",
            (now(), chat),
        )
    return tid


def note(c, tid, actor, text):
    c.execute(
        "INSERT INTO notes(ticket,actor,body,created) VALUES(?,?,?,?)",
        (tid, actor, clean(text, 1200), now()),
    )


def transition(c, tid, target, body, actor):
    t = one(c, "SELECT * FROM tickets WHERE id=?", (tid,))
    if not t or target not in FLOW[t["state"]]:
        raise Problem("工单状态已更新，请刷新", 409)
    if target == "closed" and not body.strip():
        raise Problem("请填写处理结果")
    if t["state"] == "closed" and one(
        c,
        "SELECT id FROM tickets WHERE subject=? AND category=? AND state!='closed'",
        (t["subject"], t["category"]),
    ):
        raise Problem("相同异常已有在办工单")
    if body.strip():
        note(c, tid, actor, body)
    c.execute(
        "UPDATE tickets SET state=?,owner=?,updated=?,due=?,resolution=? WHERE id=?",
        (
            target,
            actor,
            now(),
            now() + (3600 if t["priority"] == 1 else 14400),
            body if target == "closed" else "",
            tid,
        ),
    )
    if target != "closed":
        c.execute(
            "UPDATE chats SET state='human',revision=revision+1 WHERE id IN (SELECT chat FROM bindings WHERE ticket=?) AND state!='human'",
            (tid,),
        )
    audit(c, actor, "工单状态 " + target, tid)


def detect(c):
    before = one(c, "SELECT COUNT(*) n FROM tickets")["n"]
    for row in many(c, "SELECT code FROM orders"):
        s = snapshot(c, row["code"])
        for alert in s["alerts"]:
            key = "alert:" + s["code"] + ":" + alert
            if setting(c, key) == str(s["revision"]):
                continue
            create(
                c,
                s["code"],
                None,
                alert,
                "系统",
                f"轨迹规则触发 · {s['origin']} → {s['destination']} · {alert}",
            )
            put(c, key, s["revision"])
    return one(c, "SELECT COUNT(*) n FROM tickets")["n"] - before
