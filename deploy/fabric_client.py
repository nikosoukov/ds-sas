"""Minimal, idempotent Fabric REST + OneLake client used by the deploy scripts.

Auth: the Azure CLI session of the person running the script (`az login`).
No secret is read, written or logged; tokens stay in memory.
"""
from __future__ import annotations

import base64
import json
import subprocess
import time
from typing import Any, Iterable

import requests

API = "https://api.fabric.microsoft.com/v1"
ONELAKE = "https://onelake.dfs.fabric.microsoft.com"
_TOKENS: dict[str, tuple[str, float]] = {}


def token(resource: str = "https://api.fabric.microsoft.com") -> str:
    cached = _TOKENS.get(resource)
    if cached and cached[1] > time.time():
        return cached[0]
    tok = subprocess.run(
        ["az", "account", "get-access-token", "--resource", resource, "--query", "accessToken", "-o", "tsv"],
        capture_output=True, text=True, check=True, shell=True,
    ).stdout.strip()
    _TOKENS[resource] = (tok, time.time() + 2400)
    return tok


def b64(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return base64.b64encode(data).decode("ascii")


class FabricError(RuntimeError):
    pass


class Fabric:
    def __init__(self, log=print):
        self.log = log
        self.s = requests.Session()

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {token()}", "Content-Type": "application/json"}

    def request(self, method: str, path: str, body: Any = None, ok: Iterable[int] = (200, 201, 202, 204), wait_lro: bool = True):
        url = path if path.startswith("http") else f"{API}{path}"
        r = None
        for attempt in range(6):
            r = self.s.request(method, url, headers=self._headers(), data=json.dumps(body) if body is not None else None, timeout=300)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(min(int(r.headers.get("Retry-After", 5 * (attempt + 1))), 60))
                continue
            break
        if r.status_code not in tuple(ok):
            raise FabricError(f"{method} {path} -> {r.status_code}: {r.text[:1500]}")
        if wait_lro and r.status_code == 202 and "Location" in r.headers:
            return self._wait_lro(r)
        return r

    def _wait_lro(self, r: requests.Response) -> requests.Response:
        loc = r.headers["Location"]
        delay = int(r.headers.get("Retry-After", 3))
        for _ in range(900):
            time.sleep(max(delay, 2))
            p = self.s.get(loc, headers=self._headers(), timeout=300)
            if p.status_code == 202:
                continue
            if p.status_code >= 400:
                raise FabricError(f"LRO poll {p.status_code}: {p.text[:1500]}")
            try:
                st = p.json().get("status")
            except Exception:
                return p
            if st in ("Running", "NotStarted"):
                delay = int(p.headers.get("Retry-After", 3))
                continue
            if st == "Failed":
                raise FabricError(f"LRO failed: {p.text[:1500]}")
            if st == "Succeeded":
                res = self.s.get(loc.rstrip("/") + "/result", headers=self._headers(), timeout=300)
                return res if res.status_code == 200 else p
            return p
        raise FabricError("LRO timeout")

    def get(self, path: str, **kw):
        return self.request("GET", path, **kw).json()

    def list(self, path: str) -> list[dict]:
        out, url = [], path
        while url:
            j = self.get(url)
            out += j.get("value", [])
            tok = j.get("continuationToken")
            url = f"{path}{'&' if '?' in path else '?'}continuationToken={tok}" if tok else None
        return out

    # ------------------------------------------------------------ workspaces
    def find_workspace(self, name: str) -> dict | None:
        return next((w for w in self.list("/workspaces") if w["displayName"] == name), None)

    def ensure_workspace(self, name: str, capacity_id: str, description: str = "") -> dict:
        ws = self.find_workspace(name)
        if not ws:
            ws = self.request("POST", "/workspaces", {"displayName": name, "capacityId": capacity_id, "description": description}, ok=(201,)).json()
            self.log(f"created workspace {name} {ws['id']}")
        elif ws.get("capacityId") != capacity_id:
            self.request("POST", f"/workspaces/{ws['id']}/assignToCapacity", {"capacityId": capacity_id}, ok=(200, 202))
            self.log(f"moved workspace {name} to capacity {capacity_id}")
        return self.get(f"/workspaces/{ws['id']}")

    # ----------------------------------------------------------------- items
    def items(self, ws: str, type_: str | None = None) -> list[dict]:
        return self.list(f"/workspaces/{ws}/items" + (f"?type={type_}" if type_ else ""))

    def find_item(self, ws: str, name: str, type_: str | None = None) -> dict | None:
        return next((i for i in self.items(ws, type_) if i["displayName"] == name), None)

    def create_item(self, ws: str, name: str, type_: str, definition: dict | None = None, extra: dict | None = None) -> dict:
        body: dict[str, Any] = {"displayName": name, "type": type_}
        if definition:
            body["definition"] = definition
        if extra:
            body.update(extra)
        r = self.request("POST", f"/workspaces/{ws}/items", body)
        try:
            j = r.json()
            if isinstance(j, dict) and "id" in j:
                return j
        except Exception:
            pass
        for _ in range(30):
            it = self.find_item(ws, name, type_)
            if it:
                return it
            time.sleep(3)
        raise FabricError(f"item {name} not found after create")

    def ensure_item(self, ws: str, name: str, type_: str, definition: dict | None = None, extra: dict | None = None) -> dict:
        it = self.find_item(ws, name, type_)
        if it:
            if definition:
                self.update_definition(ws, it["id"], definition)
            self.log(f"updated {type_} {name} {it['id']}")
            return it
        it = self.create_item(ws, name, type_, definition, extra)
        self.log(f"created {type_} {name} {it['id']}")
        return it

    def update_definition(self, ws: str, item_id: str, definition: dict):
        self.request("POST", f"/workspaces/{ws}/items/{item_id}/updateDefinition", {"definition": definition})

    def get_definition(self, ws: str, item_id: str, fmt: str | None = None) -> dict:
        q = f"?format={fmt}" if fmt else ""
        return self.request("POST", f"/workspaces/{ws}/items/{item_id}/getDefinition{q}").json()["definition"]

    def delete_item(self, ws: str, item_id: str):
        self.request("DELETE", f"/workspaces/{ws}/items/{item_id}")

    # ------------------------------------------------------------------ jobs
    def start_job(self, ws: str, item_id: str, job_type: str, execution_data: dict | None = None) -> str:
        body = {"executionData": execution_data} if execution_data else None
        r = self.request("POST", f"/workspaces/{ws}/items/{item_id}/jobs/instances?jobType={job_type}", body, ok=(202,), wait_lro=False)
        return r.headers["Location"]

    def wait_job(self, loc: str, poll: int = 15, timeout: int = 3600) -> dict:
        t0 = time.time()
        while time.time() - t0 < timeout:
            time.sleep(poll)
            j = self.s.get(loc, headers=self._headers(), timeout=120).json()
            if j.get("status") in ("Completed", "Failed", "Cancelled", "Deduped"):
                return j
        raise FabricError(f"job timeout: {loc}")

    def run_job(self, ws: str, item_id: str, job_type: str, execution_data: dict | None = None, poll: int = 15, timeout: int = 3600) -> dict:
        loc = self.start_job(ws, item_id, job_type, execution_data)
        j = self.wait_job(loc, poll, timeout)
        j["location"] = loc
        return j

    # -------------------------------------------------------------- OneLake
    def _dfs(self, method: str, url: str, data: bytes | None = None, headers: dict | None = None, ok=(200, 201, 202)):
        h = {"Authorization": f"Bearer {token('https://storage.azure.com')}", "x-ms-version": "2023-11-03"}
        h.update(headers or {})
        r = None
        for attempt in range(4):
            r = requests.request(method, url, headers=h, data=data, timeout=600)
            if r.status_code in (429, 500, 503):
                time.sleep(3 * (attempt + 1))
                continue
            break
        if r.status_code not in ok:
            raise FabricError(f"{method} {url} -> {r.status_code}: {r.text[:500]}")
        return r

    def onelake_mkdir(self, ws: str, item: str, path: str):
        self._dfs("PUT", f"{ONELAKE}/{ws}/{item}/{path}?resource=directory", ok=(200, 201, 409))

    def onelake_upload(self, ws: str, item: str, path: str, data: bytes, chunk: int = 32 * 1024 * 1024):
        base = f"{ONELAKE}/{ws}/{item}/{path}"
        self._dfs("PUT", base + "?resource=file")
        pos = 0
        while pos < len(data):
            part = data[pos:pos + chunk]
            last = pos + len(part) >= len(data)
            flush = f"&flush=true&close=true" if last else ""
            self._dfs("PATCH", f"{base}?action=append&position={pos}{flush}", data=part, headers={"Content-Type": "application/octet-stream"}, ok=(200, 202))
            pos += len(part)

    def onelake_upload_many(self, ws: str, item: str, files: list[tuple[str, bytes]], workers: int = 8):
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(workers) as pool:
            list(pool.map(lambda f: self.onelake_upload(ws, item, f[0], f[1]), files))

    def onelake_list(self, ws: str, item: str, path: str, recursive: bool = False) -> list[dict]:
        url = f"{ONELAKE}/{ws}?resource=filesystem&recursive={str(recursive).lower()}&directory={item}/{path}"
        return self._dfs("GET", url).json().get("paths", [])

    def onelake_read(self, ws: str, item: str, path: str) -> bytes:
        return self._dfs("GET", f"{ONELAKE}/{ws}/{item}/{path}").content

    def onelake_delete(self, ws: str, item: str, path: str):
        self._dfs("DELETE", f"{ONELAKE}/{ws}/{item}/{path}?recursive=true", ok=(200, 202, 404))
