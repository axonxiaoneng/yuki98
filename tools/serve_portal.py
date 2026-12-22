#!/usr/bin/env python3
"""Serve the Yuki98 portal and local Win98 mailbox over loopback."""
import datetime
import os
import re
import threading
import time as _time
import urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST, PORT = "127.0.0.1", 8000
LOG = os.path.join(ROOT, "tools", "server.log")
PUBLIC_DIRS = {"site", "music", "video", "downloads"}
COMMAND_PATHS = {"/agent/next2.txt", "/agent/next.bat"}

class Handler(SimpleHTTPRequestHandler):
    server_version = "Yuki98Portal/1.0"
    protocol_version = "HTTP/1.1"
    command_lock = threading.Lock()

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, fmt, *args):
        try:
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write("%s  %s  %s\n" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                          self.client_address[0], fmt % args))
        except Exception:
            pass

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
            if url_path in COMMAND_PATHS:
                if relative.as_posix() != url_path[1:]:
                    raise FileNotFoundError
            else:
                requested_parts = requested.relative_to(ROOT).parts
                if not requested_parts or requested_parts[0].lower() not in PUBLIC_DIRS:
                    raise FileNotFoundError
                if not relative.parts or relative.parts[0].lower() != requested_parts[0].lower():
                    raise FileNotFoundError
                if path.is_dir():
                    index = (path / "index.html").resolve(strict=True)
                    if not index.is_file() or index.parent != path:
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
        if rng and self.command == "GET" and url_path not in COMMAND_PATHS:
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
        if not self._mp3_rewrite():
            return
        return super().do_HEAD()

    def do_POST(self):
        """Win98 的 VBS 代理通过 POST 回传命令输出。
        注意：必须把 body 读干净并关闭连接，否则 keep-alive 下未读的 body
        会污染后续请求，表现为「某一轮心跳整批丢失 + 时间线出现长空档」。
        """
        self.close_connection = True
        if self.path.split("?", 1)[0] != "/agent/upload":
            self.send_error(404)
            return
        try:
            te = (self.headers.get("Transfer-Encoding") or "").lower()
            if "chunked" in te:
                data = b""
                while True:
                    line = self.rfile.readline().strip()
                    if not line:
                        break
                    try:
                        n = int(line.split(b";")[0], 16)
                    except ValueError:
                        break
                    if n == 0:
                        self.rfile.readline()
                        break
                    data += self.rfile.read(n)
                    self.rfile.readline()
            else:
                n = int(self.headers.get("Content-Length") or 0)
                data = self.rfile.read(n) if n else b""
            p = os.path.join(ROOT, "agent", "out.txt")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)
            # 同时追加到 trace 日志，便于看分步进度
            try:
                with open(os.path.join(ROOT, "agent", "trace.log"), "ab") as tf:
                    tf.write(b"---- " + datetime.datetime.now().strftime("%H:%M:%S").encode() + b" ----\n" + data + b"\n")
            except Exception:
                pass
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")
            print("★ 收到 Win98 回传 %d 字节" % len(data), flush=True)
        except Exception as e:
            self.send_error(500, str(e))

    def do_GET(self):
        """命令文件：先正常下发，响应发完之后再删除（保留"只执行一次"语义）"""
        path = self.path.split("?")[0]
        # ---- 音乐库：网络电台 / 播放列表 ----
        if path == "/stream":
            return self.icy_stream()
        if path in ("/radio.pls", "/radio.m3u", "/music.m3u"):
            return self.playlist(path)
        if not self._mp3_rewrite():
            return
        if path not in COMMAND_PATHS:
            return super().do_GET()
        with self.command_lock:
            source = self.send_head()
            if source is None:
                return
            with source:
                self.copyfile(source, self.wfile)
            try:
                (ROOT / path[1:]).unlink(missing_ok=True)
            except OSError as e:
                print("[取命令] 删除失败 %s" % e, flush=True)

    # ---------- 音乐库：网络电台 + 播放列表 ----------
    STATION = "Yuki98 金曲电台"
    GENRE = "90s Pop"
    BR = 128

    def tracks(self):
        d = os.path.join(ROOT, "music")
        if not os.path.isdir(d):
            return []
        return sorted(f for f in os.listdir(d) if f.lower().endswith(".mp3"))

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
            print("[电台] 客户端断开，已播 %d KB" % (sent // 1024), flush=True)

    def alias_name(self, fn):
        """music ?????? -> music/n ???? URL ??(????????? URL ????)?"""
        stem, ext = os.path.splitext(fn)
        s = stem.replace(" - ", "-").replace(" ", "-")
        for ch in "%#?":
            s = s.replace(ch, "_")
        return s + ext

    def playlist(self, path):
        host = self.headers.get("Host") or ("10.0.2.2:%d" % PORT)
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

if __name__ == "__main__":
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    print("Yuki98 portal serving %s at http://%s:%d/" % (ROOT, HOST, PORT))
    httpd.serve_forever()
