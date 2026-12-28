"""Audited publication, document extraction and local bilingual retrieval."""

import base64
import io
import re
import zipfile
from datetime import date

from .store import Problem, audit, clean, many, now, one, today


def extract(name, encoded):
    if len(encoded) > 7_000_000:
        raise Problem("附件最多 5 MB")
    try:
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > 5_000_000:
            raise Problem("附件最多 5 MB")
        if name.lower().endswith((".txt", ".md", ".csv")):
            value = raw.decode("utf-8-sig")
        elif name.lower().endswith(".docx"):
            from docx import Document

            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if sum(i.file_size for i in z.infolist()) > 24_000_000:
                    raise Problem("解压后文件过大")
            doc = Document(io.BytesIO(raw))
            parts = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                parts += [
                    " | ".join(cell.text for cell in row.cells) for row in table.rows
                ]
            value = "\n".join(parts)
        elif name.lower().endswith(".pdf"):
            from pypdf import PdfReader

            doc = PdfReader(io.BytesIO(raw))
            if len(doc.pages) > 80:
                raise Problem("单份 PDF 最多 80 页")
            value = "\n".join(
                f"第 {i} 页\n{page_text}"
                for i, p in enumerate(doc.pages, 1)
                if (page_text := p.extract_text().strip())
            )
        else:
            raise Problem("支持 UTF-8 文本、Markdown、DOCX 或文字版 PDF")
    except Problem:
        raise
    except Exception:  # noqa: BLE001 - parser errors vary across document formats.
        raise Problem("无法提取正文，请检查格式、编码和文档权限")
    if not value.strip():
        raise Problem("没有可提取的文字，请先对扫描件做 OCR")
    return clean(value, 50000)


def new_article(c, d, actor):
    title, version, scope = [clean(d.get(k), 80) for k in ("title", "version", "scope")]
    if scope not in ("public", "internal"):
        raise Problem("受众有误")
    lane = clean(d.get("lane"), 64, False)
    start = d.get("start") or today()
    stop = d.get("stop") or ""
    try:
        start = date.fromisoformat(start).isoformat()
        stop = date.fromisoformat(stop).isoformat() if stop else ""
    except (ValueError, TypeError):
        raise Problem("日期格式应为 YYYY-MM-DD")
    if stop and stop < start:
        raise Problem("失效日期不能早于生效日期")
    vals = [
        title,
        version,
        scope,
        lane,
        clean(d.get("keywords"), 300, False),
        clean(d.get("content"), 50000),
        clean(d.get("english"), 20000, False),
        clean(d.get("source"), 140),
        start,
        stop,
        "draft",
        actor,
        "",
        now(),
    ]
    cur = c.execute(
        "INSERT OR IGNORE INTO articles VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", vals
    )
    if cur.rowcount != 1:
        raise Problem("同名同线路版本已存在，请使用新版本号")
    audit(c, actor, "知识录入", cur.lastrowid)
    return cur.lastrowid


def publish(c, aid, state, actor):
    a = one(c, "SELECT * FROM articles WHERE id=?", (aid,))
    if not a or state not in ("published", "retired"):
        raise Problem("资料或状态无效")
    if state == "published":
        if a["state"] != "draft":
            raise Problem("只可发布草稿")
        if a["start"] > today() or (a["stop"] and a["stop"] < today()):
            raise Problem("当前不在有效期内")
        c.execute(
            "UPDATE articles SET state='retired',updated=? WHERE title=? AND scope=? AND lane=? AND state='published'",
            (now(), a["title"], a["scope"], a["lane"]),
        )
    c.execute(
        "UPDATE articles SET state=?, reviewer=?,updated=? WHERE id=?",
        (state, actor, now(), aid),
    )
    audit(c, actor, "发布资料" if state == "published" else "下架资料", aid)


def terms(text):
    words = re.findall(r"[a-z0-9]{2,}|[\u3400-\u9fff]+", text.lower())
    out = set()
    for w in words:
        if w in {
            "the",
            "has",
            "with",
            "when",
            "what",
            "how",
            "my",
            "can",
            "and",
            "for",
            "is",
            "to",
            "you",
            "in",
            "do",
            "it",
            "of",
        }:
            continue
        if w[0].isascii():
            out.add(w)
        else:
            out.update(w[i : i + 2] for i in range(len(w) - 1))
    return out - {
        "如何",
        "怎么",
        "为什么",
        "这个",
        "什么",
        "我的",
        "可以",
        "需要",
        "一下",
        "是否",
        "的是",
        "请问",
        "没有",
    }


def search(c, query, lane="", internal=False):
    items = many(
        c,
        """SELECT * FROM articles WHERE state='published' AND start<=?
         AND (stop='' OR stop>=?) AND (scope='public' OR ?)
         AND (lane='' OR lane=?)""",
        (today(), today(), int(internal), lane),
    )
    q = terms(query)
    hits = []
    for a in items:
        focus = terms(a["title"] + " " + a["keywords"])
        chunks = [a["content"][i : i + 600] for i in range(0, len(a["content"]), 520)]
        chunks.extend(
            a["english"][i : i + 600] for i in range(0, len(a["english"]), 520)
        )
        overlap, excerpt = max(
            ((len(q & terms(chunk)), chunk) for chunk in chunks), key=lambda x: x[0]
        )
        score = len(focus & q) * 5 + min(overlap, 10)
        if score and (len(focus & q) or overlap >= 2):
            hits.append(
                {**a, "score": score + int(bool(a["lane"])), "excerpt": excerpt}
            )
    return sorted(hits, key=lambda a: (-a["score"], -a["id"]))[:5]
