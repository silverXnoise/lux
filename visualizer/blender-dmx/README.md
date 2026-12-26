# Blender DMX test stage

The [grandMA3 test stage](../grandma3/README.md) as a Blender file, using the
[Blender DMX](https://github.com/silverXnoise/blender-dmx) add-on. It gives the
best still pictures of the visualizers here, and the slowest live view.

![Six looks rendered in Blender](preview.jpg)

## Build

Needs Blender 5.1 and the add-on from the `lux-fixes` branch of the fork
(version 2.3.2). Version 2.0.14 hasn't been tried with this stage.

```
pip install -r ../grandma3/requirements.txt
python ../grandma3/build.py --content
blender -b --python build_stage.py              # dist/lux-stage.blend
```

It imports the same MVR file grandMA3 loads, then adds what MVR can't carry:
haze, video on the cube set and LED wall, glowing laser beams, cameras and
network input.

## Pictures of the looks

No network needed. Looks are 1 to 6, cameras are Front, Audience, Close, Above.

```
blender -b dist/lux-stage.blend -y --python render_looks.py -- renders 2:Audience 4:Close
```

## Live from Lux

1. Open `dist/lux-stage.blend` and allow its scripts to run. It listens for sACN.
2. `python ../console/lux_console.py --sacn 127.0.0.1` ([what this is](../console/README.md))
3. `cargo run --release -p lux -- run examples/ma3-stage-demo.lux.yaml`

Expect about 7 frames a second on an RTX 3060. Every LED pixel is its own
material, so a change of colour takes the add-on about 0.2 s, and Blender about
as long again. It is good for checking a look, not timing.

## What it can't do

- **Laser point streams.** Lasers take DMX patterns, as in grandMA3. Lux's own
  laser output has nowhere to go.
- **Send DMX to lights.** The add-on only receives.
- **Throw video from a projector in the live view.** The picture on the cubes is
  painted on and brightened by the projector's DMX channels, so it casts no
  shadows and doesn't follow the projector.

## Good to know

- Art-Net universe numbers start one higher in the add-on: use
  `--artnet 127.0.0.1 --artnet-first 1` with the console.
- Leave the add-on's own OSC server off. It takes port 8000, like the console.
- When importing an MVR by hand, untick focus points, or fixtures without pan and
  tilt come in twisted.
- The fork fixes two bugs this stage hit: gobo wheels with no open slot were one
  image off, and a fixture ending on channel 512 stayed dark.
