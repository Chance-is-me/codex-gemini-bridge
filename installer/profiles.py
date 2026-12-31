"""v2 account choices. Only user-selected aliases and identity digests are persisted."""

import json
import re
import secrets
import threading
from pathlib import Path

import manage


def checked(rows):
    if not isinstance(rows, list):
        raise ValueError("invalid choices")
    slots = set()
    hashes = set()
    clean = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid item")
        slot = row.get("slot")
        identity = row.get("hash")
        alias = row.get("alias", "")
        if type(slot) is not int or not 0 <= slot <= 9999 or slot in slots:
            raise ValueError("invalid slot")
        if (
            not isinstance(identity, str)
            or not re.fullmatch("[a-f0-9]{64}", identity)
            or identity in hashes
        ):
            raise ValueError("invalid identity")
        if (
            not isinstance(alias, str)
            or len(alias) > 48
            or re.search(r"[<>@\r\n]", alias)
        ):
            raise ValueError("invalid label")
        clean.append(dict(slot=slot, hash=identity, alias=alias or f"账号 {slot}"))
        slots.add(slot)
        hashes.add(identity)
    if len(json.dumps(clean).encode()) > 60000:
        raise ValueError("selection too large")
    return clean


class Profiles:
    def __init__(self, state):
        self.file = Path(state) / "profiles.json"
        self.lock = threading.RLock()

    def read(self):
        with self.lock:
            obj = json.loads(self.file.read_text("utf-8"))
            if obj.get("version") != 2 or type(obj.get("auto")) is not bool:
                raise ValueError("bad format")
            obj["accounts"] = checked(obj["accounts"])
            return obj

    def save(self, rows, auto, rev=None):
        with self.lock:
            if rev is not None and self.read()["revision"] != rev:
                raise ValueError("stale selection")
            if type(auto) is not bool:
                raise ValueError("invalid policy")
            rows = checked(rows)
            obj = dict(
                version=2,
                revision=secrets.token_hex(12),
                accounts=rows,
                auto=auto and len(rows) > 1,
            )
            manage.store(self.file, json.dumps(obj, ensure_ascii=False))
            return obj

    def migrate(self, config):
        if self.file.exists():
            return self.read()
        rows = []
        for slot, key in [
            (0, "primary_hash"),
            (config.get("secondary_slot", 0), "secondary_hash"),
        ]:
            if config.get(key):
                rows.append(dict(slot=slot, hash=config[key]))
        old = self.file.parent / "account-mode"
        mode = old.read_text("utf-8").strip() if old.exists() else "primary"
        if mode in ("secondary", "auto_secondary"):
            rows.reverse()
        return self.save(rows, mode.startswith("auto"))

    def reorder(self, request):
        with self.lock:
            curr = self.read()
            rows = {a["slot"]: a for a in curr["accounts"]}
            if "order" in request:
                ids = request["order"]
            else:
                prime = request["slot"]
                ids = [prime] + [i for i in rows if i != prime]
            if not isinstance(ids, list) or any(
                type(i) is not int or i not in rows for i in ids
            ):
                raise ValueError("unexpected account")
            if request.get("revision") != curr["revision"]:
                raise ValueError("selection changed")
            return self.save([rows[i] for i in ids], request["auto"], curr["revision"])
