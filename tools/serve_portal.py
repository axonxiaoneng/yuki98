#!/usr/bin/env python3
"""Yuki98 家园本地静态服务（给 86Box 里的 Win98/IE5 访问）
- 文档根：D:\win9x\yuki98
- 监听：0.0.0.0:8000（SLiRP 里用 http://10.0.2.2:8000/ 访问）
- 支持 Range 断点续传；带访问日志 tools\server.log
"""
import os, datetime, time as _time, urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = r"D:\win9x\yuki98"
HOST, PORT = "0.0.0.0", 8000
LOG = os.path.join(ROOT, "tools", "server.log")

class Handler(SimpleHTTPRequestHandler):
    server_version = "Yuki98Portal/1.0"
    protocol_version = "HTTP/1.1"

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
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            return super().send_head()
        if not os.path.exists(path):
            self.send_error(404, "File not found")
            return None
        try:
            f = open(path, "rb")
        except OSError:
            self.send_error(404, "File not found")
            return None
        st = os.fstat(f.fileno())
        size = st.st_size
        ctype = self.guess_type(path)
        start, end, code = 0, max(size - 1, 0), 200
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            try:
                spec = rng.split("=", 1)[1].split(",")[0].strip()
                s, _, e = spec.partition("-")
                if s:
                    start = int(s); end = int(e) if e else size - 1
                else:
                    start = max(size - int(e), 0); end = size - 1
                if 0 <= start <= end < size:
                    code = 206
                else:
                    start, end, code = 0, size - 1, 200
            except Exception:
                start, end, code = 0, size - 1, 200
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
        try:
            self.close_connection = True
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
            if self.path.startswith("/agent/upload"):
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
                return
            self.send_error(404)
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
        # ---- ???:????(music.m3u ??????????)----        # ---- music library: single-track link (this is the route music.m3u uses) ----
        if path.startswith("/mp3/"):
            if not self._mp3_rewrite():
                return
            return super().do_GET()
        cmd_file = None
        for name in ("next2.txt", "next.bat"):
            if path.endswith("/agent/" + name):
                cmd_file = os.path.join(ROOT, "agent", name)
        try:
            return super().do_GET()
        finally:
            if cmd_file and os.path.exists(cmd_file):
                try:
                    os.remove(cmd_file)
                    print("[取命令] 已下发并删除 %s" % os.path.basename(cmd_file), flush=True)
                except Exception as e:
                    print("[取命令] 删除失败(可忽略) %s" % e, flush=True)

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
