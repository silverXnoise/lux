# grandMA3 test stage

A virtual stage for seeing what Lux sends. It is modelled on Amon Tobin's ISAM
show: a wall of cubes that takes projection mapping, with an LED wall, LED
panels and RGB lasers added so vector shapes and video can be combined.

Needs grandMA3 onPC **2.4 or newer** (2.4 added video on 3D surfaces).

> The stage, plugin and OSC control work in grandMA3 onPC 2.5.1. The cube edges,
> laser fans and lighter cubes are newer. Steve loaded them on 2026-12-24 and thinks
> they work, but they haven't been checked one by one:
> see [Known problems](#known-problems).

![Approximate preview of four looks](preview.jpg)

This picture is a mock-up drawn from the stage file, not grandMA3. Haze is on and
the room is dark. The first look has no video; the other three do. The LED panels
show moving patterns here, which the looks don't do.

## What's on it

| Part | Fixture IDs | Notes |
|---|---|---|
| Cube set | 902-905 | 25 ft wide wall of 16, 32 and 48 inch cubes with a booth. One 16:9 image is mapped across all of it from a front-of-house projector. |
| LED wall | 906 | 12 x 6.5 m video surface behind the set |
| LED panels | 501-516 | Two 2 x 4 m walls beside the set, 8 x 8 RGB pixels per panel over DMX |
| Cube edges | 801-861 | A lit RGB line around the front of every cube, 4 channels each, on universe 10. They shine by themselves, so they need no video or projector |
| RGB galvo lasers | 401-402 | 401 traces the edges of the set, 402 throws shapes on it |
| RGB laser fans | 403-408 | Eight solid beams each, for the air: four over the set, two from the floor |
| Projector lights | 601-602 | Light the cube set, so they set how bright the mapped image looks |
| Spots and washes | 101-112, 201-208 | RGB moving heads; the spots carry vector gobos |
| Strobes | 301-304 | One in the booth, three downstage |
| Booth backlight | 701 | One RGB panel behind the performer |

DMX starts at 1.001 and the LED pixels and cube edges have universes to themselves. Everything
is generated from [`luxstage/layout.py`](luxstage/layout.py), so change the
stage there and rebuild.

## Build

```
cd visualizer/grandma3
pip install -r requirements.txt
python build.py --content
```

`--content` needs ffmpeg and renders the two video loops. Leave it out to build
only the stage. The result is `dist/gma3_library`, laid out like grandMA3's own
library folder.

## Load it in grandMA3

1. Start grandMA3 onPC once, then close it. Copy the contents of
   `dist/gma3_library` into `C:\ProgramData\MALightingTechnology\gma3_library`.
2. Start grandMA3 and make a new, empty show.
3. **Menu > Show Creator > Partial Show Read > MVR > User**, pick
   `lux-stage.mvr` and also tick **Scene Objects**. Without it you get lights
   and no stage. Then **Select**, **Use MVR Only** and **Finish**.
4. In the command line:
   ```
   Import Plugin Library "LuxStage.xml" At Plugin 1
   Plugin "LuxStage"
   ```
   This makes the groups, level faders and looks, and opens OSC input on port
   8000. It stops without changing anything if those slots are in use.
   Every level fader is left at 0, because a level only starts when its fader
   rises from 0. If one is up but dark, pull it to 0 and raise it again.

   To update an older version of the stage, start again from a new, empty show.
   Importing over the old one hasn't been tried.
5. Open a **3D** window. Turn **haze** on in its render quality to see beams in
   the air. Raise fader 209 for the cube edges and 201 to light the set. Keep the
   strobes (207) at 0 unless you want them: they wash out the lasers.
6. Save the show.

The cubes and LED wall show numbered alignment charts at this point.

### Put video on the surfaces

grandMA3 may first ask you to accept its third-party licence (Settings > Software
Update > EULA). Then close the Patch menu and run:

```
Plugin "LuxStage" "video"
```

It imports the two loops, makes an appearance for each and sets them as the
**Material Overwrite** of the cube set and the LED wall. It finds those by name,
because grandMA3 may import them without an ID. Each step is printed in the
command line history. **It hasn't been run in grandMA3 yet**, and the manual gives
no command for importing videos, so that step copies the one for images.

If the import step fails, edit two empty slots in the **Videos** pool, tap
**Import**, pick the `.webm` files, and run the command again.

Then darken the room: tap the MA logo at the top left of the 3D window and lower
**Ambient** on the **Rendering** tab. The cubes and LED wall are ordinary surfaces,
so they darken with it. Leave enough to see the video.

For live video, add an NDI source to the Videos pool and use that instead. A
feed for the cube set should be 16:9. `lux-projection-chart.png` shows where
each part of the picture lands.

## Drive it from Lux

```
cargo run --release -p lux -- run examples/ma3-stage-demo.lux.yaml   # no controller
cargo run --release -p lux -- run examples/ma3-stage.lux.yaml        # Push 2
```

| OSC address | What it does |
|---|---|
| `/Page1/Fader201` ... `209` (0-255) | Level of projection, LED, FOH lasers, air lasers, spots, washes, strobes, booth, cube edges |
| `/Page1/Key301` ... `306` (1, then 0) | Look: outline, nebula, ember, vector, machine, redline |

Faders 201-206 and 209 need to be up before a look is visible: looks set colour, shape
and position, and faders set level. The demo show raises them for you.

Port 8000 answers on every network interface, not only this PC. The plugin
leaves **Receive Command** off, so the port can move playback but can't run
grandMA3 commands. `Plugin "LuxStage" "check"` reports anything missing.

## What grandMA3 can't show

- **Point-by-point laser output.** Galvo data (ILDA, Ether Dream) can't travel
  over DMX. The virtual lasers use DMX pattern mode instead: 16 shapes with
  size, position, rotation and colour.
- **Laser lines on black.** Light multiplies with the picture on the cubes, so
  lines vanish where that picture is black. The chart and the projection loop
  stay above black for this reason. Do the same with your own video.
- **Real projector light.** The mapped image is a texture baked for one
  projector position. It won't cast shadows or move if you move the projector.
- **Laser safety.** Laser positions and audience beams here are for looks only.
  They are not a safe plan for real lasers.
- **Free DMX output.** Without MA hardware, onPC doesn't send DMX from patched
  universes. The 3D view doesn't depend on that output.

## Known problems

- Front laser shapes didn't show on the cubes in grandMA3, because the first chart
  was nearly black. The chart is now mid grey and the lasers are brighter, but
  the result hasn't been checked there.
- Which way up and round laser shapes land hasn't been checked. If the outline
  misses the cubes, adjust the `Zoom` or `Gobo1Pos` of fixture 401.
- The video command hasn't been tried in grandMA3.
