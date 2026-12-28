"""Order, piece, leg and scan reconciliation. No customer identity comes from a model."""

import csv
import io
import re
from datetime import datetime

from .store import Problem, audit, clean, digest, dump, many, now, one

STATES = {
    "created": ("已下单", "label created"),
    "picked_up": ("已揽收", "collected"),
    "transit": ("运输中", "in transit"),
    "arrived": ("已到港", "arrived at the hub"),
    "customs": ("清关中", "under customs clearance"),
    "hold": ("清关待补料", "pending customs documents"),
    "cleared": ("已放行", "cleared customs"),
    "sorting": ("分拨中", "at the sorting centre"),
    "out": ("派送中", "out for delivery"),
    "delivered": ("已签收", "delivered"),
    "pickup": ("待自提", "available for pickup"),
    "exception": ("运输异常", "a transport exception"),
    "return": ("退回中", "being returned"),
    "conflict": ("记录冲突", "conflicting records"),
    "pending": ("暂无轨迹", "no tracking information"),
}
COLUMNS = [
    "code",
    "customer",
    "origin",
    "destination",
    "product",
    "mode",
    "threshold",
    "piece",
    "ref",
    "carrier",
    "stage",
    "state",
    "location",
    "happened",
    "source",
    "external",
    "eta",
]
LABELS = [
    "公司订单号",
    "客户编号",
    "始发地",
    "目的地",
    "产品",
    "运输方式",
    "停滞小时",
    "包裹编号",
    "运单号",
    "承运商",
    "运输段",
    "状态",
    "地点",
    "发生时间",
    "来源",
    "事件编号",
    "预计送达",
]
HIDDEN = "未找到可查询的订单，请核对号码和访问范围"


def ident(s):
    s = clean(s, 64).upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._/-]{0,63}", s):
        raise Problem("单号与客户编号仅支持字母、数字及 . _ / -")
    return s


def at(value):
    try:
        d = datetime.fromisoformat(str(value).strip())
        if not d.tzinfo or d.year < 1990 or d.year > 2100:
            raise ValueError()
        return d.isoformat(timespec="seconds"), int(d.timestamp())
    except (TypeError, ValueError, OverflowError, OSError):
        raise Problem("时间需带时区，例如 2026-12-27T16:20:00+01:00")


def csv_rows(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    mapping = dict(zip(LABELS, COLUMNS))
    return [
        {mapping.get(k.strip(), k.strip()): v for k, v in row.items() if k}
        for row in reader
    ]


def add_scan(c, row, source_override=None):
    code, piece, ref = map(ident, [row.get(k) for k in ("code", "piece", "ref")])
    carrier = clean(row.get("carrier"), 64)
    source = source_override or clean(row.get("source") or carrier, 64)
    state = clean(row.get("state"), 32)
    state = next((k for k, v in STATES.items() if state == v[0]), state)
    if state not in STATES or state in ("conflict", "pending"):
        raise Problem("状态不在支持列表中")
    happened, ts = at(row.get("happened"))
    if ts > now() + 900:
        raise Problem("扫描发生时间晚于当前时间，请检查时区")
    eta = at(row["eta"])[0] if row.get("eta") else ""
    loc = clean(row.get("location"), 80)
    ext = clean(row.get("external"), 100, False)
    key = digest(
        dump([code, piece, ref, carrier, source, ext or [happened, state, loc]])
    )
    old = one(c, "SELECT * FROM scans WHERE external=?", (key,))
    if old:
        if any(
            old[k] != v
            for k, v in {
                "state": state,
                "location": loc,
                "stamp": ts,
                "eta": eta,
            }.items()
        ):
            raise Problem("事件编号与已登记内容冲突，请用新编号追加更正")
        return 0
    c.execute(
        """INSERT INTO scans(code,piece,ref,carrier,state,location,happened,stamp,received,source,external,eta)
                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
        (code, piece, ref, carrier, state, loc, happened, ts, now(), source, key, eta),
    )
    return 1


def ingest(c, rows, actor, source_override=None):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 3000:
        raise Problem("一次需提交 1 至 3000 行轨迹")
    changed = set()
    count = 0
    for n, r in enumerate(rows, 2):
        try:
            if not isinstance(r, dict):
                raise Problem("每行必须是键值对象")
            code, customer, piece, ref = [
                ident(r.get(k)) for k in ("code", "customer", "piece", "ref")
            ]
            origin, dest, product, mode, carrier, stage = [
                clean(r.get(k), 64)
                for k in (
                    "origin",
                    "destination",
                    "product",
                    "mode",
                    "carrier",
                    "stage",
                )
            ]
            old = one(c, "SELECT * FROM orders WHERE code=?", (code,))
            threshold = str(r.get("threshold") or (old["threshold"] if old else 72))
            if not threshold.isdigit() or not 1 <= int(threshold) <= 8760:
                raise Problem("停滞阈值需为 1 至 8760 小时")
            fields = (customer, origin, dest, product, mode)
            if old:
                if (
                    tuple(
                        old[k]
                        for k in (
                            "customer",
                            "origin",
                            "destination",
                            "product",
                            "mode",
                        )
                    )
                    != fields
                ):
                    raise Problem("订单归属、线路或产品不一致，已拒绝整批提交")
                if old["threshold"] != int(threshold):
                    raise Problem("同一订单的停滞阈值必须一致")
            else:
                c.execute(
                    "INSERT INTO orders VALUES(?,?,?,?,?,?,?,?)",
                    (code, *fields, int(threshold), now()),
                )
            c.execute("INSERT OR IGNORE INTO pieces VALUES(?,?)", (code, piece))
            c.execute(
                "INSERT OR IGNORE INTO legs VALUES(?,?,?,?,?)",
                (code, piece, ref, carrier, stage),
            )
            if add_scan(c, r, source_override):
                count += 1
                changed.add(code)
        except Problem as exc:
            raise Problem(f"第 {n} 行 · {exc.msg}")
    for code in changed:
        c.execute("UPDATE orders SET updated=? WHERE code=?", (now(), code))
    audit(c, actor, "同步轨迹", f"{count} 条新增")
    return {"added": count, "duplicates": len(rows) - count, "orders": len(changed)}


def resolve(c, query, scope=None):
    """Scope is a trusted (customer,code) pair issued after staff verification."""
    key = ident(query)
    sql = "SELECT DISTINCT o.code FROM orders o LEFT JOIN legs l ON l.code=o.code WHERE (o.code=? OR l.ref=?)"
    args = [key, key]
    if scope is not None:
        sql += " AND o.customer=? AND o.code=?"
        args.extend(scope)
    found = many(c, sql, args)
    if len(found) != 1:
        raise Problem(HIDDEN, 404)
    return found[0]["code"]


def snapshot(c, code):
    order = one(c, "SELECT * FROM orders WHERE code=?", (code,))
    if not order:
        raise Problem(HIDDEN, 404)
    pieces = []
    signed = 0
    alerts = set()
    rows = many(
        c,
        """SELECT s.*,l.stage FROM scans s JOIN legs l USING(code,piece,ref,carrier)
                   WHERE s.code=? ORDER BY s.piece,s.stamp DESC,s.id DESC""",
        (code,),
    )
    groups = {}
    for r in rows:
        r["label"] = STATES[r["state"]][0]
        groups.setdefault(r["piece"], []).append(r)
    for name, events in groups.items():
        last = events[0]
        state = last["state"]
        tied = any(e["stamp"] == last["stamp"] and e["state"] != state for e in events)
        if tied or (
            state not in ("return", "delivered")
            and any(e["state"] == "delivered" for e in events)
        ):
            state = "conflict"
        if state == "delivered":
            signed += 1
        age = max(0, (now() - last["stamp"]) // 3600)
        stalled = (
            state not in ("delivered", "return", "hold", "exception", "conflict")
            and age >= order["threshold"]
        )
        if stalled:
            alerts.add("停滞待查")
        if state in ("hold", "exception", "conflict", "return"):
            alerts.add(STATES[state][0])
        pieces.append(
            {
                "name": name,
                "state": state,
                "label": STATES[state][0],
                "age": age,
                "stalled": stalled,
                "events": events,
            }
        )
    if not pieces:
        raise Problem(HIDDEN, 404)
    total = len(pieces)
    label = (
        "部分签收"
        if 0 < signed < total
        else (
            pieces[0]["label"] if len({p["state"] for p in pieces}) == 1 else "多件在途"
        )
    )
    revision = max(r["id"] for r in rows)
    return dict(
        **order,
        pieces=pieces,
        signed=signed,
        total=total,
        label=label,
        alerts=sorted(alerts),
        revision=revision,
    )


def card(s):
    return {k: v for k, v in s.items() if k != "pieces"} | {
        "last": max(p["events"][0]["stamp"] for p in s["pieces"])
    }


def public_tracking(s):
    return {
        "code": s["code"],
        "label": s["label"],
        "signed": s["signed"],
        "total": s["total"],
        "pieces": [
            {
                "name": f"包裹 {i}",
                "label": p["label"],
                "events": []
                if p["state"] == "conflict"
                else [
                    {k: e[k] for k in ("happened", "location", "label", "source")}
                    for e in p["events"][:12]
                ],
            }
            for i, p in enumerate(s["pieces"], 1)
        ],
    }


def description(s, en=False):
    out = [
        f"{s['signed']} of {s['total']} parcels delivered."
        if en
        else f"这票共 {s['total']} 件，已签收 {s['signed']} 件。"
    ]
    for i, p in enumerate(s["pieces"][:8], 1):
        e = p["events"][0]
        stamp = e["happened"].replace("T", " ")
        label = STATES[p["state"]][int(en)]
        if p["state"] == "conflict":
            out.append(
                f"Parcel {i} has conflicting scan records and needs review."
                if en
                else f"第 {i} 件的轨迹存在冲突，需要人工核实。"
            )
            continue
        out.append(
            (f"Parcel {i} · {label} · " if en else f"第 {i} 件 · {label} · ")
            + f"{e['location']} · {stamp} ({e['source']})"
        )
        if p["stalled"]:
            out.append(
                "No recent scan. This does not establish loss."
                if en
                else "该件已超过线路更新间隔，暂不能据此认定丢失。"
            )
        if (
            e["eta"]
            and at(e["eta"])[1] > now()
            and p["state"] not in ("hold", "delivered", "return", "exception")
            and not p["stalled"]
        ):
            out.append(
                (
                    "Estimated, subject to updates: "
                    if en
                    else "承运商预计送达，实际以更新为准　"
                )
                + e["eta"]
            )
    if s["total"] > 8:
        out.append(
            "See the full list for remaining parcels."
            if en
            else "其余包裹请查看完整清单。"
        )
    if s["signed"] < s["total"] and not any(
        p["events"][0]["eta"] and at(p["events"][0]["eta"])[1] > now()
        for p in s["pieces"]
    ):
        out.append(
            "There is no confirmed delivery estimate yet."
            if en
            else "目前暂无可确认的预计送达时间。"
        )
    return "\n".join(out)
