"""Boot a separate copy from the release archive. Only call the isolated loopback instance."""

import hashlib
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from samples.tms_payload import signed_request


def exercise(folder, env):
    host = "http://127.0.0.1:" + env["FREIGHT_PORT"]
    rows = json.loads((folder / "samples/轨迹导入示例.json").read_text(encoding="utf8"))
    with httpx.Client(base_url=host, trust_env=False, timeout=15) as c:
        instance = c.get("/freight/status").raise_for_status().json()["instance"]
        assert (
            instance
            == hashlib.sha256(str(folder / ".runtime/business").encode()).hexdigest()[
                :16
            ]
        )
        assert c.get("/api/freight/overview").status_code in (401, 403)
        pwd = (folder / ".runtime/business/admin.key").read_text().strip()
        login = (
            c.post(
                "/api/auth/login", json={"username": "freight-admin", "password": pwd}
            )
            .raise_for_status()
            .json()
        )
        staff = {"Authorization": "Bearer " + login["access_token"]}
        start = c.get("/api/freight/overview", headers=staff).raise_for_status().json()
        assert not any(
            start[k]
            for k in ("orders", "articles", "tickets", "chats", "auto", "pilot")
        )
        assert start["track"] and start["tms"]
        tms = "/freight/hook/tms"
        raw, headers = signed_request(rows, env["FREIGHT_TMS_SECRET"])
        assert c.post(tms, content=raw + b" ", headers=headers).status_code == 403
        result = c.post(tms, content=raw, headers=headers).raise_for_status().json()
        assert result["added"] == 4
        assert c.post(tms, content=raw, headers=headers).json()["duplicate"]

        def read_order():
            return (
                c.post(
                    "/api/freight/action",
                    headers=staff,
                    json={"op": "lookup", "ref": "DE123457"},
                )
                .raise_for_status()
                .json()
            )

        assert read_order()["label"] == "部分签收"
        evt = {
            "stage": "Delivered",
            "time_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "address": {"city": "Berlin"},
        }
        payload = {
            "event": "TRACKING_UPDATED",
            "data": {"number": "DE123457", "track_info": {"latest_event": evt}},
        }
        raw = json.dumps(payload).encode("utf8")
        sign = hashlib.sha256(
            raw + b"/" + env["FREIGHT_TRACK_KEY"].encode()
        ).hexdigest()
        endpoint = "/freight/hook/17track"
        assert (
            c.post(endpoint, content=raw, headers={"sign": "wrong"}).status_code == 403
        )
        assert (
            c.post(endpoint, content=raw, headers={"sign": sign})
            .raise_for_status()
            .json()["added"]
            == 1
        )
        assert c.post(endpoint, content=raw, headers={"sign": sign}).json()["duplicate"]
        assert read_order()["signed"] == 2
        print(
            "PASS fresh release, empty business DB, staff auth, signed TMS and 17TRACK test callbacks, dedup, 1/2 -> 2/2"
        )


def main():
    target = ROOT / "deliverables/RiSen-物流应用-v1.1.1-源码与启动包.zip"
    root = (ROOT / "build").resolve()
    if not root.is_relative_to(ROOT):
        raise ValueError(root)
    root.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root, prefix="package-test-") as where:
        folder = Path(where).resolve()
        assert folder.parent == root
        with ZipFile(target) as z:
            for name in z.namelist():
                if not (folder / name).resolve().is_relative_to(folder):
                    raise ValueError(name)
            z.extractall(folder)
        env = {
            **os.environ,
            "FREIGHT_PORT": "18310",
            "FREIGHT_TMS_SECRET": secrets.token_hex(20),
            "FREIGHT_TRACK_KEY": secrets.token_hex(20),
        }
        cmd = [
            sys.executable,
            "-B",
            "launch.py",
            "--business",
            "--no-model",
            "--no-browser",
        ]
        try:
            subprocess.run(
                cmd,
                env=env,
                cwd=folder,
                check=True,
                timeout=150,
                stdout=subprocess.DEVNULL,
            )
            exercise(folder, env)
        finally:
            subprocess.run([*cmd, "stop"], cwd=folder, env=env, check=True, timeout=45)


if __name__ == "__main__":
    main()
