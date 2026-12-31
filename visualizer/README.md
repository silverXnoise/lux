# Visualizers for Lux

The same virtual stage in four apps, so Lux shows can be built and checked
without the real rig. The stage, patch, looks and videos all come from
[`grandma3/`](grandma3/README.md), and one Lux show can drive the first three.

**We use Beam to play shows and Blender to design content for them.**

| Folder | What it is |
|---|---|
| [`isam/`](isam/README.md) | Mapped cubes, lasers and video after Amon Tobin's ISAM, with the Blender stage |
| [`isam-master/`](isam-master/README.md) | The approved copy of that show. Copy it to start a new one, and don't edit it. |
| [`alma/`](alma/README.md) | The same elements, in time with a music track |
| [`cube-wall/`](cube-wall/README.md) | Every effect from these shows as a template, and the shows for the numbered tracks and `broke.mp3`, and a set that plays the numbered ones in order. Start new shows for this set here. |
| [`lux-blender/`](lux-blender/README.md) | A Blender plugin for making cube wall shows: presets, keyframes, nodes, video mapping and drawn laser paths |
| [`lux-mcp/`](lux-mcp/README.md) | Lets Claude make a show with you, in Blender and Beam |

## Play a show in Beam

In PowerShell, from the top folder of this repository. The example is `drive`; for
another show, such as `nowhere`, change the name everywhere.

**The first time**, install what the [master show](isam-master/README.md#play-it) needs
and put the track, `04 - drive away, just keep going.mp3`, in `visualizer/`. Then build the show:

```powershell
cd visualizer\cube-wall
python build.py shows/drive.toml
cd ..\..
```

1. Close Beam if it's running, then open it with the show:

   ```powershell
   powershell -ExecutionPolicy Bypass -File inc\Beam\tools\dev\launch.ps1 -Foreground -Show "$PWD\visualizer\cube-wall\dist\drive\drive.beam"
   ```

2. In Beam, open Edit → Preferences. Turn the house lights off, set their "down" level
   to about 3, and set haze to about 6. Beam remembers these, so do this once.
3. Play it, with the music:

   ```powershell
   cd visualizer\cube-wall
   python play.py shows/drive.toml --now
   ```

To start it from Lux instead, leave out `--now`, then run
`lux run dist/drive/show.lux.yaml` in a second window, in `visualizer\cube-wall`.

If Beam doesn't open, the reason is in `inc\Beam\tools\dev\out\app.log`. To make or
change a show, see [`cube-wall/`](cube-wall/README.md#make-a-show).

## Why Beam and Blender

The rest of this page is the comparison that led there.

![The ISAM-style show in Beam](isam/preview.jpg)

**Why Beam.** It looks far better than grandMA3, runs live, and is the only one
that draws lasers point by point, including Lux's own laser output. Use Blender
DMX when you want a polished still. Phosphor isn't a stage visualizer, but it is
a good source of video, mapping and laser drawings to run beside Lux.

![Beam, driven by Lux](beam/preview.jpg)

## Compared

| | grandMA3 | [Beam](beam/README.md) | [Blender DMX](blender-dmx/README.md) | [Phosphor](phosphor/README.md) |
|---|---|---|---|---|
| Kind of app | Lighting console with a 3D view | Stage visualizer | Add-on for Blender | VJ and mapping app |
| Stage rebuilt here | The original | All but one fill light | All of it | Cube set, LED wall, LED panels, one laser |
| Lights, beams, haze | Yes, rough | Yes, good | Yes, best in stills | None |
| Live speed on this PC (RTX 3060) | Not measured | 34 to 64 frames a second | About 7 | 60 |
| Lasers | DMX patterns only | Real point streams | DMX patterns only | Draws them and sends points out |
| Lux's own laser output | No | Yes, as an Ether Dream or IDN | No | No |
| Video on the cubes | Painted on | Real projector light, with shadows | Painted on | Mapped, ready for a real projector |
| Live video in | NDI | NDI | Not tried | NDI, Spout, cameras |
| How Lux drives it | OSC, directly | DMX, through the [stand-in console](console/README.md) | DMX, through the stand-in console | OSC, directly |
| Building the stage | MVR import, then video by hand | No MVR import: placed by hand or by our script | MVR import, then Blender | Models and slices by hand or by our script |
| Hardware output | DMX, needs MA hardware | Art-Net or sACN, from values set by hand only | None | Art-Net, sACN, USB DMX, and Ether Dream, Helios, LaserCube and IDN lasers |
| Cost | Free onPC | Free, open source | Free, open source | Free, open source |

## Hurdles

**All of them**
- Beam and Blender DMX get their levels from the stand-in console here, because Lux
  couldn't send network DMX when these demos were made. PR 69 adds Art-Net and
  sACN output to Lux, and its sACN has been tried with Beam and works.

**Beam**
- It is alpha software (0.1.0-alpha.29), so expect changes and rough edges.
- Fixtures from GDTF files with many separate light sources are very slow. The
  LED panels, cube edges and strobes brought it under 1 frame a second until they
  were swapped for Beam's own kinds.
- It doesn't read MVR files. `build_stage.py` works around that.
- Lux couldn't connect its laser output until a small fix, which is on the
  `lux-fixes` branch of the fork.

**Blender DMX**
- Too slow live for judging timing or strobes, and that comes from how the add-on
  handles LED pixels, not from the PC.
- No laser point streams, and no output to real lights.

**Phosphor**
- No lights, beams, haze or 3D room, so it can't replace grandMA3's visualizer.
- Lasers have to be armed by hand in its window each time. No OSC address does it.
- It uses port 8000 for OSC, the same as grandMA3 and the stand-in console, so run
  one of them at a time or change the port.

**grandMA3**, for reference
- It can't draw point-by-point lasers, and projected light and lasers vanish on
  dark video. See [what it can't show](grandma3/README.md#what-grandma3-cant-show).

## What was checked

All on one Windows 11 PC with an RTX 3060, with Lux running a demo show live. Beam
0.1.0-alpha.29, Blender 5.1.2 with the add-on's 2.3.2, Phosphor 0.5.89. Nothing was
sent to real lights or lasers. The grandMA3 column comes from its README and
earlier tests, not from a new run.
