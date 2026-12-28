"""Single-company, single-node database. Each deployment has a separate directory."""

import hashlib
import json
import os
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.getenv("FREIGHT_HOME", ROOT / ".runtime" / "pilot"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS orders(
 code TEXT PRIMARY KEY, customer TEXT NOT NULL, origin TEXT NOT NULL, destination TEXT NOT NULL,
 product TEXT NOT NULL, mode TEXT NOT NULL, threshold INTEGER NOT NULL, updated INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pieces(
 code TEXT, piece TEXT, PRIMARY KEY(code,piece), FOREIGN KEY(code) REFERENCES orders(code));
CREATE TABLE IF NOT EXISTS legs(
 code TEXT,piece TEXT,ref TEXT,carrier TEXT,stage TEXT,
 PRIMARY KEY(code,piece,ref,carrier), FOREIGN KEY(code,piece) REFERENCES pieces(code,piece));
CREATE INDEX IF NOT EXISTS idx_refs ON legs(ref);
CREATE TABLE IF NOT EXISTS scans(
 id INTEGER PRIMARY KEY,code TEXT,piece TEXT,ref TEXT,carrier TEXT,state TEXT,location TEXT,
 happened TEXT,stamp INTEGER,received INTEGER,source TEXT,external TEXT UNIQUE,eta TEXT,
 FOREIGN KEY(code,piece) REFERENCES pieces(code,piece));
CREATE INDEX IF NOT EXISTS idx_scans ON scans(code,piece,stamp DESC);
CREATE TABLE IF NOT EXISTS articles(
 id INTEGER PRIMARY KEY, title TEXT, version TEXT, scope TEXT, lane TEXT, keywords TEXT,
 content TEXT, english TEXT, source TEXT, start TEXT, stop TEXT, state TEXT,
 owner TEXT, reviewer TEXT, updated INTEGER, UNIQUE(title,version,lane,scope));
CREATE TABLE IF NOT EXISTS chats(
 id INTEGER PRIMARY KEY,code TEXT,customer TEXT, channel TEXT, state TEXT, revision INTEGER DEFAULT 0,
 updated INTEGER, FOREIGN KEY(code) REFERENCES orders(code));
CREATE TABLE IF NOT EXISTS messages(
 id INTEGER PRIMARY KEY, chat INTEGER,role TEXT,body TEXT,meta TEXT,created INTEGER,nonce TEXT,
 UNIQUE(chat,nonce), FOREIGN KEY(chat) REFERENCES chats(id));
CREATE TABLE IF NOT EXISTS tickets(
 id INTEGER PRIMARY KEY, subject TEXT,code TEXT,chat INTEGER,category TEXT,team TEXT,priority INTEGER,
 state TEXT, owner TEXT, due INTEGER, created INTEGER, updated INTEGER, resolution TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS active_case ON tickets(subject,category) WHERE state!='closed';
CREATE INDEX IF NOT EXISTS idx_messages_chat_time ON messages(chat,id DESC);
CREATE INDEX IF NOT EXISTS idx_chats_activity ON chats(updated DESC,id DESC);
CREATE TABLE IF NOT EXISTS bindings(chat INTEGER, ticket INTEGER, PRIMARY KEY(chat,ticket));
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,ticket INTEGER,actor TEXT,body TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS access(digest TEXT PRIMARY KEY,kind TEXT, target TEXT,expires INTEGER);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor TEXT,action TEXT,object TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS board(id INTEGER PRIMARY KEY,body TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE IF NOT EXISTS receipts(key TEXT PRIMARY KEY,created INTEGER);
"""


class Problem(Exception):
    def __init__(self, msg, status=400):
        self.msg, self.status = msg, status
        super().__init__(msg)


def now():
    return int(time.time())


def utc(ts=None):
    return datetime.fromtimestamp(now() if ts is None else ts, UTC).isoformat(
        timespec="seconds"
    )


def today():
    return datetime.now(UTC).date().isoformat()


def clean(value, size=100, required=True):
    s = str(value if value is not None else "").strip()
    if (required and not s) or len(s) > size or "\x00" in s:
        raise Problem(f"请补齐内容并控制在 {size} 字以内")
    return s


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def one(c, sql, args=()):
    row = c.execute(sql, args).fetchone()
    return dict(row) if row else None


def many(c, sql, args=()):
    return [dict(r) for r in c.execute(sql, args)]


def setting(c, key, default=""):
    row = one(c, "SELECT value FROM settings WHERE key=?", (key,))
    return row["value"] if row else default


def put(c, key, value):
    c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, str(value)))


def audit(c, actor, action, ident=""):
    c.execute(
        "INSERT INTO audit(actor,action,object,created) VALUES(?,?,?,?)",
        (str(actor), action, str(ident), now()),
    )


def issue(c, kind, target, seconds):
    token = secrets.token_urlsafe(32)
    c.execute("DELETE FROM access WHERE expires<=?", (now(),))
    c.execute(
        "INSERT INTO access VALUES(?,?,?,?)",
        (digest(token), kind, str(target), now() + seconds),
    )
    return token


def use(c, token, kind, once=False):
    key = digest(token or "")
    row = one(
        c,
        "SELECT target FROM access WHERE digest=? AND kind=? AND expires>?",
        (key, kind, now()),
    )
    if not row:
        raise Problem("链接已失效，请重新获取", 401)
    if once:
        c.execute("DELETE FROM access WHERE digest=?", (key,))
    return row["target"]


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript(SCHEMA)
        self.lock = threading.Lock()
        self.busy = set()

    @contextmanager
    def db(self, write=False):
        c = sqlite3.connect(self.path, timeout=12, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            if write:
                c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def emit(self, event):
        with self.db(True) as c:
            seq = c.execute(
                "INSERT INTO board(body,created) VALUES(?,?)", (dump(event), now())
            ).lastrowid
            if seq % 250 == 0:
                c.execute("DELETE FROM board WHERE id<?", (seq - 3000,))

    @contextmanager
    def task(self, role):
        prefix, dept, title, tool = {
            "tracking": ("OPS", "ops", "核对分件轨迹", "运输节点"),
            "support": ("CS", "cs", "处理客户咨询", "客服分流"),
            "policy": ("KB", "data", "检索有效规则", "资料检索"),
            "ticket": ("QA", "product", "处理异常工单", "工单队列"),
            "import": ("SYNC", "eng", "同步运输记录", "数据校验"),
            "model": ("AI", "strat", "生成双语草稿", "本地推理"),
        }[role]
        with self.lock:
            slot = next(
                (
                    f"{prefix}-{i:02}"
                    for i in range(1, 5)
                    if f"{prefix}-{i:02}" not in self.busy
                ),
                None,
            )
            if slot:
                self.busy.add(slot)

        def send(kind, **kwargs):
            if slot:
                try:
                    self.emit(dict(agent=slot, dept=dept, type=kind, **kwargs))
                except sqlite3.Error:
                    pass

        try:
            send("agent.start", task=title)
            send("tool", tool=tool)
            yield
        except Problem:
            send("agent.idle")
            raise
        except BaseException:
            send("agent.error", msg="任务执行异常")
            raise
        else:
            send("agent.done", tokens=0)
        finally:
            with self.lock:
                self.busy.discard(slot)
