"""Talks to Beam: opens it, looks at it, and sends it pictures, levels and lasers.

No Blender in here, so the MCP server uses it too. Beam listens in three ways:
NDI for live pictures, sACN for the projectors' levels, and Ponk for the lasers.
Opening shows, cameras and screenshots go through its developer port (9223).
"""

import base64
import ctypes
import json
import os
import shutil
import socket
import struct
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

PORT = 9223
HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SHOW = "document.querySelector('#app').__vue_app__.config.globalProperties.$show"
LIVE = {v: f"lux-live-{v}" for v in ("front", "left", "right")}


class BeamError(Exception):
    pass


_python = []


def python():
    """The start of a command that runs Python with numpy and Pillow, which the show's own scripts need."""
    if not _python:
        for folder in os.environ.get("PATH", "").split(os.pathsep):
            exe = Path(folder) / ("python.exe" if os.name == "nt" else "python3")
            if folder and exe.exists() and "WindowsApps" not in folder and subprocess.run([str(exe), "-c", "import numpy, PIL"], stdin=subprocess.DEVNULL, capture_output=True, creationflags=HIDE).returncode == 0:
                _python.append([str(exe)])
                break
        else:
            if not shutil.which("uv"):
                raise BeamError("Lux needs Python with numpy and Pillow to write and play shows. Run: python -m pip install numpy pillow")
            _python.append(["uv", "run", "--no-project", "--with", "numpy", "--with", "pillow", "python"])
    return _python[0]


# --- Remote control -------------------------------------------------------------
def page():
    try:
        socket.create_connection(("127.0.0.1", PORT), 0.25).close()  # Windows takes two seconds to say no
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=2) as got:
            pages = json.load(got)
    except OSError:
        return None
    return next((p for p in pages if p.get("type") == "page" and p.get("url", "").startswith("http://localhost:5173")), None)


class Line:
    """A small websocket to Beam's window, for one command after another."""

    def __init__(self, timeout=20):
        target = page()
        if not target:
            raise BeamError("Beam isn't open, or was opened without its developer port. Open it from Lux.")
        where = target["webSocketDebuggerUrl"].split("/", 3)
        host, port = where[2].split(":")
        self.number, self.socket = 0, socket.create_connection((host, int(port)), timeout)
        self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        nonce = base64.b64encode(os.urandom(16)).decode()
        self.socket.sendall((f"GET /{where[3]} HTTP/1.1\r\nHost: {where[2]}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                             f"Sec-WebSocket-Key: {nonce}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        self.file = self.socket.makefile("rb")
        if b"101" not in self.file.readline():
            self.close()
            raise BeamError("Beam refused the connection.")
        while self.file.readline().strip():
            pass

    def close(self):
        self.file.close()
        self.socket.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _read(self, n):
        got = self.file.read(n)
        if len(got) < n:
            raise BeamError("Beam closed the connection.")
        return got

    def call(self, method, params=None):
        self.number += 1
        body = json.dumps({"id": self.number, "method": method, "params": params or {}}).encode()
        n = len(body)
        head = b"\x81" + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n))
        mask = os.urandom(4)
        self.socket.sendall(head + mask + bytes(b ^ mask[i & 3] for i, b in enumerate(body)))
        text = b""
        while True:
            a, b = self._read(2)
            size = b & 127
            size = struct.unpack(">H", self._read(2))[0] if size == 126 else struct.unpack(">Q", self._read(8))[0] if size == 127 else size
            part = self._read(size)
            if a & 15 in (0, 1):
                text += part
                if a & 128:
                    got = json.loads(text)
                    text = b""
                    if got.get("id") == self.number:
                        break
            elif a & 15 == 8:
                raise BeamError("Beam closed the connection.")
        if "error" in got:
            raise BeamError(got["error"].get("message", "Beam refused that."))
        return got["result"]


def call(method, params=None, timeout=20):
    """One command to Beam's window."""
    with Line(timeout) as line:
        return line.call(method, params)


def run(script, timeout=20, line=None):
    """The value of some JavaScript in Beam's window."""
    ask = {"expression": script, "awaitPromise": True, "returnByValue": True}
    got = line.call("Runtime.evaluate", ask) if line else call("Runtime.evaluate", ask, timeout)
    if "exceptionDetails" in got:
        raise BeamError(got["exceptionDetails"].get("exception", {}).get("description", "The script failed in Beam.")[:500])
    return got["result"].get("value")


MODULE = """const live = (p) => { const l = performance.getEntriesByType('resource').map((e) => e.name).filter((n) => n.split('?')[0].endsWith(p)); return l.length ? l[l.length - 1] : p; };
const load = (p) => import(live(p)).then((m) => m.default);"""


def state():
    """What Beam has open. None when it isn't running."""
    if not page():
        return None
    try:
        return json.loads(run(f"""(async () => {{ const s = {SHOW}; const v = s.visualizerHandle;
          return JSON.stringify({{ path: s.documentPath || null, saved: !!s.isSaved, ready: !!(v && v.renderer),
            fixtures: s.fixturePool ? s.fixturePool.fixtures.map((f) => f.name) : [], house: v ? !!v.houseLights : null }}); }})()""", 5))
    except (BeamError, OSError, ValueError, TypeError):
        return {"path": None, "saved": True, "ready": False, "fixtures": []}


def launch(command, hidden=False):
    """Start a program that stays open when the one that started it closes.

    A client ends its MCP server together with everything the server started, and
    that must never close Beam or Blender with someone's work in it.
    """
    if os.name != "nt":
        subprocess.Popen(command, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    # Windows itself starts it, so it belongs to nobody. The environment has to be handed over.
    make = ("$c = [Console]::In.ReadToEnd() | ConvertFrom-Json; "
            "$s = New-CimInstance Win32_ProcessStartup -ClientOnly -Property @{ EnvironmentVariables = [string[]]$c.env; ShowWindow = [uint16]$c.show }; "
            "$r = Invoke-CimMethod Win32_Process Create -Arguments @{ CommandLine = $c.command; ProcessStartupInformation = $s }; exit $r.ReturnValue")
    ask = json.dumps({"command": subprocess.list2cmdline(command), "env": [f"{k}={v}" for k, v in os.environ.items()], "show": int(not hidden)})
    done = subprocess.run(["powershell", "-NoProfile", "-Command", make], input=ask, text=True, capture_output=True, creationflags=HIDE)
    if done.returncode:
        raise BeamError(f"Windows wouldn't start {command[0]}. {done.stderr.strip()[-200:]}")


def start(beam_folder, show, foreground=True, wait=90):
    """Open a show. Beam only reads a show's own videos when it starts, so it has to be closed first."""
    now = state()
    if now:
        if now["path"] and Path(now["path"]) == Path(show):
            return now
        ours = now["path"] and any(part in Path(now["path"]).as_posix() for part in ("/lux-blender/dist/", "/cube-wall/dist/"))
        if not ours or not now["saved"]:  # never close someone's own work
            raise BeamError(f"Beam is already open with {now['path'] or 'another show'}{'' if now['saved'] else ', and it has changes that are not saved'}. Close it first, then try again.")
        subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(Path(beam_folder) / "tools" / "dev" / "stop.ps1")],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDE)
        until = time.time() + 15
        while page() and time.time() < until:
            time.sleep(0.5)
        if page():
            raise BeamError("Beam didn't close. Close it yourself, then try again.")
    script = Path(beam_folder) / "tools" / "dev" / "launch.ps1"
    if not (Path(beam_folder) / "node_modules" / "electron").exists():
        raise BeamError("Beam isn't installed yet. Run npm install in inc/Beam once.")
    launch(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Show", str(show), *(["-Foreground"] if foreground else [])], True)
    until = time.time() + wait
    while time.time() < until:
        now = state()
        if now and now["ready"] and now["fixtures"]:
            return now
        time.sleep(1)
    raise BeamError(f"Beam didn't open in {wait} seconds. The reason may be in {Path(beam_folder) / 'tools/dev/out/app.log'}")


def bind(wait=20):
    """Point the live show's three inputs at Blender's pictures, from the start: Beam would hold on to a Blender that has closed."""
    host = socket.gethostname().upper()
    names = {LIVE[v]: f"{host} (Lux {v})" for v in LIVE}
    return run(f"""(async () => {{ {MODULE}
      const r = await load('/src/plugins/visualizer/video_router.js');
      const every = Object.entries({json.dumps(names)}); every.forEach(([uid]) => r.bind(uid, null)); await new Promise((k) => setTimeout(k, 400));
      every.forEach(([uid, name]) => r.bind(uid, name)); return 'ok'; }})()""", wait)


CAMERAS = {"front": ((0, -12.9, 2.25), (0, 0, 2.6), 38), "audience": ((-6.2, -9.6, 1.35), (0.1, 0, 2.5), 40), "close": ((-3.6, -5.6, 1.35), (0.7, 0, 2.5), 45),
           "dj": ((0.2, -5.2, 1.6), (0.23, 0, 1.35), 40)}


def camera(name=None, position=None, target=None, fov=40):
    """Move Beam's view. Positions are in the stage's metres: x right, y upstage, z up."""
    if name:
        if name not in CAMERAS:
            raise BeamError(f"There is no camera called {name}. Choose from: {', '.join(CAMERAS)}")
        position, target, fov = CAMERAS[name]
    p, t = (dict(zip("xyz", map(float, a))) for a in (position, target))
    run(f"""(async () => {{ {MODULE} const v = {SHOW}.visualizerHandle; const c = await load('/src/plugins/visualizer/controls.js');
      if (c.cancelFly) c.cancelFly(); v.autoRotate = false; if (v.orthographic) v.orthographic = false;
      v.viewpoint = {{ position: {json.dumps(p)}, target: {json.dumps(t)} }}; v.perspectiveCamera.fov = {float(fov)}; v.perspectiveCamera.updateProjectionMatrix(); return 'ok'; }})()""")


def house(on):
    run(f"(() => {{ {SHOW}.visualizerHandle.houseLights = {'true' if on else 'false'}; return 'ok'; }})()")


def screenshot():
    """Beam's window as PNG bytes."""
    return base64.b64decode(call("Page.captureScreenshot", {"format": "png"}, 30)["data"])


# --- Live pictures ----------------------------------------------------------------
class _Source(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char_p), ("groups", ctypes.c_char_p), ("clock_video", ctypes.c_bool), ("clock_audio", ctypes.c_bool)]


class _Frame(ctypes.Structure):
    _fields_ = [("xres", ctypes.c_int), ("yres", ctypes.c_int), ("fourcc", ctypes.c_uint32), ("rate_n", ctypes.c_int), ("rate_d", ctypes.c_int),
                ("aspect", ctypes.c_float), ("format", ctypes.c_int), ("timecode", ctypes.c_int64), ("data", ctypes.c_void_p),
                ("stride", ctypes.c_int), ("metadata", ctypes.c_char_p), ("timestamp", ctypes.c_int64)]


class Ndi:
    """Sends each projector's picture as an NDI stream, with the NDI library that comes with Beam."""

    def __init__(self, beam_folder):
        path = Path(beam_folder) / "node_modules" / "@grandi" / "win32-x64" / "Processing.NDI.Lib.x64.dll"
        if not path.exists():
            raise BeamError("Beam's NDI library is missing. Run npm install in inc/Beam once.")
        self.lib = ctypes.CDLL(str(path))
        self.lib.NDIlib_send_create.restype = ctypes.c_void_p
        self.lib.NDIlib_send_create.argtypes = [ctypes.POINTER(_Source)]
        self.lib.NDIlib_send_send_video_v2.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Frame)]
        self.lib.NDIlib_send_destroy.argtypes = [ctypes.c_void_p]
        self.lib.NDIlib_send_get_no_connections.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.lib.NDIlib_initialize.restype = ctypes.c_bool
        if not self.lib.NDIlib_initialize():
            raise BeamError("NDI can't run on this PC.")
        self.senders = {}
        for v in LIVE:
            self.senders[v] = self.lib.NDIlib_send_create(ctypes.byref(_Source(f"Lux {v}".encode(), None, False, False)))

    def send(self, view, rgba):
        import numpy as np
        a = np.ascontiguousarray(rgba)
        h, w = a.shape[:2]
        f = _Frame(w, h, 0x58424752, 30, 1, w / h, 1, 0x7FFFFFFFFFFFFFFF, a.ctypes.data, w * 4, None, 0)  # RGBX, progressive
        self.lib.NDIlib_send_send_video_v2(self.senders[view], ctypes.byref(f))

    def watched(self):
        return sum(self.lib.NDIlib_send_get_no_connections(s, 0) for s in self.senders.values())

    def close(self):
        for s in self.senders.values():
            self.lib.NDIlib_send_destroy(s)
        self.senders = {}


PONK_FIRST = 901  # the laser numbers that the stage in Beam listens for
CID = uuid.uuid5(uuid.NAMESPACE_DNS, "lux-blender").bytes


def sacn(universe, sequence, dmx, priority=100):
    dmp = struct.pack(">HBBHHH", 0x7000 | (11 + len(dmx)), 0x02, 0xA1, 0, 1, len(dmx) + 1) + b"\0" + dmx
    frame = struct.pack(">HI64sBHBBH", 0x7000 | (77 + len(dmp)), 2, b"Lux in Blender", priority, 0, sequence, 0, universe)
    return struct.pack(">HH12sHI16s", 0x10, 0, b"ASC-E1.17\0\0\0", 0x7000 | (22 + len(frame + dmp)), 4, CID) + frame + dmp


def ponk(sender, name, number, lines, chunk=1400):
    data = b""
    for points, rgb in lines:
        data += struct.pack("<BBH", 1, 0, len(points)) + b"".join(struct.pack("<ff3B", x, y, *rgb) for x, y in points)
    chunks = [data[i:i + chunk] for i in range(0, len(data), chunk)] or [b""]
    crc = sum(data) & 0xFFFFFFFF
    for i, part in enumerate(chunks):
        yield struct.pack("<8sBI32sBBBI", b"PONK-UDP", 0, sender, name.encode(), number, len(chunks), i, crc) + part


class Wire:
    """Projector levels as sACN and laser drawings as Ponk, the way play.py sends them."""

    def __init__(self, to="127.0.0.1"):
        self.to, self.number = to, 0
        self.out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, level, drawn, more=None):
        """`drawn` is [[(points, rgb from 0 to 1), ...] for each laser], the points from -1 to 1 across its field.
        `more` may set other channels of the same universe."""
        data = bytearray(512)
        for n in range(3):
            data[2 * n], data[2 * n + 1] = round(255 * max(0.0, min(1.0, level))), n + 1
        if more:
            more(data)
        self.out.sendto(sacn(1, self.number & 255, bytes(data)), (self.to, 5568))
        for n, strokes in enumerate(drawn):
            lines = [(p, [round(255 * max(0.0, min(1.0, float(v)))) for v in rgb]) for p, rgb in strokes]
            for packet in ponk(PONK_FIRST + n, f"Lux laser {n + 1}", self.number & 255, lines):
                self.out.sendto(packet, (self.to, 5583))
        self.number += 1

    def close(self):
        self.out.close()
