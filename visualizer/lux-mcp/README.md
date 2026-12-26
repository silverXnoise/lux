# Lux MCP

Lets Claude work on a light show with you, in [Blender](../lux-blender/README.md) and
Beam. You both work in the same Blender window: Claude sees what you change by hand,
shows you what it made, and asks you to choose with buttons in the Lux tab.

## Set it up

You need [uv](https://docs.astral.sh/uv/) and the Lux plugin's
[requirements](../lux-blender/README.md#install).

**In the Claude desktop app**, save this as `.mcp.json` in the top folder of this
repository, then start a new Code session there and allow the `lux` server:

```json
{
  "mcpServers": {
    "lux": { "command": "uv", "args": ["run", "visualizer/lux-mcp/server.py"] }
  }
}
```

**With the `claude` command**, run this from the top folder instead:

```powershell
claude mcp add --scope user lux -- uv run "$PWD\visualizer\lux-mcp\server.py"
```

Then ask Claude to open Blender. Another MCP client can use the same `uv run` command.

## Guided workflows

In Claude Code, type `/` and the name, or just ask for it.

| Workflow | What you do together |
|---|---|
| `design_show` | From a track to a finished show, one decision at a time |
| `map_video` | Put your video on the cubes, and compare ways to map it |
| `draw_lasers` | Draw a path, or take one from the scene, and bring it to life |
| `make_effect` | Turn an existing effect into your own |
| `review_show` | Go through the show in Beam and fix the weakest parts |

## What Claude can do

- **Blender**: open it, load shows and presets, change clips, nodes and keyframes, map
  videos, make laser paths, save new effects, and take pictures.
- **Beam**: open it, follow Blender live, move the camera, take pictures, and build and
  play the finished show.
- **With you**: ask a question with buttons, show the steps, and see what you changed.

Each change is one undo step in Blender. Blender and Beam stay open when Claude closes.

## Settings

| Variable | For |
|---|---|
| `LUX_BLENDER` | The path of `blender.exe`, if Lux doesn't find it |
| `LUX_BLENDER_PORT` | Another port than 9877. Blender needs the same one. |
| `LUX_ROOT` | This repository, if the server is run from somewhere else |
