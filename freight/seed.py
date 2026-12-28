"""Isolated practice data. The business profile never calls this function."""

from datetime import datetime, timedelta, timezone

from . import knowledge, service, tickets, tracking
from .store import now, put, setting


def seed(db):
    with db.db(True) as c:
        if setting(c, "seed"):
            return
        rows = []
        examples = [
            (
                "GL-260102",
                "CNY-01",
                "深圳",
                "法兰克福",
                "欧洲专线",
                "空运",
                [
                    ("A", "DE210201", "DHL", "delivered", 4, "法兰克福"),
                    ("B", "DE210202", "DHL", "sorting", 2, "法兰克福"),
                ],
            ),
            (
                "GL-260103",
                "CNY-02",
                "上海",
                "巴黎",
                "欧洲专线",
                "空运",
                [("A", "FR210315", "Chronopost", "hold", 7, "戴高乐机场")],
            ),
            (
                "GL-260104",
                "CNY-01",
                "杭州",
                "伦敦",
                "英国快线",
                "空运",
                [("A", "GB210404", "Royal Mail", "out", 1, "伦敦")],
            ),
            (
                "GL-260105",
                "CNY-03",
                "宁波",
                "鹿特丹",
                "欧洲海运",
                "海运",
                [("A", "NL210501", "Ocean Line", "arrived", 98, "鹿特丹港")],
            ),
            (
                "GL-260106",
                "CNY-04",
                "青岛",
                "大阪",
                "日本专线",
                "海运",
                [("A", "JP210611", "Yamato", "delivered", 3, "大阪")],
            ),
            (
                "GL-260107",
                "CNY-05",
                "广州",
                "多伦多",
                "北美快线",
                "空运",
                [("A", "CA210702", "Canada Post", "transit", 6, "多伦多")],
            ),
        ]
        for code, customer, origin, dest, product, mode, parts in examples:
            for piece, ref, carrier, state, hours, location in parts:
                offset = {"伦敦": 0, "大阪": 9, "多伦多": -5}.get(dest, 1)

                def stamp(h, tz):
                    return datetime.fromtimestamp(
                        now() - h * 3600, timezone(timedelta(hours=tz))
                    ).isoformat()

                for key, sc, loc, h, source, stage, tz in [
                    ("CN" + ref, "picked_up", origin, hours + 44, "始发仓", "首程", 8),
                    ("CN" + ref, "transit", origin, hours + 28, "国际运输", "干线", 8),
                    (ref, "arrived", dest, hours + 9, carrier, "目的段", offset),
                    (ref, state, location, hours, carrier, "目的段", offset),
                ]:
                    rows.append(
                        {
                            "code": code,
                            "customer": customer,
                            "origin": origin,
                            "destination": dest,
                            "product": product,
                            "mode": mode,
                            "piece": piece,
                            "ref": key,
                            "carrier": source,
                            "stage": stage,
                            "state": sc,
                            "location": loc,
                            "happened": stamp(h, tz),
                            "source": source,
                        }
                    )
        tracking.ingest(c, rows, "练习库")
        for title, keywords, body, en, scope in [
            (
                "分件签收说明",
                "两箱 只收到 分批 一件 一箱 丢件 signed partial",
                "同一订单可能拆分派送。请按件核对签收进度，未更新的包裹需要承运商核实，不能直接判定丢失。",
                "Parcels may be delivered separately. Please check each parcel. A missing scan alone does not confirm loss.",
                "public",
            ),
            (
                "尾程换单说明",
                "换单 新单号 为什么更换单号 new different tracking number local carrier",
                "包裹交给目的地配送商后可能生成新的尾程单号。已验证的客户可联系坐席核对关联单号。",
                "A local carrier may assign a new tracking number after handover. Support can verify the linked number once the order is authenticated.",
                "public",
            ),
            (
                "清关补料流程",
                "海关 清关 材料 补料 customs document",
                "请以关务专员核实的补料清单为准。证件应通过指定安全入口提交，聊天中无需上传。",
                "A specialist must verify the requested documents. Please use the designated secure channel, not chat.",
                "public",
            ),
            (
                "派送时间说明",
                "派送 送达 预计 delivery time 派件",
                "派送中表示包裹进入当地配送环节。没有承运商确认的预计时段时，无法承诺当天送达。",
                "Out for delivery means the local delivery process has started. Same-day delivery is not guaranteed.",
                "public",
            ),
            (
                "计费重量说明",
                "计费 体积重 重量 volumetric weight",
                "计费方式取决于线路和合同。请提供目的地、包装长宽高、重量及件数，由报价专员核算。",
                "Please provide the destination, parcel dimensions, weight and quantity for a quote based on your service agreement.",
                "public",
            ),
            (
                "运营核查清单",
                "停滞 追查 异常",
                "核实承运商交接记录，登记调查编号与回访时间。不得把内部处理意见转发给客户。",
                "",
                "internal",
            ),
        ]:
            aid = knowledge.new_article(
                c,
                {
                    "title": title,
                    "version": "1.0",
                    "scope": scope,
                    "keywords": keywords,
                    "source": "演练手册 / " + title,
                    "content": body,
                    "english": en,
                },
                "资料组",
            )
            knowledge.publish(c, aid, "published", "练习库")
        tickets.detect(c)
        for code, q in [
            ("GL-260104", "今天能送到伦敦吗？"),
            (None, "Why did I get a new tracking number?"),
            ("GL-260103", "清关补料要交哪些文件？"),
            ("GL-260102", "两箱货只收到一箱，另一箱到哪里了？"),
        ]:
            chat = service.open_chat(c, code)
            service.message(c, chat, "customer", q)
            if code == "GL-260103":
                service.handoff(c, chat, "清关待补料", "系统")
        put(c, "seed", "1")
