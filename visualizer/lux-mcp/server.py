# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2.4,<3"]
# ///
"""The Lux MCP server: Claude and you, making a show together in Blender and Beam.

    claude mcp add lux -- uv run D:/path/to/lux/visualizer/lux-mcp/server.py

Blender is where the show is made; the Lux plugin there listens on this PC. Beam is
where it is seen. Nothing here runs code it is sent, and nothing leaves this PC.
"""

import base64
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Any, Literal

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("LUX_ROOT", HERE.parents[1]))
PLUGIN = REPO / "visualizer" / "lux-blender"
BEAM = REPO / "inc" / "Beam"
PORT = int(os.environ.get("LUX_BLENDER_PORT", 9877))

_spec = importlib.util.spec_from_file_location("lux_beam", PLUGIN / "lux" / "beam.py")
beam = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(beam)

server = MCPServer("lux", instructions="""
Lux makes light shows for a wall of cubes lit by three projectors and four lasers. The show is made in Blender (with
the Lux plugin) and seen in Beam. A show is a list of clips timed in bars. Each clip has nodes: pictures go to the
projectors, laser light goes to the lasers, and numbers can drive any setting.

The user designs the show with you. They are looking at the same Blender window, and can change anything at any time.
- Work in small steps. After each one, look at the result yourself (look), then show it and ask what they think.
- For a choice that is a matter of taste, offer two or three real options with ask_user, which puts buttons in Blender,
  or ask in the chat. Leave the choice to them.
- Before you build on earlier work, call what_changed. Keep what the user changed by hand unless they ask otherwise.
- Say what you changed in a sentence, in the words the Lux tab uses. Every change is one undo step in Blender.
- Start from an effect or preset that is close. Write shader code only when none of them can do it, and as a new effect.
- Beam washes colours out and looks darker than Blender's view, so judge brightness in Beam.

Start with status. If Blender isn't connected, use open_blender. The prompts of this server are guided workflows.
""".strip())

READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
EDIT = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
REMOVE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)


def blender(command, timeout=120, /, **args):
    """Run one of the plugin's commands."""
    args = {k: v for k, v in args.items() if v is not None}
    try:
        with socket.create_connection(("127.0.0.1", PORT), 2) as s:
            s.settimeout(timeout)
            f = s.makefile("rwb")
            f.write(json.dumps({"do": command, "with": args}).encode() + b"\n")
            f.flush()
            line = f.readline()
    except TimeoutError:
        raise ToolError("Blender is busy and didn't answer. It may be rendering, or have a menu or file window open.") from None
    except OSError:
        raise ToolError("Blender isn't connected. Use open_blender, or ask the user to open Blender with the Lux plugin on.") from None
    if not line:
        raise ToolError("Blender closed the connection.")
    got = json.loads(line)
    if "error" in got:
        raise ToolError(got["error"])
    return got["ok"]


def in_beam(do, *args, **more):
    try:
        return do(*args, **more)
    except (beam.BeamError, OSError) as e:
        raise ToolError(str(e)) from None


# --- Starting ------------------------------------------------------------------------
@server.tool(annotations=READ)
def status() -> dict[str, Any]:
    """What is open: the show in Blender with its clips, and what Beam has loaded. Call this first."""
    try:
        show = blender("state", 20)
    except ToolError as e:
        show = {"connected": False, "why": str(e)}
    now = beam.state()
    return {"blender": show, "beam": {"open": bool(now), **(now or {})}}


@server.tool(annotations=EDIT)
def open_blender(file: str | None = None) -> str:
    """Open Blender with the Lux plugin on, and wait until it is connected. file: a .blend to open."""
    try:
        blender("state", 5)
        return "Blender is already connected."
    except ToolError:
        pass
    found = [os.environ.get("LUX_BLENDER"), shutil.which("blender"),
             *sorted(map(str, Path(os.environ.get("ProgramFiles", "C:/Program Files"), "Blender Foundation").glob("Blender */blender.exe")), reverse=True)]
    exe = next((p for p in found if p and Path(p).exists()), None)
    if not exe:
        raise ToolError("Blender isn't where Lux looked. Set LUX_BLENDER to blender.exe.")
    if file and not Path(file).exists():
        raise ToolError(f"There is no file at {file}")
    in_beam(beam.launch, [exe, *([file] if file else []), "--python", str(PLUGIN / "open.py")])
    until = time.time() + 45
    while time.time() < until:
        time.sleep(1)
        try:
            blender("state", 5)
            return "Blender is open and connected."
        except ToolError:
            pass
    raise ToolError("Blender opened but didn't connect in 45 seconds. Ask the user what it shows.")


@server.tool(annotations=EDIT)
def new_show(name: str, bpm: float, track: str | None = None, first_beat: float = 0) -> dict[str, Any]:
    """Make a new scene with the standard stage. first_beat: seconds into the track where bar 0 begins."""
    return blender("new_show", name=name, bpm=bpm, track=track, first_beat=first_beat)


@server.tool(annotations=REMOVE)
def load_show(name: str) -> dict[str, Any]:
    """Open a finished show (such as alma, nowhere or drive). It takes the place of the clips in the scene."""
    return blender("load", name=name)


@server.tool(annotations=EDIT)
def add_preset(name: str) -> dict[str, Any]:
    """Add a ready-made part to the end of the show. status lists the presets."""
    return blender("load", name=name, add=True)


@server.tool(annotations=EDIT)
def show_settings(name: str | None = None, bpm: float | None = None, first_beat: float | None = None, end: float | None = None, track: str | None = None,
                  noir: float | None = None, quiet: float | None = None, loud: float | None = None, dj_light: bool | None = None) -> dict[str, Any]:
    """Change the whole show. noir pulls every colour to cold white and deep red (0 to 1). quiet and loud are the decibels of the track that count as dark and as full brightness.
    dj_light: a work light on the DJ in Blender, to see them all the time while you work. Never in Beam or the videos."""
    return blender("show_settings", name=name, bpm=bpm, first_beat=first_beat, end=end, track=track, noir=noir, quiet=quiet, loud=loud, dj_light=dj_light)


@server.tool(annotations=EDIT)
def save(path: str | None = None) -> str:
    """Save the .blend. It never writes over a different file."""
    return blender("save_file", path=path)


@server.tool(annotations=EDIT)
def save_preset(name: str, about: str, clip: int | None = None, count: int = 1) -> str:
    """Keep clips, with their nodes, keyframes and laser paths, for other shows. clip counts from 1."""
    return blender("save_preset", name=name, about=about, clip=clip, count=count)


# --- Clips -------------------------------------------------------------------------------
@server.tool(annotations=READ)
def library(effect: str | None = None) -> dict[str, Any]:
    """Every effect, laser look and transition in a line each. With an effect's name: its settings, and its code."""
    return blender("effects", name=effect)


@server.tool(annotations=READ)
def get_clip(clip: int | None = None) -> dict[str, Any]:
    """Everything about one clip: settings, timing, nodes, links and keyframes. Without a number, the clip the user has chosen."""
    return blender("clip", clip=clip)


@server.tool(annotations=EDIT)
def add_clip(effect: str | None = None, bars: float = 4, before: int | None = None, name: str = "", settings: dict[str, Any] | None = None, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Add a clip, at the end or before a clip number. Leave effect out for a clip that only shows a video.
    options: lasers (a look or a list), laser_level, laser_colours, level, hue, tint, flash, fade_in, fade_out, dark_end, age (0 a new wall, 1 dust, or [from, to]), ripple and glitch (0 to 1.5: the track's thumps run through the cubes as waves, its clicks
    knock them apart for a blink; ripple_hits and glitch_hits are "auto", or steps like the kicks), kicks, snares, notes
    (16 steps a bar, "x..." ), breath ("track"), transition, transition_seconds, transition_colour, at (seconds), loop, and the DJ's: reveal, reveal_style, reveal_colour, dj.
    A DJ stands inside the big cube, hidden until small spotlights flash on. reveal: when, and for how many beats, like "6 2, -0.5 1": bar 6 of the clip for 2 beats, and half a bar
    before its end for 1. Keep reveals short and few: build-ups, drops, breaks. reveal_style: how the picture frames them (frame, burst, black, halo). dj: their moves, like "mix, -2 rise".
    library lists the styles and moves."""
    return blender("add_clip", effect=effect, bars=bars, before=before, name=name, settings=settings, **(options or {}))


@server.tool(annotations=EDIT)
def change_clip(clip: int | None = None, effect: str | None = None, settings: dict[str, Any] | None = None, node: str | None = None, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Change a clip. settings: the effect's own (see library), or those of another node if you name one.
    options: name, bars, pinned, at, transition, transition_seconds, transition_colour, own_transition_colour, kicks, snares, notes, breath_track, hue, tint,
    flash, follow (brightness follows the track), level, laser_from, laser_to, laser_one, laser_two, fade_in, fade_out, dark_end, loop, age_from, age_to, ripple, glitch, ripple_hits, glitch_hits,
    reveal, reveal_style, reveal_colour, dj (see add_clip)."""
    return blender("change_clip", clip=clip, effect=effect, settings=settings, node=node, **(options or {}))


@server.tool(annotations=EDIT)
def move_clip(clip: int, to: int) -> list[dict[str, Any]]:
    """Move a clip to another place in the list."""
    return blender("arrange", clip=clip, do="move", to=to)


@server.tool(annotations=EDIT)
def copy_clip(clip: int) -> list[dict[str, Any]]:
    """Copy a clip, with its nodes and keyframes. The copy comes right after it."""
    return blender("arrange", clip=clip, do="copy")


@server.tool(annotations=REMOVE)
def remove_clip(clip: int) -> list[dict[str, Any]]:
    """Take a clip out of the show. Undo in Blender brings it back."""
    return blender("arrange", clip=clip, do="remove")


@server.tool(annotations=EDIT)
def set_keyframes(setting: str, keys: list[list[Any]], clip: int | None = None, node: str | None = None, smooth: bool = True) -> dict[str, Any]:
    """Animate one setting with Blender keyframes, in place of any it has. keys: [[seconds from the clip's start, value], ...].
    setting: one of the effect's (or the named node's), or hue, tint, level, laser_from and so on."""
    return blender("keyframes", clip=clip, setting=setting, keys=keys, node=node, smooth=smooth)


@server.tool(annotations=EDIT)
def edit_nodes(clip: int | None = None, add: list[dict[str, Any]] | None = None, connect: list[list[str]] | None = None, disconnect: list[list[str]] | None = None, remove: list[str] | None = None) -> dict[str, Any]:
    """Change a clip's nodes. add: [{"kind": "Beat", "name": "beat", "values": {...}, ...fields}]. connect and disconnect: [[from node, output, to node, input], ...].
    Pictures: Effect (effect), Video (path, way), Blender scene. Change them: Mix pictures (mode "0"-"5": mix, add, screen, multiply, difference, cube by cube; values amount),
    Colour (tint; brightness, contrast, hue, saturation), Choose cubes (pick "0"-"5": random, rows, columns, chequer, big cube, rings; share, seed, rest; inputs Chosen, Others).
    Lasers: Laser look (look), Laser path (path = object name). Numbers: Beat (outputs Kick, Snare, Any hit, Note, Breath, Bass, Voice, Hits, Through clip, Bar),
    Wave (shape; bars, low, high, shift), Maths (op; first, second). Ends: Projectors, Lasers. A number can connect to any setting's input."""
    return blender("edit_nodes", clip=clip, add=add, connect=connect, disconnect=disconnect, remove=remove)


@server.tool(annotations=EDIT)
def add_video(path: str, clip: int | None = None, mapping: Literal["projector", "wall", "wrap", "big_cube", "each_cube", "three"] | None = None) -> dict[str, Any]:
    """Put a video on the projectors. Lux looks at it and picks the mapping, and says why. Give mapping only to overrule it.
    Then use look, and offer the user the other mappings if it could go either way."""
    return blender("add_video", 120, path=path, clip=clip, mapping=mapping)


@server.tool(annotations=EDIT)
def blender_scene(do: Literal["new", "open", "render", "progress"], clip: int | None = None, node: str | None = None) -> dict[str, Any]:
    """A layer the user builds in Blender itself: a scene with every cube as an object, seen by the three projectors. new makes it, open shows it to the user,
    render draws it in the background (minutes for a long clip), progress tells how far that is. Once rendered it plays like a video, and other nodes can mix it."""
    return blender("scene_layer", do=do, clip=clip, node=node)


@server.tool(annotations=READ)
def laser_geometry() -> dict[str, Any]:
    """Curves and meshes in the scene that a laser could follow, and the size of the wall, in the set's own units: 1 is 1.125 metres."""
    return blender("geometry")


@server.tool(annotations=EDIT)
def laser_path(points: list[list[float]] | None = None, object: str | None = None, clip: int | None = None, name: str = "Laser path", smooth: bool = False, closed: bool = False,
               colour: list[float] | None = None, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Give the lasers a line to follow. points: [[x, z], ...] on the wall (x from the middle, z up, in the units of laser_geometry) or [[x, y, z], ...] in the air. Or object: something already in
    the scene, such as a curve the user drew. options: motion (still, draw, chase, hits, notes), bars, length, level, start, end, laser ("auto" or "1"-"4"), air (true for a line off the cubes).
    The user can also draw one: Draw a path, in the Lux tab."""
    return blender("laser_path", points=points, object=object, clip=clip, name=name, smooth=smooth, closed=closed, colour=colour, **(options or {}))


@server.tool(annotations=EDIT)
def new_effect(name: str, copy_of: str, picture_glsl: str | None = None, effect_py: str | None = None) -> str:
    """Make a new effect from a copy of another, with changed code. Read the original with library first. effect.py runs as Python in Blender, so show the user what it does."""
    return blender("effect_code", name=name, copy_of=copy_of, picture=picture_glsl, settings=effect_py)


@server.tool(annotations=REMOVE)
def change_effect(name: str, picture_glsl: str | None = None, effect_py: str | None = None) -> str:
    """Change an effect's code. Every show that uses it changes, so only do this to an effect you made in this session, or when the user asks for it. If the code fails, the old code stays."""
    return blender("effect_code", name=name, picture=picture_glsl, settings=effect_py)


# --- Looking --------------------------------------------------------------------------------
@server.tool(annotations=READ, structured_output=False)
def look(times: list[float] | None = None, view: Literal["Front", "Audience", "Close", "front", "left", "right"] = "Front") -> list[Image]:
    """Pictures from Blender at these seconds of the show (up to 6), or at the playhead. Front, Audience and Close are cameras; front, left and right are what each projector plays."""
    return [Image(data=base64.b64decode(p), format="png") for p in blender("look", times=(times or [None])[:6] if times else None, view=view)]


@server.tool(annotations=EDIT)
def go_to(seconds: float | None = None, clip: int | None = None, play: bool | None = None) -> float:
    """Move Blender's playhead, to a time or to the start of a clip, so the user sees it. play starts or stops playback with the music."""
    at = blender("go", time=seconds, clip=clip)
    if play is not None:
        blender("play", on=play)
    return at


@server.tool(annotations=READ)
def what_changed() -> dict[str, Any]:
    """What the user has changed by hand since your last change, and what they have selected."""
    return blender("user_changes")


# --- Working together ---------------------------------------------------------------------------
@server.tool(annotations=EDIT)
def ask_user(question: str, choices: list[str], details: str = "", steps: list[dict[str, str]] | None = None, wait: int = 50) -> dict[str, Any]:
    """Ask in Blender's Lux tab, with a button for each choice and room for a note, and wait up to `wait` seconds. steps shows where you are: [{"text": "Pick a mood", "state": "done"|"now"|"todo"}].
    If there is no answer yet, ask in the chat too, or call get_answer later. Choices should be short and real, such as "Slower" and "Keep it"."""
    blender("guide", title=question, text=details, choices=choices, steps=steps or [])
    return get_answer(wait)


@server.tool(annotations=READ)
def get_answer(wait: int = 50) -> dict[str, Any]:
    """Wait for the answer to your last ask_user."""
    until = time.time() + min(max(wait, 0), 240)
    while True:
        got = blender("answer")
        if got or time.time() > until:
            return got or {"choice": None, "note": "No answer yet."}
        time.sleep(0.5)


@server.tool(annotations=EDIT)
def show_step(title: str, details: str = "", steps: list[dict[str, str]] | None = None) -> str:
    """Tell the user in the Lux tab what is happening, or what to do by hand, without a question. An empty title clears it."""
    blender("guide", title=title, text=details, steps=steps or [])
    return "Shown."


# --- Beam ------------------------------------------------------------------------------------------
@server.tool(annotations=EDIT)
def beam_live(on: bool = True) -> str:
    """Open the stage in Beam and have it follow Blender live, as the user edits and plays. Beam has to be closed first if it has another show open."""
    got = blender("live", 60, on=on)
    if not on:
        return "Blender has stopped sending to Beam."
    in_beam(beam.start, BEAM, got["file"])
    in_beam(beam.bind)
    in_beam(beam.house, False)
    in_beam(beam.camera, "front")
    return "Beam is open and follows Blender."


@server.tool(annotations=READ, structured_output=False)
def beam_look(camera: Literal["front", "audience", "close", "dj"] | None = None) -> Image:
    """A picture of Beam's window, after moving to a camera if you name one."""
    if camera:
        in_beam(beam.camera, camera)
        time.sleep(1)
    return Image(data=in_beam(beam.screenshot), format="png")


@server.tool(annotations=EDIT)
def beam_view(camera: Literal["front", "audience", "close", "dj"] | None = None, position: list[float] | None = None, target: list[float] | None = None, fov: float = 40, house_lights: bool | None = None) -> str:
    """Move Beam's camera, or switch its house lights. Positions are metres on the stage: x right, y towards the back, z up."""
    if camera or position:
        in_beam(beam.camera, camera, position, target or [0, 0, 2.2], fov)
    if house_lights is not None:
        in_beam(beam.house, house_lights)
    return "Done."


@server.tool(annotations=EDIT)
def build_show() -> str:
    """Draw the whole show at full size and pack it for Beam. It takes minutes, and Blender can't be edited well meanwhile, so ask the user first. Follow it with build_progress."""
    return f"Building into {blender('build')}"


@server.tool(annotations=READ)
def build_progress() -> dict[str, Any]:
    """How far the build is, and where the finished show is."""
    return blender("building")


@server.tool(annotations=EDIT)
def stop_build() -> dict[str, Any]:
    """Stop the build."""
    return blender("stop_building")


_player: list[subprocess.Popen] = []


@server.tool(annotations=EDIT)
def play_in_beam(muted: bool = False) -> str:
    """Open the finished show in Beam and play it with its music. Build it first."""
    made = blender("building")["result"]
    if not made:
        raise ToolError("Build the show first.")
    blender("live", on=False)
    stop_playing()
    in_beam(beam.start, BEAM, made["beam"])
    in_beam(beam.house, False)
    _player.append(subprocess.Popen([*in_beam(beam.python), str(REPO / "visualizer/cube-wall/play.py"), made["show"], "--now", *(["--mute"] if muted else [])],
                                    cwd=REPO / "visualizer/cube-wall", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    return "Playing."


@server.tool(annotations=EDIT)
def stop_playing() -> str:
    """Stop a show started with play_in_beam."""
    while _player:
        p = _player.pop()
        if p.poll() is None:
            p.terminate()
    return "Stopped."


# --- Guided workflows ---------------------------------------------------------------------------------
@server.prompt(title="Design a show with me")
def design_show(track: str = "", mood: str = "") -> str:
    """From a track to a finished show, one decision at a time."""
    return f"""Let's design a light show together in Lux. Track: {track or "ask me"}. Mood: {mood or "ask me"}.

Lead me through these steps, one at a time. Show them with ask_user's steps, and don't go on until I have answered.
1. Stage and music. status, open_blender if needed, then new_show. Ask for the BPM and first beat if you can't tell.
2. Shape. Ask me about the parts of the track (when does it build, drop, rest?). Suggest a list of parts with bars.
3. Palette and mood. Offer two or three directions, each with a real clip I can see in Blender (go_to), and let me pick.
4. First pass. Add clips for one part only. look at it, tell me what you see, and ask what to keep.
5. My turn. Suggest one thing I could do by hand: draw a laser path, move a slider, set a keyframe. Then what_changed, and build on it.
6. The rest, a part at a time, with a check after each.
7. Beam. beam_live, watch the big moments together, and fix the brightness.
8. When I say so, build_show, then play_in_beam."""


@server.prompt(title="Map my video")
def map_video(path: str = "") -> str:
    """Put a video on the cubes, and choose how together."""
    return f"""Put this video on the projectors in Lux: {path or "ask me for the file"}.
1. status, and ask which clip it belongs to, or add one without an effect.
2. add_video and let Lux choose. look from Front and Audience. Tell me what it chose and why.
3. Show me the one or two other mappings that could suit it, and ask_user which I like.
4. Offer ways to make it part of the show: tint it to the show's colours, mix it cube by cube with an effect, drive its brightness from the kick, add lasers that follow its shape.
5. Check it in Beam with beam_live and beam_look."""


@server.prompt(title="Draw with the lasers")
def draw_lasers(idea: str = "") -> str:
    """Draw a path, or find one in the scene, and bring it to life."""
    return f"""Help me make a laser drawing in Lux. Idea: {idea or "ask me"}.
1. status and get_clip for the clip I have chosen.
2. Ask whether I want to draw it myself (show_step: press Draw a path in the Lux tab, draw on the cubes, press Finish), use something in the scene (laser_geometry), or have you suggest one.
3. After I draw, call what_changed to find my path. Suggest a motion: draw on, chase, flash on hits. Let me see two of them.
4. Tune colour, speed and level with me. Then look from Front and Audience, and in Beam."""


@server.prompt(title="Make a new effect")
def make_effect(idea: str = "") -> str:
    """Change an existing effect into one of your own."""
    return f"""Let's make a new projector effect in Lux. Idea: {idea or "ask me"}.
1. Look through library for the two or three closest effects, and show me each on a clip.
2. Try to get there with settings, keyframes and nodes first. Say what still doesn't fit.
3. If it needs code, read the closest effect's, explain the change in plain words, then new_effect under a new name.
4. look at several moments, on a hit and between hits. Ask me what to push further, and repeat.
5. save_preset when I am happy with it."""


@server.prompt(title="Review the show")
def review_show() -> str:
    """Go through the show in Beam and improve it together."""
    return """Review my Lux show with me.
1. status, then beam_live. For each clip, go_to its middle and take beam_look and look.
2. Give me a short list: what works, what is too dark or washed out, which neighbours look too alike, where a change misses the beat.
3. Take the most important one first. Suggest a fix, make it, show before and after, and ask me to keep it or undo it. Then the next one."""


if __name__ == "__main__":
    server.run()
