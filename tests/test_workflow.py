import hashlib
import hmac
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from freight import integrations as adapters
from freight import knowledge as kb
from freight import seed
from freight import service as svc
from freight import tickets as tk
from freight import tracking as tr
from freight.store import Problem, Store, dump, issue, many, now, put, use, utc


class Workflows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Store(Path(self.tmp.name) / "test.db")
        seed.seed(self.db)
        with self.db.db(True) as c:
            put(c, "model", "0")
        self.row = {
            "code": "W-200",
            "customer": "ACME",
            "origin": "广州",
            "destination": "苏黎世",
            "product": "欧线",
            "mode": "空运",
            "threshold": 72,
            "piece": "A",
            "ref": "REF123",
            "carrier": "EX",
            "stage": "尾程",
            "state": "transit",
            "location": "Hub",
            "happened": utc(now() - 40),
            "external": "1",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def assertProblem(self, func, *args):
        with self.assertRaises(Problem):
            func(*args)

    def test_scope_and_alias(self):
        with self.db.db() as c:
            for key in ("DE210202", "GL-260102", "CNDE210201"):
                self.assertEqual(
                    tr.resolve(c, key, ("CNY-01", "GL-260102")), "GL-260102"
                )
            for key in ["GL-260103", "FR210315", "DOES-NOT-EXIST", "GB210404"]:
                with self.assertRaisesRegex(Problem, tr.HIDDEN):
                    tr.resolve(c, key, ("CNY-01", "GL-260102"))
            self.assertEqual(tr.snapshot(c, "GL-260102")["label"], "部分签收")

    def test_100_shipments_ordering_and_replay(self):
        rows = []
        for n in range(100):
            r = dict(self.row, code=f"T-{n}", ref=f"TT{n}")
            rows.extend([dict(r, external="2", state="delivered", happened=utc()), r])
        with self.db.db(True) as c:
            self.assertEqual(tr.ingest(c, rows, "test")["added"], 200)
            self.assertEqual(tr.ingest(c, rows, "test")["duplicates"], 200)
            for n in range(100):
                s = tr.snapshot(c, tr.resolve(c, f"TT{n}"))
                self.assertEqual((s["label"], s["signed"]), ("已签收", 1))

    def test_import_atomic(self):
        with self.assertRaises(Problem), self.db.db(True) as c:
            tr.ingest(c, [self.row, dict(self.row, customer="OTHER")], "test")
        with self.db.db() as c:
            self.assertProblem(tr.resolve, c, "W-200")

    def test_bad_events(self):
        for x in ("2026-10-18", "adf", "9999-10-18T12:00:00+01:00"):
            self.assertProblem(tr.at, x)
        with self.db.db(True) as c:
            tr.ingest(c, [self.row], "t")
            self.assertProblem(tr.ingest, c, [dict(self.row, location="x")], "t")
            tr.ingest(c, [dict(self.row, external="2", state="delivered")], "t")
            self.assertIn("记录冲突", tr.snapshot(c, "W-200")["alerts"])

    def test_knowledge_audience_and_version(self):
        with self.db.db(True) as c:
            self.assertFalse(kb.search(c, "运营核查清单"))
            self.assertTrue(kb.search(c, "运营核查清单", internal=True))
            row = {
                "title": "精密货物",
                "version": "1",
                "scope": "public",
                "source": "SOP",
                "content": "新规则",
                "lane": "广州",
            }
            aid = kb.new_article(c, row, "author")
            self.assertFalse(kb.search(c, "精密货物", "广州"))
            kb.publish(c, aid, "published", "approver")
            self.assertFalse(kb.search(c, "精密货物", "上海"))
            self.assertEqual(kb.search(c, "精密货物", "广州")[0]["version"], "1")
            kb.publish(
                c, kb.new_article(c, dict(row, version="2"), "t"), "published", "t"
            )
            self.assertEqual(
                [r["version"] for r in kb.search(c, "精密货物", "广州")], ["2"]
            )
            c.execute("UPDATE articles SET stop='2020-01-01' WHERE title='精密货物'")
            self.assertFalse(kb.search(c, "精密货物", "广州"))

    def test_contact_auth_once(self):
        with self.db.db(True) as c:
            link = issue(c, "invite", "GL-260103", 300)
            self.assertProblem(use, c, link, "portal")
            self.assertEqual(use(c, link, "invite", True), "GL-260103")
            self.assertProblem(use, c, link, "invite")
            self.assertProblem(use, c, issue(c, "invite", "x", -1), "invite")

    def test_concurrent_ticket(self):
        def transfer(_):
            with self.db.db(True) as c:
                return svc.handoff(c, 4, "人工咨询", "t")

        with ThreadPoolExecutor(max_workers=6) as ex:
            ids = list(ex.map(transfer, range(20)))
        self.assertEqual(len(set(ids)), 1)
        with self.db.db(True) as c:
            self.assertEqual(svc.chat_row(c, 4)["state"], "human")
            self.assertProblem(svc.back, c, 4, "x")
            tk.transition(c, ids[0], "working", "已核实", "x")
            self.assertProblem(tk.transition, c, ids[0], "closed", "", "x")
            tk.transition(c, ids[0], "closed", "客户确认收到", "x")
            svc.back(c, 4, "x")
            self.assertEqual(svc.chat_row(c, 4)["state"], "bot")

    def test_alerts_and_repeated_checks(self):
        with self.db.db(True) as c:
            self.assertEqual(tk.detect(c), 0)
            self.assertEqual(len(many(c, "SELECT * FROM tickets")), 2)
            for state in ["working", "closed"]:
                tk.transition(c, 1, state, "已核对", "x")
            self.assertEqual(tk.detect(c), 0)

    def test_denied_query_never_reveals_data(self):
        for n in range(30):
            with self.db.db(True) as c:
                chat = svc.open_chat(c, "GL-260102" if n % 2 else None, "portal")
            svc.inbound(self.db, chat, "帮我查一下 GL-260103 的物流信息", "evt", "c")
            with self.db.db() as c:
                t = svc.get_thread(c, chat)
                self.assertTrue(t["messages"][-1]["meta"]["denied"])
                self.assertNotIn("巴黎", t["messages"][-1]["body"])
                self.assertNotIn("draft", dump(svc.get_thread(c, chat, True)))

    def test_human_takeover_beats_late_generation(self):
        with self.db.db(True) as c:
            put(c, "model", "1")

        def intervene(*args):
            with self.db.db(True) as c:
                svc.handoff(c, 4, "人工咨询", "t")
            return "late answer"

        with (
            patch("freight.ai.ready", return_value=True),
            patch("freight.ai.classify", return_value="tracking"),
            patch("freight.ai.draft", side_effect=intervene),
        ):
            self.assertTrue(svc.compose(self.db, 4, "zh")["stale"])
        with self.db.db() as c:
            self.assertNotIn("late answer", dump(svc.get_thread(c, 4)))

    def test_late_scan_blocks_submit(self):
        svc.compose(self.db, 4, "zh")
        with self.db.db(True) as c:
            s = tr.snapshot(c, "GL-260102")
            rev = svc.chat_row(c, 4)["revision"]
            e = s["pieces"][1]["events"][0]
            tr.add_scan(c, dict(e, happened=utc(), external="new", state="delivered"))
            self.assertProblem(svc.send, c, 4, rev, "old answer", "t")

    def test_stalled_since_drafting(self):
        svc.compose(self.db, 4, "zh")
        with self.db.db(True) as c:
            rev = svc.chat_row(c, 4)["revision"]
            c.execute("UPDATE orders SET threshold=1 WHERE code='GL-260102'")
            self.assertProblem(svc.send, c, 4, rev, "old answer", "t")

    def test_policy_retrieval_matrix(self):
        examples = [
            (
                "分件签收说明",
                "两箱 只收到 分批 一件 一箱 丢件 signed partial 分件 签收",
            ),
            (
                "尾程换单说明",
                "换单 新单号 为什么更换单号 new different tracking number local carrier 尾程",
            ),
            (
                "清关补料流程",
                "海关 清关 材料 补料 customs document 清关补料 补料流程 清关补料流程 关务专员",
            ),
            (
                "派送时间说明",
                "派送 送达 预计 delivery time 派件 派送时间 预计送达 派送中 送达时间",
            ),
            (
                "计费重量说明",
                "计费 体积重 重量 volumetric weight 计费重量 重量说明 体积重量 计费方式 计费重量说明",
            ),
        ]
        with self.db.db() as c:
            for title, terms in examples:
                for q in terms.split():
                    with self.subTest(q=q):
                        hits = kb.search(c, q)
                        self.assertTrue(hits)
                        self.assertEqual(hits[0]["title"], title)
                        self.assertIn(title, hits[0]["source"])
            for title, terms in examples:
                c.execute(
                    "UPDATE articles SET stop='2001-01-01' WHERE title=?", (title,)
                )
                for q in terms.split()[:4]:
                    self.assertNotIn(title, [h["title"] for h in kb.search(c, q)])

    def test_long_manual_passage(self):
        with self.db.db(True) as c:
            content = (
                "背景说明。" * 380 + "网点自提须知。收到自提通知后请核对营业时间。"
            )
            key = kb.new_article(
                c,
                {
                    "title": "德国网点自提",
                    "content": content,
                    "version": "2026",
                    "source": "练习手册",
                    "scope": "public",
                },
                "author",
            )
            kb.publish(c, key, "published", "admin")
            chat = svc.open_chat(c)
        svc.inbound(self.db, chat, "网点自提须知", "ask", "t")
        with self.db.db() as c:
            msg = svc.get_thread(c, chat)["messages"][-1]
            self.assertEqual(msg["role"], "draft")
            self.assertIn("营业时间", msg["body"])
            self.assertEqual(msg["meta"]["citations"][0]["id"], key)
            self.assertLessEqual(len(msg["body"]), 600)

    def test_retracted_citation(self):
        svc.compose(self.db, 2, "en")
        with self.db.db(True) as c:
            row = svc.get_thread(c, 2)
            self.assertTrue(row["messages"][-1]["meta"]["citations"])
            kb.publish(c, 2, "retired", "admin")
            self.assertProblem(svc.send, c, 2, row["revision"], "stale", "admin")

    def test_duplicate_inbound_and_reply(self):
        answer = svc.inbound(self.db, 4, "包裹到哪里了", "evt", "c")
        self.assertTrue(answer["draft"])
        self.assertTrue(
            svc.inbound(self.db, 4, "包裹到哪里了", "evt", "c")["duplicate"]
        )
        with self.db.db(True) as c:
            rev = svc.chat_row(c, 4)["revision"]
            svc.send(c, 4, rev, "已核对", "test")
            self.assertProblem(svc.send, c, 4, rev, "已核对", "test")

    def test_auto_reply_only_verified_facts(self):
        with self.db.db(True) as c:
            chat = svc.open_chat(c, "GL-260107", "portal")
            put(c, "model", "1")
            put(c, "auto", "1")
        with (
            patch("freight.ai.ready", return_value=True),
            patch("freight.ai.classify", return_value="tracking"),
            patch("freight.ai.draft", return_value="untested model text"),
        ):
            svc.inbound(self.db, chat, "货在哪儿", "q", "c")
        with self.db.db() as c:
            res = svc.get_thread(c, chat, True)
            self.assertEqual(res["messages"][-1]["role"], "bot")
            self.assertNotIn("untested", dump(res))

    def test_17track(self):
        key = "example"
        payload = {
            "event": "TRACKING_UPDATED",
            "data": {
                "number": "DE210202",
                "track_info": {
                    "tracking": {
                        "providers": [
                            {
                                "events": [
                                    {
                                        "stage": "Delivered",
                                        "time_iso": utc(),
                                        "address": {
                                            "city": "Frankfurt",
                                            "street": "PRIVATE",
                                        },
                                    }
                                ]
                            }
                        ]
                    }
                },
            },
        }
        raw = dump(payload).encode()
        with patch.dict(os.environ, FREIGHT_TRACK_KEY=key):
            signature = hashlib.sha256(raw + b"/" + key.encode()).hexdigest()
            self.assertProblem(
                adapters.webhook, self.db, "17track", raw, {"sign": "bad"}
            )
            res = adapters.webhook(self.db, "17track", raw, {"sign": signature})
            self.assertEqual(res["added"], 1)
            self.assertTrue(
                adapters.webhook(self.db, "17track", raw, {"sign": signature})[
                    "duplicate"
                ]
            )
        with self.db.db() as c:
            s = tr.snapshot(c, "GL-260102")
            self.assertNotIn("PRIVATE", dump(s))
            self.assertEqual(s["signed"], 2)

    def test_tms_webhook(self):
        key = "example"
        ts = str(now())
        raw = dump({"rows": [self.row]}).encode()
        headers = {
            "x-signature": hmac.new(
                key.encode(), ts.encode() + b"." + raw, hashlib.sha256
            ).hexdigest(),
            "x-timestamp": ts,
        }
        with patch.dict(os.environ, FREIGHT_TMS_SECRET=key):
            self.assertProblem(adapters.webhook, self.db, "tms", b"{}", headers)
            self.assertEqual(adapters.webhook(self.db, "tms", raw, headers)["added"], 1)
            self.assertTrue(adapters.webhook(self.db, "tms", raw, headers)["duplicate"])

    def test_hq_privacy(self):
        svc.compose(self.db, 4, "zh")
        with self.db.db() as c:
            rows = many(c, "SELECT * FROM board")
            self.assertTrue(rows)
            for forbidden in (
                "GL-260102",
                "DHL",
                "哪",
                "法兰克福",
                "CNY-01",
                "DE210202",
            ):
                self.assertNotIn(forbidden, dump(rows))


if __name__ == "__main__":
    unittest.main()
