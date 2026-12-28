"""Exercise the original knowledge API against a published practice article."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import launch

assert launch.PROFILE == "pilot"
c = launch.login()
kb = next(
    a for a in c.get("knowledge-bases").json() if a["name"] == "物流资料 · 内部归档"
)
base = "knowledge-bases/" + str(kb["id"])


def docs():
    r = c.get(base + "/documents").raise_for_status().json()
    return r if isinstance(r, list) else (r.get("items") or r.get("documents") or [])


a = c.post("freight/action", json={"op": "article", "id": 2}).raise_for_status().json()
name = f"{a['title']}-{a['version']}.md"
if not any(name == r.get("filename") for r in docs()):
    result = c.post(
        base + "/documents/text",
        json={
            "name": name,
            "format": "md",
            "content": "\n\n".join(
                [a[k] for k in ["title", "version", "source", "content", "english"]]
            ),
        },
    )
    print("archive", result.status_code)
    if not result.is_success:
        print(result.text[:240])
        result.raise_for_status()
for i in range(30):
    items = docs()
    if not items:
        print("no docs")
        break
    if items[0].get("status") not in [
        "queued",
        "processing",
        "indexing",
        "pending",
        "parsing",
    ]:
        break
    time.sleep(0.5)
print([(a.get("filename"), a.get("status"), a.get("error_message")) for a in items])
r = c.post(base + "/hit-test", json={"query": "尾程换单说明"})
print("query", r.status_code, str(r.text)[:340])
assert r.is_success and "包裹交给目的地" in r.text
c.close()
