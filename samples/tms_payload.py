"""Create an example request for a TMS sender. No network I/O."""

import hashlib
import hmac
import json
import time


def signed_request(rows, shared_secret):
    if not shared_secret:
        raise ValueError("Use the same secret as the business instance")
    raw = json.dumps({"rows": rows}, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    timestamp = str(int(time.time()))
    signed = timestamp.encode("ascii") + b"." + raw
    headers = {
        "Content-Type": "application/json",
        "X-Timestamp": timestamp,
        "X-Signature": hmac.new(
            shared_secret.encode("utf-8"), signed, hashlib.sha256
        ).hexdigest(),
    }
    return raw, headers
