"""Inbound adapters. No network transmission without explicit provider configuration."""

import hashlib
import hmac
import json
import os
import time

import httpx

from . import tickets, tracking
from .store import Problem, audit, many, now


def decode(raw):
    try:
        return json.loads(raw)
    except (ValueError, UnicodeError):
        raise Problem("请求体应为 JSON")


def provider(c, data):
    ref = tracking.ident(data.get("number"))
    legs = many(c, "SELECT * FROM legs WHERE ref=?", (ref,))
    if len(legs) != 1:
        raise Problem("未找到唯一运输段，需要先在订单中绑定运单号", 409)
    leg = legs[0]
    info = data.get("track_info") or {}
    mapping = {
        "InfoReceived": "created",
        "PickedUp": "picked_up",
        "InTransit": "transit",
        "AvailableForPickup": "pickup",
        "OutForDelivery": "out",
        "DeliveryFailure": "exception",
        "Delivered": "delivered",
        "Exception": "exception",
        "Expired": "exception",
    }
    events = [
        e
        for p in (info.get("tracking") or {}).get("providers", [])
        for e in p.get("events", []) or []
    ]
    if info.get("latest_event"):
        e = info["latest_event"]
        events.append(
            {
                **e,
                "stage": e.get("stage")
                or (info.get("latest_status") or {}).get("status"),
            }
        )
    added = ignored = 0
    for e in events:
        state = mapping.get(e.get("stage"))
        if not state:
            ignored += 1
            continue
        loc = e.get("address") or {}
        place = (
            loc.get("city") or loc.get("state") or loc.get("country") or "未提供城市"
        )
        stamp = e.get("time_iso") or e.get("time_utc")
        try:
            tracking.at(stamp)
        except Problem:
            ignored += 1
            continue
        added += tracking.add_scan(
            c, {**leg, "location": place, "state": state, "happened": stamp}, "17TRACK"
        )
    if added:
        c.execute("UPDATE orders SET updated=? WHERE code=?", (now(), leg["code"]))
    audit(c, "17TRACK", "同步结果", f"{added} 条新增 / {ignored} 条需复核")
    return {"added": added, "ignored": ignored, "tickets": tickets.detect(c)}


def webhook(store, kind, raw, headers):
    if len(raw) > 4_000_000:
        raise Problem("报文过大", 413)
    if kind == "tms":
        key = os.getenv("FREIGHT_TMS_SECRET", "")
        ts = headers.get("x-timestamp", "")
        if (
            not key
            or len(ts) != 10
            or not ts.isascii()
            or not ts.isdigit()
            or abs(time.time() - int(ts)) > 300
        ):
            raise Problem("来源未确认", 403)
        expected = hmac.new(
            key.encode(), ts.encode() + b"." + raw, hashlib.sha256
        ).hexdigest()
        provided = headers.get("x-signature", "")
    elif kind == "17track":
        key = os.getenv("FREIGHT_TRACK_KEY", "")
        if not key:
            raise Problem("未启用此通道", 403)
        expected = hashlib.sha256(raw + b"/" + key.encode()).hexdigest()
        provided = headers.get("sign", "")
    else:
        raise Problem("未知通道", 404)
    if not provided.isascii() or not hmac.compare_digest(expected, provided):
        raise Problem("来源未确认", 403)
    payload = decode(raw)
    if not isinstance(payload, dict):
        raise Problem("格式错误")
    with store.task("import"), store.db(True) as c:
        receipt = kind + ":" + hashlib.sha256(raw).hexdigest()
        if not c.execute(
            "INSERT OR IGNORE INTO receipts VALUES(?,?)", (receipt, now())
        ).rowcount:
            return {"duplicate": True}
        if kind == "tms":
            result = tracking.ingest(c, payload.get("rows"), "TMS", "TMS")
            result["tickets"] = tickets.detect(c)
            return result
        if payload.get("event") != "TRACKING_UPDATED":
            audit(c, "17TRACK", "收到非更新事件")
            return {"skipped": True}
        return provider(c, payload.get("data") or {})


def pull(store, ref, operation):
    token = os.getenv("FREIGHT_TRACK_KEY")
    if not token or operation not in ("register", "gettrackinfo"):
        raise Problem("未配置 17TRACK")
    ref = tracking.ident(ref)
    with store.db() as c:
        if len(many(c, "SELECT * FROM legs WHERE ref=?", (ref,))) != 1:
            raise Problem("请指定已绑定的唯一运单号")
    try:
        with httpx.Client(timeout=12, trust_env=False) as client:
            r = client.post(
                "https://api.17track.net/track/v2.4/" + operation,
                headers={"17token": token},
                json=[{"number": ref}],
            )
            r.raise_for_status()
            data = r.json()
        accepted = data.get("data", {}).get("accepted", [])
        if (
            data.get("code") != 0
            or not accepted
            or accepted[0]["number"].upper() != ref
        ):
            raise Problem("服务商未受理，请核对账号、单号及额度")
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise Problem("承运商服务暂不可用，已保留原快照", 502)
    with store.db(True) as c:
        if operation == "register":
            audit(c, "17TRACK", "注册追踪")
            return {"registered": True}
        return provider(c, accepted[0])
