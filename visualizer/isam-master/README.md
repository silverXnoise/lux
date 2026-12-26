# ISAM-style show: master copy

**Keep this folder as it is.** It is the approved version of [`isam/`](../isam/README.md),
saved on 25 December 2026. New shows build on it, and [`alma/`](../alma/README.md)
reads its set, lasers and scenes from here. To start something new, copy it.

A wall of white cubes, mapped video that turns them into something else, and four
lasers that trace their edges. It follows Amon Tobin's ISAM tour, using these two
recordings: [Mutek premiere](https://www.youtube.com/watch?v=WWai4UZ0OqI) and
[Sónar 2012](https://www.youtube.com/watch?v=GH0tvBh84Lg).

**Beam plays it, Lux cues it, Blender is where new content gets designed.** All
three build the set from [`stage.py`](stage.py), so they always match.

![All eight scenes in Beam](preview.jpg)

## Play it

Needs Python with numpy, ffmpeg, and Beam from `inc/Beam` (`npm install` there
once). Run these in this folder:

1. `python content.py` renders the videos into `dist/content`, about two minutes
   with an NVIDIA card. Add `--cpu` without one.
2. `python build_beam.py` writes `dist/isam.beam`. Open it in Beam.
3. In Beam's preferences, turn the house lights off, set their "down" level to
   about 3 and set haze to about 6. Beam keeps these itself, not in the file. With
   more room light the cubes look grey instead of black between pictures.
4. `python player.py` and leave it running.
5. `lux run show.lux.yaml`

The show is 68 bars at 120 BPM, 2 minutes 16 seconds, and then repeats.

| # | Scene | Picture | Lasers |
|---|---|---|---|
| 1 | Assemble | Loose cubes tumble in and lock into the wall | Outline cubes in flight |
| 2 | Shadows | Hard moving shadows, a flame in the big cube | Outline cubes in turn |
| 3 | Smoke | Blue and cyan smoke | Trace the wall's outline |
| 4 | Fire | Cream, pink and red fire | Slice across the wall |
| 5 | Machine | Tracks, bars and scan lines | Plot edges bit by bit |
| 6 | Windows | Amber windows | Blink cube faces |
| 7 | Circuit | Green columns, moss, dot grids | Slice across the wall |
| 8 | Stars | Stars and a constellation net | Join up points |

Every fourth bar the picture drops back and the lasers carry the cubes.

## Design your own in Blender

`blender -b --factory-startup --python build_blender.py` writes
`dist/isam-stage.blend`, for Blender 5.1. **Running it again overwrites that file, so save
your work under another name in the same folder.** Allow scripts when Blender
asks, then press N in the 3D view and open the **Lux** tab.

1. **Author** scene: every cube is an object of its own, seen by a camera that sits
   where the projector is. Move, hide or relight cubes, or add anything else. A
   simple wave is there to start from. Set a name and press **Render content**.
   240 frames take about a minute.
2. **Preview** scene: pick any video, yours included, to see it projected on the
   real set with the lasers. Switch between the Front, Audience and Close cameras.
3. **Build for Beam** adds your videos to `dist/isam.beam`. Reopen it in Beam.

Your clips go in `custom/`. In name order they are scenes 9, 10 and so on, cued
like the others: `{ set: /osc/out/player/isam/scene, value: "9" }`. Any 16:9 .mp4
from another program works too, if it is drawn from the projector's view. They
play on the front projector only, and Git ignores them.

## Control

`player.py` listens for OSC on port 8010. It sends Beam the projector levels and
video choice as sACN (universe 1), and the laser drawings as Ponk.

| Address | Value |
|---|---|
| `/isam/scene` | 1 to 8, then your own. Starts from the beginning. |
| `/isam/projector` | 0 to 1 |
| `/isam/laser` | 0 to 1 |
| `/isam/look` | 0 follow the scene, 1 Fly, 2 Turn, 3 Contour, 4 Slice, 5 Trace, 6 Blink, 7 Web |

If laser outlines run ahead of or behind the cubes in the video, change `--delay`.
The default was measured on an RTX 3060.

Lux's own sACN output (PR 69) can drive the projectors instead: start the player
with `--no-dmx`. Channels 1, 3 and 5 are the front, left and right levels, and 2, 4
and 6 choose the video: the scene number, plus 8, plus 16.

## Not like the real thing

- How far each cube sticks out is a guess: the videos don't show it clearly.
- The big cube is solid, with no performer inside.
- Laser drawings are worked out by the player, not by Lux.
- The scenes are new drawings in the style of the show, not its actual content.
- There is no music, and scene order and lengths are ours.
