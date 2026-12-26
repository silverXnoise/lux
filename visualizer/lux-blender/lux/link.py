"""Lets the Lux MCP server work in this Blender.

It listens on this PC only, and takes a fixed list of commands: it never runs code
that it is sent. One JSON object a line, in and out. Commands run between Blender's
own events, so the user can keep working, and each one is a single undo step.
"""

import json
import os
import queue
import socket
import threading
import time
from pathlib import Path

import bpy

PORT = int(os.environ.get("LUX_BLENDER_PORT", 9877))


class Server:
    def __init__(self):
        self.on, self.socket, self.todo = False, None, queue.Queue()

    def start(self):
        if self.on or bpy.app.background:
            return
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind(("127.0.0.1", PORT))
        except OSError:
            s.close()
            print(f"Lux: port {PORT} is in use, so Claude can't connect to this Blender")
            return
        s.listen(4)
        self.socket, self.on = s, True
        threading.Thread(target=self.accept, daemon=True).start()
        bpy.app.timers.register(self.work, persistent=True)

    def stop(self):
        if self.on:
            self.on = False
            self.socket.close()

    def accept(self):
        while self.on:
            try:
                c, _ = self.socket.accept()
            except OSError:
                return
            threading.Thread(target=self.listen, args=(c,), daemon=True).start()

    def listen(self, c):
        with c, c.makefile("rwb") as f:
            for line in f:
                try:
                    ask = json.loads(line)
                    name, args = ask["do"], ask.get("with", {})
                    assert isinstance(name, str) and isinstance(args, dict)
                except (ValueError, KeyError, TypeError, AssertionError):
                    return  # a web page or something else that isn't the MCP server
                reply = queue.Queue()
                self.todo.put((name, args, reply))
                try:
                    f.write(json.dumps(reply.get(timeout=300)).encode() + b"\n")
                    f.flush()
                except (OSError, queue.Empty):
                    return

    def work(self):
        if not self.on:
            return None
        try:
            while True:
                name, args, reply = self.todo.get_nowait()
                reply.put(run(name, args))
        except queue.Empty:
            pass
        return 0.05


def run(name, args):
    from . import commands
    do = commands.ALL.get(name)
    if not do:
        return {"error": f"Lux in Blender has no command called {name}. The plugin may be older than the MCP server."}
    try:
        got = do(**args)
        if name in commands.CHANGES:
            bpy.context.view_layer.update()
            bpy.ops.ed.undo_push(message=f"Claude: {name.replace('_', ' ')}")
            commands.remember()
        return {"ok": got}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e) or type(e).__name__}


server = Server()
_answers = []


def answer(scene, choice):
    _answers.append({"choice": choice, "note": scene.lux.guide_note})
    scene.lux.guide_note = ""
    scene.lux.guide_choices = "[]"
    scene.lux.guide_text = f"You chose: {choice}. Claude has your answer."


def take_answer():
    return _answers.pop(0) if _answers else None


def register():
    bpy.app.timers.register(lambda: server.start(), first_interval=0.2)


def unregister():
    server.stop()
