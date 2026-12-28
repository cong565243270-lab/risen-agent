"""Integration smoke test for the isolated practice profile. Requires a running local model."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from websockets.sync.client import connect

import launch

assert launch.PROFILE == "pilot"
c = launch.login()
before = max(
    (row["id"] for row in c.get("freight/overview").raise_for_status().json()["audit"]),
    default=0,
)
a = next(a for a in c.get("agents").json() if a["name"] == "国际物流专员")
agent = a["agent_id"]
thread = c.post("agents/" + agent + "/threads?rebind=false").raise_for_status().json()
url = (
    launch.HOST.replace("http:", "ws:")
    + "/api/agents/"
    + agent
    + "/chat/ws?token="
    + c.headers["Authorization"][7:]
)
q = "调用 freight_lookup 工具查询 GL-260102 这一票的分件轨迹。不要使用其他工具。"
out = ""
with connect(url, proxy=None, open_timeout=10, close_timeout=2) as ws:
    ws.send(
        json.dumps(
            {
                "type": "user_turn",
                "text": q,
                "thread_id": thread["thread_id"],
                "session_key": thread["session_key"],
                "messages": [{"role": "user", "content": q}],
                "skills": [],
                "knowledge_base_ids": [],
                "mcp_servers": [],
                "conversation_mode": "craft",
                "reasoning_mode": "disabled",
            }
        )
    )
    for i in range(500):
        f = json.loads(ws.recv(timeout=65))
        if f.get("type") == "token":
            out += str(f.get("content") or "")
        elif f.get("type") in (
            "tool_result",
            "error",
            "done",
            "hitl_required",
            "turn.busy",
        ):
            print(
                f.get("type"),
                str(f.get("name") or ""),
                str(f.get("content", ""))[:180],
                str(f.get("message", ""))[:120],
            )
            if f["type"] != "tool_result":
                break
print("result", out[:420])
v = c.get("freight/overview").json()
assert any(e["id"] > before and e["action"] == "专家工具 tracking" for e in v["audit"])
print("New tracking tool call recorded")
c.close()
