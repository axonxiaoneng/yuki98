#!/usr/bin/env python3
"""Serve the Yuki98 portal and local Win98 mailbox over loopback."""
import argparse
import hmac
import os
import re
import sys
import tempfile
import threading
import time as _time
import urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

from runtime_log import LOG_DIR, runtime_log

ROOT = Path(__file__).resolve().parents[1]
HOST, PORT = "127.0.0.1", 8000
AGENT_DIR = ROOT / "agent"
TOKEN_FILE = AGENT_DIR / "agent_token.txt"
MAX_UPLOAD = 1024 * 1024
PUBLIC_DIRS = {"site", "music", "video", "downloads"}
COMMAND_PATHS = {"/agent/next2.txt", "/agent/next.bat"}

PRIVATE_NAMES = {".git", "agent", "tools", "logs", "hotdl_creds.txt", "vnc_pass.txt", "agent_token.txt"}


def is_public(parts):
    return (bool(parts) and parts[0].lower() in PUBLIC_DIRS
            and all(not name.startswith(".") and name.lower() not in PRIVATE_NAMES for name in parts))


class PortalServer(ThreadingHTTPServer):
    def __init__(self, address, portal_log, agent_log, token=None, agent_dir=AGENT_DIR, control=None):
        self.portal_log = portal_log
        self.agent_log = agent_log
        self.token = token
        self.agent_dir = agent_dir
        self.control = control
        self.stop_requested = False
        super().__init__(address, Handler)

    def service_actions(self):
        if not self.stop_requested and self.control and self.control.with_suffix(".stop").is_file():
            self.stop_requested = True
            # shutdown() must run outside serve_forever's thread.
            threading.Thread(target=self.shutdown, daemon=True).start()

    def handle_error(self, request, client_address):
        self.portal_log.warning("Request failed (%s)", sys.exc_info()[0].__name__)


class Handler(SimpleHTTPRequestHandler):
    server_version = "Yuki98Portal/1.0"
    protocol_version = "HTTP/1.1"
    command_lock = threading.Lock()

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def setup(self):
        self.request.settimeout(20)
        super().setup()

    def log_message(self, fmt, *args):
        # BaseHTTPRequestHandler can include raw request lines or header-derived errors.
        pass

    def log_request(self, code="-", size="-"):
        path = getattr(self, "path", "").split("?", 1)[0]
        if path in COMMAND_PATHS or path == "/agent/upload":
            # Normal empty-mailbox polls and status uploads are frequent.
            if self.server.agent_log and code not in (200, 404):
                self.server.agent_log.warning("Mailbox request rejected (HTTP %s)", code)
        else:
            self.server.portal_log.info("Static or media request (HTTP %s)", code)

    def guess_type(self, path):
        p = str(path).lower()
        if p.endswith((".iso", ".img", ".bin", ".7z", ".rar", ".isz")): return "application/octet-stream"
        # RealMedia 家族：.rm 是视频容器，必须用 vnd.rn-realmedia，否则 RealPlayer 会当纯音频处理
        if p.endswith(".rm"):   return "application/vnd.rn-realmedia"
        if p.endswith(".ram"):  return "audio/x-pn-realaudio"
        if p.endswith(".rpm"):  return "audio/x-pn-realaudio-plugin"   # 插件专用播放列表（IE 用它把播放器嵌进页面）
        if p.endswith(".ra"):   return "audio/x-pn-realaudio"
        # 音乐库：MP3 点播 + Winamp 播放列表
        if p.endswith(".mp3"):  return "audio/mpeg"
        if p.endswith(".m3u"):  return "audio/x-mpegurl"
        if p.endswith(".pls"):  return "audio/x-scpls"
        return super().guess_type(path)

    def send_head(self):
        # A handler may handle multiple requests on one connection.
        self._range = None
        url_path, _, query = self.path.partition("?")
        requested = Path(self.translate_path(self.path))
        try:
            path = requested.resolve(strict=True)
            relative = path.relative_to(ROOT)
            requested_parts = requested.relative_to(ROOT).parts
            if (not is_public(requested_parts) or not is_public(relative.parts)
                    or relative.parts[0].lower() != requested_parts[0].lower()):
                raise FileNotFoundError
            if path.is_dir():
                index = (path / "index.html").resolve(strict=True)
                if index.parent != path or index.name.lower() != "index.html":
                    raise FileNotFoundError
                if not url_path.endswith("/"):
                    location = url_path + "/" + (("?" + query) if query else "")
                    self.send_response(301)
                    self.send_header("Location", location)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
                path = index
            elif url_path.endswith("/"):
                raise FileNotFoundError
            if not path.is_file():
                raise FileNotFoundError
            f = path.open("rb")
        except (OSError, ValueError, RuntimeError):
            self.send_error(404, "File not found")
            return None
        st = os.fstat(f.fileno())
        size = st.st_size
        ctype = self.guess_type(path)
        start, end, code = 0, size - 1, 200
        rng = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", self.headers.get("Range", ""))
        if rng and self.command == "GET":
            first, last = rng.groups()
            try:
                if first:
                    left = int(first)
                    right = int(last) if last else max(left, end)
                    if right >= left:
                        start, end, code = left, min(right, end), 206
                elif last:
                    start, code = max(size - int(last), 0), 206
            except ValueError:
                pass
        if code == 206 and start > end:
            f.close()
            self.send_response(416)
            self.send_header("Content-Range", "bytes */%d" % size)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Last-Modified", self.date_time_string(st.st_mtime))
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        f.seek(start)
        self._range = (start, end)
        return f

    def _mp3_rewrite(self):
        """Map /mp3/<name> to /music/<name> and hand it to the static handler (keeps MIME/Range/Content-Length)."""
        path = self.path.split("?")[0]
        if not path.startswith("/mp3/"):
            return True
        raw = path[5:]
        try:
            rb = urllib.parse.unquote_to_bytes(raw.encode("latin-1"))
        except UnicodeEncodeError:
            rb = urllib.parse.unquote_to_bytes(raw)
        try:
            fn = rb.decode("utf-8")
        except UnicodeDecodeError:
            fn = rb.decode("gbk", "replace")
        if (not fn) or ("\\" in fn) or fn.startswith(".") or (".." in fn) or (fn.count("/") > 1) or (fn.count("/") == 1 and not fn.startswith("n/")):
            self.send_error(404, "bad track name")
            return False
        self.path = "/music/" + urllib.parse.quote(fn)
        return True

    def do_HEAD(self):
        if self.path.split("?", 1)[0] in COMMAND_PATHS:
            self.fetch_command(head=True)
        elif self._mp3_rewrite():
            super().do_HEAD()

    def authorize_agent(self):
        if not self.server.token:
            self.send_error(404)
            return False
        supplied = self.headers.get("Authorization", "").encode("latin-1")
        if not hmac.compare_digest(supplied, b"Bearer " + self.server.token):
            self.close_connection = True
            self.send_response(401)
            self.send_header("WWW-Authenticate", "Bearer")
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return False
        return True

    def fetch_command(self, head=False):
        if not self.authorize_agent():
            return
        name = self.path.split("?", 1)[0].rsplit("/", 1)[1]
        path = self.server.agent_dir / name
        with self.command_lock:
            try:
                if path.resolve(strict=True) != path or not path.is_file():
                    raise FileNotFoundError
                with path.open("rb") as source:
                    data = source.read(MAX_UPLOAD + 1)
            except OSError:
                self.send_error(404)
                return
            if len(data) > MAX_UPLOAD:
                self.send_error(413)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store, no-cache")
            self.send_header("Expires", "0")
            self.end_headers()
            if not head:
                self.wfile.write(data)
                try:
                    path.unlink()
                    self.server.agent_log.info("Command dispatched (%d bytes)", len(data))
                except OSError as error:
                    self.server.agent_log.error("Could not clear mailbox (%s)", type(error).__name__)

    def read_upload(self):
        transfer = self.headers.get("Transfer-Encoding", "").lower()
        if not transfer:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= MAX_UPLOAD:
                raise OverflowError
            data = self.rfile.read(length)
            if len(data) != length:
                raise ValueError
            return data
        if transfer != "chunked" or "Content-Length" in self.headers:
            raise ValueError
        data = bytearray()
        while True:
            line = self.rfile.readline(129)
            if len(line) > 128 or not line.endswith(b"\r\n"):
                raise ValueError
            digits = line[:-2].split(b";", 1)[0]
            if not re.fullmatch(rb"[0-9a-fA-F]+", digits):
                raise ValueError
            length = int(digits, 16)
            if length == 0:
                return data
            if length > MAX_UPLOAD - len(data):
                raise OverflowError
            chunk = self.rfile.read(length)
            if len(chunk) != length or self.rfile.read(2) != b"\r\n":
                raise ValueError
            data.extend(chunk)

    def do_POST(self):
        self.close_connection = True
        if self.path.split("?", 1)[0] != "/agent/upload":
            self.send_error(404)
            return
        if not self.authorize_agent():
            return
        try:
            data = self.read_upload()
        except OverflowError:
            self.send_error(413)
            return
        except (ValueError, TimeoutError):
            self.send_error(400)
            return
        if self.headers.get("X-Yuki98-Status") != "1":
            temp = None
            try:
                with tempfile.NamedTemporaryFile(dir=self.server.agent_dir, suffix=".tmp", delete=False) as out:
                    temp = Path(out.name)
                    out.write(data)
                temp.replace(self.server.agent_dir / "out.txt")
            except OSError as error:
                self.server.agent_log.error("Could not save reply (%s)", type(error).__name__)
                self.send_error(500)
                return
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
            self.server.agent_log.info("Reply received (%d bytes)", len(data))
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(b"ok")

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in COMMAND_PATHS:
            return self.fetch_command()
        if path == "/stream":
            return self.icy_stream()
        if path in ("/radio.pls", "/radio.m3u", "/music.m3u"):
            return self.playlist(path)
        if self._mp3_rewrite():
            super().do_GET()

    # ---------- 音乐库：网络电台 + 播放列表 ----------
    STATION = "Yuki98 金曲电台"
    GENRE = "90s Pop"
    BR = 128

    def tracks(self):
        d = os.path.join(ROOT, "music")
        if not os.path.isdir(d):
            return []
        return sorted(
            p.name for p in Path(d).glob("*")
            if p.suffix.lower() == ".mp3" and p.is_file() and p.resolve() == p
        )

    def icy_stream(self):
        """SHOUTcast/Icecast 风格连续 MP3 流 —— Winamp 2.76 内置网络功能直接认。
        icy-name 用 GBK 编码，Winamp 在中文 98 里才显示得对。"""
        lst = self.tracks()
        if not lst:
            self.send_error(404, "no tracks")
            return
        sent = 0
        self.close_connection = True
        self.log_request(200)
        try:
            hdr = (b"HTTP/1.0 200 OK\r\n"
                   b"Content-Type: audio/mpeg\r\n"
                   b"icy-name: " + self.STATION.encode("gbk", "replace") + b"\r\n"
                   b"icy-genre: " + self.GENRE.encode("ascii", "replace") + b"\r\n"
                   b"icy-br: " + str(self.BR).encode() + b"\r\n"
                   b"icy-pub: 0\r\n"
                   b"Cache-Control: no-cache\r\n"
                   b"Connection: close\r\n\r\n")
            self.wfile.write(hdr)
            bps = self.BR * 1000 // 8
            lead = 128 * 1024
            t0 = None
            base_sent = 0
            while True:
                for fn in lst:
                    with open(os.path.join(ROOT, "music", fn), "rb") as f:
                        while True:
                            b = f.read(4096)
                            if not b:
                                break
                            self.wfile.write(b)
                            sent += len(b)
                            if t0 is None:
                                if sent >= lead:            # 起播缓冲发完，开始按实时速率
                                    t0 = _time.time(); base_sent = sent
                            else:
                                lag = (sent - base_sent) / bps - (_time.time() - t0)
                                if lag > 0:
                                    _time.sleep(min(lag, 2.0))
        except (BrokenPipeError, ConnectionResetError):
            self.server.portal_log.info("Radio client disconnected (%d KiB)", sent // 1024)

    def alias_name(self, fn):
        """music ?????? -> music/n ???? URL ??(????????? URL ????)?"""
        stem, ext = os.path.splitext(fn)
        s = stem.replace(" - ", "-").replace(" ", "-")
        for ch in "%#?":
            s = s.replace(ch, "_")
        return s + ext

    def playlist(self, path):
        host = self.headers.get("Host") or ("10.0.2.2:%d" % PORT)
        if not re.fullmatch(r"(?:127\.0\.0\.1|localhost|10\.0\.2\.2)(?::[0-9]{1,5})?", host, flags=re.I):
            self.send_error(400)
            return
        base = "http://%s" % host
        if path.endswith(".pls"):
            body = ("[playlist]\r\nNumberOfEntries=1\r\nFile1=%s/stream\r\n"
                    "Title1=%s\r\nLength1=-1\r\nVersion=2\r\n"
                    % (base, self.STATION)).encode("gbk", "replace")
            ctype = "audio/x-scpls"
        else:
            out = ["#EXTM3U"]
            if path == "/radio.m3u":
                out += ["#EXTINF:-1,%s" % self.STATION, "%s/stream" % base]
            else:
                for fn in self.tracks():
                    out.append("#EXTINF:-1,%s" % os.path.splitext(fn)[0])
                    out.append("%s/mp3/n/%s" % (base, self.alias_name(fn)))
            body = ("\r\n".join(out) + "\r\n").encode("gbk", "replace")
            ctype = "audio/x-mpegurl"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Last-Modified", self.date_time_string())
        self.end_headers()
        self.wfile.write(body)

    def copyfile(self, src, dst):
        rng = getattr(self, "_range", None)
        if rng is None:
            return super().copyfile(src, dst)
        remaining = rng[1] - rng[0] + 1
        while remaining > 0:
            chunk = src.read(min(64 * 1024, remaining))
            if not chunk:
                break
            dst.write(chunk)
            remaining -= len(chunk)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--enable-agent", action="store_true")
    parser.add_argument("--managed", metavar="INSTANCE_ID", help=argparse.SUPPRESS)
    args = parser.parse_args()
    portal_log = runtime_log("portal")
    token = None
    if args.managed and not re.fullmatch(r"[a-f0-9]{32}", args.managed):
        parser.error("Invalid managed instance ID")
    control = LOG_DIR / ("portal-%d-%s.ready" % (args.port, args.managed)) if args.managed else None
    try:
        if args.enable_agent or os.environ.get("YUKI98_ENABLE_AGENT") == "1":
            configured = os.environ.get("YUKI98_AGENT_TOKEN", "")
            if not configured:
                configured = TOKEN_FILE.read_text(encoding="ascii").strip()
            if configured == "REPLACE_WITH_A_NEW_RANDOM_TOKEN" or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", configured):
                raise ValueError
            token = configured.encode("ascii")
            AGENT_DIR.mkdir(exist_ok=True)
            if AGENT_DIR.resolve() != AGENT_DIR:
                raise ValueError
        agent_log = runtime_log("agent") if token else None
        with PortalServer((HOST, args.port), portal_log, agent_log, token, control=control) as server:
            port = server.server_port
            portal_log.info("Listening on %s:%d (Agent enabled=%s)", HOST, port, bool(token))
            if control:
                control.touch(exist_ok=False)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, OverflowError) as error:
        portal_log.error("Startup or server failure (%s, errno=%s)", type(error).__name__, getattr(error, "errno", None))
        if token is None and (args.enable_agent or os.environ.get("YUKI98_ENABLE_AGENT") == "1"):
            print("Agent requires YUKI98_AGENT_TOKEN or agent/agent_token.txt (32-128 URL-safe ASCII characters).",
                  file=sys.stderr)
        print("Yuki98 server failed. See logs/portal.log.", file=sys.stderr)
        return 1
    finally:
        if control:
            control.unlink(missing_ok=True)
            control.with_suffix(".stop").unlink(missing_ok=True)
        portal_log.info("Server exited")
    return 0


if __name__ == "__main__":
    sys.exit(main())
