# Phosphor demo

[Phosphor](https://github.com/silverXnoise/phosphor) is a VJ and projection
mapping app, not a stage visualizer. It has no lights, beams or haze, so this
demo covers only the parts of the [grandMA3 test stage](../grandma3/README.md)
it can do, and those it does well:

![Stage preview, projector output, laser panel, and Phosphor playing into Beam](preview.jpg)

| Part | In Phosphor |
|---|---|
| Cube set | The 3D model, seen from the projector's own position, with glowing edges. The "Projector" output is ready to send to a real one. |
| LED wall | Its own output |
| LED panels | 16 pixel maps, sent as sACN on universes 2 to 9, the same patch as the other apps |
| Laser | The cube outlines and a set of shapes, drawn as points and sent to a laser controller |
| Stage preview | A simple 3D view of the set, wall and panels |

## Build

```
pip install -r ../grandma3/requirements.txt
python ../grandma3/build.py --content
python build_show.py                  # dist/lux-stage.phosphor
```

## Run

1. Install Phosphor from its [releases page](https://github.com/gworkshopapps/phosphor/releases).
   Building it on Windows also needs LLVM and the FFmpeg 9 development files.
2. Close grandMA3 and the stand-in console: Phosphor listens on port 8000 too.
3. Open `dist/lux-stage.phosphor`.
4. `cargo run --release -p lux -- run visualizer/phosphor/stage-demo.lux.yaml`

Lux drives it directly. Every control has an OSC address such as
`/phosphor/layer/2/opacity`, and values run from 0 to 1.

## With Beam

Phosphor's LED pixels and laser can play on the [Beam stage](../beam/README.md).
Open the stage in Beam first, then build the project with Beam as its laser:

```
python build_show.py --laser etherdream:02:be:a1:00:1b:01
```

Open it, and press **Arm lasers** in the Lasers panel. Phosphor always starts with
lasers off, and no OSC address arms them. The id is Beam's pretend controller. For
a real projector, read Phosphor's safety notes first.

## Good to know

- One laser at 30,000 points a second can't trace all 61 cubes at Phosphor's 50
  frames a second. It leaves out 29 short lines and says so. A real set would
  need more than one laser, or fewer cubes.
- The glowing edges also show through cubes that are in front of them.
- Tested with a build of 0.5.89 made against an older FFmpeg (4.2), with three
  small changes that aren't in the fork. The released app hasn't been tried.
