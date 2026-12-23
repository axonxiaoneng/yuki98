#!/usr/bin/env python3
"""原生 RFB (VNC 3.8) 客户端 —— 用来接管老虚拟机（Win98 + TightVNC 1.3.x）。

为什么不用 vncdotool：实测它对 TightVNC 1.3.10 握手永远
`TimeoutError: Timeout while waiting for client response`（协议栈太挑）。
这个自写客户端只做纯 VNC auth（DES）+ Raw 编码，一次就通，且支持反向监听。

依赖：pyDes、Pillow（`pip install pyDes pillow`）

配置：环境变量 VNC_HOST（默认 127.0.0.1）、VNC_PORT（默认 5900）、
       VNC_PASSWORD 或 VNC_PASS_FILE（默认同目录 vnc_pass.txt）
       VNC_LISTEN_HOST（默认 127.0.0.1）、VNC_LISTEN_TIMEOUT（默认 45 秒）

子命令：
  shot  <out.png>            抓一屏
  key   <keysym> [down|up]   单键（X11 keysym：0xff0d=Enter 0xff1b=Esc 0xffe3=Ctrl 0xffe1=Shift）
  type  <text>               输入 ASCII 文本（自动处理大写 Shift）
  move  <x> <y>              移动指针
  click <x> <y> [btn]        点击（1=左键）
  dblclick <x> <y>
  script <file>              一次连接执行一串动作（**推荐**，见下）
  listen [port] <out.png>    反向模式：等 guest 里 TightVNC 托盘「Add New Client」连进来

script 文件每行一条指令，跳过空行与 `#`：
  shot <png> | type <文本> | key <keysym> | down <keysym> | up <keysym>
  move <x> <y> | click <x> <y> [btn] | dblclick <x> <y> | sleep <秒>

两条硬经验：
  1) **一整串动作必须在同一次连接里做完**：guest 的开始菜单状态不跨连接保留，
     分两次连接做「开菜单 → 点菜单项」，第二下点击会落在桌面上、只把菜单关掉。
  2) **要点的坐标必须先裁图放大量准**，别用整屏缩略图里估的坐标（会点空）。
     在 guest 里跑命令最省事的路径：Ctrl+Esc 开开始菜单 → 点「运行(R)...」→ type 命令 → key 0xff0d。
"""
import os
import pathlib
import math
import socket
import struct
import sys
import time

from vnc_config import password, run_cli

HOST = os.environ.get("VNC_HOST", "127.0.0.1")
PORT = int(os.environ.get("VNC_PORT", "5900"))


def recvn(s, n, timeout=60):
    s.settimeout(timeout)
    buf = b""
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            raise EOFError(f"连接中断（已收 {len(buf)}/{n} 字节）")
        buf += chunk
    return buf


def des_key(pw: str) -> bytes:
    """VNC 的 DES 密钥 = 每个字节按位反转（老密码上限 8 位，不足补 \\x00）"""
    b = pw.ljust(8, "\x00").encode("latin-1")[:8]
    return bytes(int(f"{c:08b}"[::-1], 2) for c in b)


class VNC:
    def __init__(self, shared=1, sock=None):
        secret = password()
        self.s = sock if sock is not None else socket.create_connection((HOST, PORT), timeout=20)
        try:
            self.handshake(shared, secret)
        except (Exception, SystemExit, KeyboardInterrupt):
            self.s.close()
            raise

    def handshake(self, shared, secret):
        import pyDes
        banner = recvn(self.s, 12)
        if not banner.startswith(b"RFB "):
            raise SystemExit("ERR: 不是 RFB 服务端")
        self.banner = banner.strip().decode()
        self.s.sendall(b"RFB 003.008\n")
        ntypes = recvn(self.s, 1)[0]
        if ntypes == 0:
            # 关键区分点：安全类型数为 0 = 服务端在认证之前就拒绝了（不是密码错）
            raise SystemExit("ERR: 服务端拒绝连接")
        types = recvn(self.s, ntypes)
        if 2 not in types:
            raise SystemExit(f"ERR: 不支持 VNC 认证，服务端提供: {list(types)}")
        self.s.sendall(bytes([2]))
        challenge = recvn(self.s, 16)
        d = pyDes.des(des_key(secret), pyDes.ECB, pad=None)
        self.s.sendall(d.encrypt(challenge[:8]) + d.encrypt(challenge[8:]))
        if struct.unpack(">I", recvn(self.s, 4))[0] != 0:
            raise SystemExit("ERR: 认证失败（密码不对）")
        self.s.sendall(struct.pack(">B", shared))
        si = recvn(self.s, 24)
        self.width, self.height = struct.unpack(">HH", si[:4])
        self.name = recvn(self.s, struct.unpack(">I", si[20:24])[0]).decode(errors="replace")
        # SetPixelFormat：请求 32bpp 真彩（老服务端常默认 8bpp 调色板，直接抓会拿到索引色）
        self.s.sendall(struct.pack(">B3xBBBBHHHBBB3x", 0, 32, 24, 0, 1, 255, 255, 255, 16, 8, 0))
        # SetEncodings：只用 Raw(0)
        self.s.sendall(struct.pack(">BBH", 2, 0, 1) + struct.pack(">i", 0))

    def key(self, keysym, down=True):
        self.s.sendall(struct.pack(">BBxxI", 4, 1 if down else 0, keysym))

    def press(self, keysym, hold=0.05):
        self.key(keysym, True)
        time.sleep(hold)
        self.key(keysym, False)

    def pointer(self, x, y, mask=0):
        self.s.sendall(struct.pack(">BBHH", 5, mask, x, y))

    def click(self, x, y, button=1):
        self.pointer(x, y, button)
        time.sleep(0.12)
        self.pointer(x, y, 0)
        time.sleep(0.15)

    def type_text(self, text):
        for ch in text:
            if ch == " ":
                self.press(0x20)
            elif ch in "\n\r":
                self.press(0xFF0D)
            elif "a" <= ch <= "z" or "0" <= ch <= "9":
                self.press(ord(ch))
            elif "A" <= ch <= "Z":
                self.key(0xFFE1, True)
                self.press(ord(ch))
                self.key(0xFFE1, False)
            else:
                kmap = {":": 0x3A, ".": 0x2E, "/": 0x2F, "\\": 0x5C, "-": 0x2D,
                        "_": 0x5F, "=": 0x3D, ";": 0x3B, "'": 0x27, ",": 0x2C}
                if ch in kmap:
                    self.press(kmap[ch])

    def capture(self, path):
        from PIL import Image

        self.s.sendall(struct.pack(">BBHHHH", 3, 0, 0, 0, self.width, self.height))
        while True:
            mtype = recvn(self.s, 1)[0]
            if mtype == 0:
                break
            if mtype == 1:               # SetColourMapEntries
                recvn(self.s, 5)
                n = struct.unpack(">H", recvn(self.s, 2))[0]
                recvn(self.s, n * 6)
            elif mtype == 3:             # ServerCutText
                recvn(self.s, 3)
                recvn(self.s, struct.unpack(">I", recvn(self.s, 4))[0])
        recvn(self.s, 1)
        nrects = struct.unpack(">H", recvn(self.s, 2))[0]
        img = Image.new("RGB", (self.width, self.height))
        for _ in range(nrects):
            x, y, w, h = struct.unpack(">HHHH", recvn(self.s, 8))
            enc = struct.unpack(">i", recvn(self.s, 4))[0]
            raw = recvn(self.s, w * h * 4, timeout=120)
            if enc != 0:
                raise SystemExit(f"ERR: 收到非 Raw 编码 {enc}")
            img.paste(Image.frombytes("RGB", (w, h), raw, "raw", "BGRX"), (x, y))
        img.save(path)
        return path, img.size


def connect_with_retry(tries=8, delay=20):
    """被『Refuse concurrent connections』拒时，等旧连接释放后重试。"""
    last = None
    for i in range(tries):
        try:
            return VNC()
        except SystemExit as e:
            last = e
            if "拒绝" in str(e):
                print(f"  被拒（有旧连接占位）→ {delay}s 后重试 ({i+1}/{tries})", flush=True)
                time.sleep(delay)
                continue
            raise
    raise SystemExit(str(last))


DEFAULT_SHOT = "/tmp/vnc_shot.png"


def listen_once(port, out):
    """反向模式：guest 托盘 → Add New Client → 10.0.2.2:<port>（不入站，绕开拒绝规则）"""
    password()
    host = os.environ.get("VNC_LISTEN_HOST", "127.0.0.1")
    timeout = float(os.environ.get("VNC_LISTEN_TIMEOUT", "45"))
    if not host or host == "0.0.0.0" or not math.isfinite(timeout) or timeout <= 0:
        raise SystemExit("Set a specific VNC_LISTEN_HOST and a positive VNC_LISTEN_TIMEOUT.")
    with socket.socket() as listener:
        address = socket.gethostbyname(host)
        if address == "0.0.0.0":
            raise SystemExit("Set a specific VNC_LISTEN_HOST.")
        if os.name == "nt":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((address, port))
        listener.listen(1)
        listener.settimeout(timeout)
        print("Waiting for one reverse VNC connection on port %d (%.1fs)." % (port, timeout), flush=True)
        conn, _ = listener.accept()
    with conn:
        v = VNC(sock=conn)
        print("  OK", v.capture(out))


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    cmd = sys.argv[1]
    if cmd == "listen":
        listen_once(int(sys.argv[2]) if len(sys.argv) > 2 else 5500,
                    sys.argv[3] if len(sys.argv) > 3 else DEFAULT_SHOT)
        return
    t0 = time.time()
    v = connect_with_retry()
    with v.s:
        print(f"  屏幕 {v.width}x{v.height}")
        if cmd == "shot":
            p, size = v.capture(sys.argv[2] if len(sys.argv) > 2 else DEFAULT_SHOT)
            print(f"  OK {p} {size[0]}x{size[1]} ({time.time()-t0:.1f}s)")
        elif cmd == "key":
            v.press(int(sys.argv[2], 0))
            print("  OK key")
        elif cmd == "type":
            v.type_text(sys.argv[2])
            print("  OK type")
        elif cmd == "move":
            v.pointer(int(sys.argv[2]), int(sys.argv[3]))
            print("  OK move")
        elif cmd in ("click", "dblclick"):
            x, y = int(sys.argv[2]), int(sys.argv[3])
            b = int(sys.argv[4]) if len(sys.argv) > 4 else 1
            v.click(x, y, b)
            if cmd == "dblclick":
                v.click(x, y, b)
            print(f"  OK {cmd}")
        elif cmd == "script":
            for raw in pathlib.Path(sys.argv[2]).read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(None, 1)
                op = parts[0].lower()
                arg = parts[1].strip() if len(parts) > 1 else ""
                if op == "shot":
                    p, size = v.capture(arg or DEFAULT_SHOT)
                    print(f"  shot -> {p} {size[0]}x{size[1]}", flush=True)
                elif op == "type":
                    v.type_text(arg)
                    print(f"  type: {len(arg)} 字符", flush=True)
                elif op == "key":
                    v.press(int(arg, 0))
                    print(f"  key {arg}", flush=True)
                elif op in ("down", "up"):
                    v.key(int(arg, 0), op == "down")
                    print(f"  {op} {arg}", flush=True)
                elif op == "move":
                    x, y = arg.split()[:2]
                    v.pointer(int(x), int(y))
                    print(f"  move {x},{y}", flush=True)
                elif op in ("click", "dblclick"):
                    a = arg.split()
                    x, y = int(a[0]), int(a[1])
                    b = int(a[2]) if len(a) > 2 else 1
                    v.click(x, y, b)
                    if op == "dblclick":
                        v.click(x, y, b)
                    print(f"  {op} {x},{y}", flush=True)
                elif op == "sleep":
                    time.sleep(float(arg))
                else:
                    print("  ? 未知指令", flush=True)
        else:
            raise SystemExit("未知命令")


if __name__ == "__main__":
    sys.exit(run_cli(main))
