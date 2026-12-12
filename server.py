#!/usr/bin/env python3
"""
PiFrame Raspberry Pi Server
Lightweight, zero-dependency Python 3 server for hosting PiFrame and serving
a real directory on a Raspberry Pi over HTTP + JSON API.

Usage:
  python3 server.py --root ./vfs-files --port 8080
"""

import argparse
import base64
import json
import mimetypes
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


class PiFrameHandler(SimpleHTTPRequestHandler):
    vfs_root: Path = Path("./vfs-files").resolve()
    web_root: Path = Path(".").resolve()

    def translate_path(self, path: str) -> str:
        clean = urlparse(path).path.lstrip("/")
        if not clean:
            clean = "piframe-picker.html"
        target = (self.web_root / clean).resolve()
        if not str(target).startswith(str(self.web_root)):
            return str(self.web_root / "piframe-picker.html")
        return str(target)

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.end_headers()

    def _safe_vfs_path(self, rel_path: str) -> Path:
        parts = [p for p in str(rel_path or "/").split("/") if p and p not in (".", "..")]
        target = (self.vfs_root / Path(*parts)).resolve() if parts else self.vfs_root
        if target != self.vfs_root and not str(target).startswith(str(self.vfs_root) + os.sep):
            raise ValueError("Invalid VFS path")
        return target

    def _send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)

        if parsed.path == "/api/vfs/health":
            self._send_json(200, {"ok": True, "root": str(self.vfs_root)})
            return

        if parsed.path == "/api/vfs/list":
            rel_dir = qs.get("dir", ["/"])[0]
            try:
                target = self._safe_vfs_path(rel_dir)
                if not target.exists() or not target.is_dir():
                    self._send_json(404, {"error": "Directory not found"})
                    return
                items = []
                for entry in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                    stat = entry.stat()
                    rel = "/" + entry.relative_to(self.vfs_root).as_posix()
                    items.append({
                        "path": rel,
                        "name": entry.name,
                        "type": "dir" if entry.is_dir() else "file",
                        "size": 0 if entry.is_dir() else stat.st_size,
                        "modified": str(int(stat.st_mtime)),
                    })
                norm_dir = "/" if target == self.vfs_root else "/" + target.relative_to(self.vfs_root).as_posix()
                self._send_json(200, {"dir": norm_dir, "items": items})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if parsed.path == "/api/vfs/read":
            rel_path = qs.get("path", [""])[0]
            try:
                target = self._safe_vfs_path(rel_path)
                if not target.exists() or not target.is_file():
                    self._send_json(404, {"error": "File not found"})
                    return
                raw = target.read_bytes()
                try:
                    content = raw.decode("utf-8")
                    encoding = "utf-8"
                except UnicodeDecodeError:
                    content = base64.b64encode(raw).decode("ascii")
                    encoding = "base64"
                stat = target.stat()
                rel = "/" + target.relative_to(self.vfs_root).as_posix()
                self._send_json(200, {
                    "path": rel,
                    "name": target.name,
                    "size": stat.st_size,
                    "modified": str(int(stat.st_mtime)),
                    "mime": mimetypes.guess_type(target.name)[0] or "application/octet-stream",
                    "encoding": encoding,
                    "content": content,
                })
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            body = self._read_json_body()
        except Exception:
            self._send_json(400, {"error": "Invalid JSON body"})
            return

        if parsed.path == "/api/vfs/write":
            try:
                target = self._safe_vfs_path(body.get("path", ""))
                if target == self.vfs_root:
                    self._send_json(400, {"error": "Cannot overwrite root"})
                    return
                target.parent.mkdir(parents=True, exist_ok=True)
                content = body.get("content", "")
                if body.get("encoding") == "base64":
                    target.write_bytes(base64.b64decode(content))
                else:
                    target.write_text(str(content), encoding="utf-8")
                rel = "/" + target.relative_to(self.vfs_root).as_posix()
                self._send_json(200, {"ok": True, "path": rel, "size": target.stat().st_size})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if parsed.path == "/api/vfs/mkdir":
            try:
                target = self._safe_vfs_path(body.get("path", ""))
                target.mkdir(parents=True, exist_ok=True)
                rel = "/" if target == self.vfs_root else "/" + target.relative_to(self.vfs_root).as_posix()
                self._send_json(200, {"ok": True, "path": rel})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if parsed.path == "/api/vfs/delete":
            try:
                target = self._safe_vfs_path(body.get("path", ""))
                if target == self.vfs_root or not target.exists():
                    self._send_json(404, {"error": "Path not found"})
                    return
                if target.is_dir():
                    for root, dirs, files in os.walk(target, topdown=False):
                        for f in files:
                            Path(root, f).unlink()
                        for d in dirs:
                            Path(root, d).rmdir()
                    target.rmdir()
                else:
                    target.unlink()
                self._send_json(200, {"ok": True})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        self._send_json(404, {"error": "Unknown endpoint"})


def main() -> None:
    parser = argparse.ArgumentParser(description="PiFrame Raspberry Pi File Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8080, help="HTTP port (default: 8080)")
    parser.add_argument("--root", default="./vfs-files", help="Directory to expose via PiFrame VFS")
    parser.add_argument("--web", default=".", help="Directory containing piframe-picker.html")
    args = parser.parse_args()

    vfs_root = Path(args.root).resolve()
    vfs_root.mkdir(parents=True, exist_ok=True)
    PiFrameHandler.vfs_root = vfs_root
    PiFrameHandler.web_root = Path(args.web).resolve()

    server = ThreadingHTTPServer((args.host, args.port), PiFrameHandler)
    print(f"PiFrame server running at http://{args.host}:{args.port}")
    print(f"Serving VFS directory: {vfs_root}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down PiFrame server.")
        server.server_close()


if __name__ == "__main__":
    main()