# Beam test stage

The [grandMA3 test stage](../grandma3/README.md) rebuilt for
[Beam](https://github.com/silverXnoise/Beam), an open-source stage visualizer.
Same cubes, fixtures, patch, videos and looks, drawn live in 3D, with real
projector light and real laser point streams.

![Beam running the stage](preview.jpg)

## Build

Build the grandMA3 library first, because the models and videos come from there.

```
pip install -r ../grandma3/requirements.txt
python ../grandma3/build.py --content
python build_stage.py                 # dist/lux-stage.beam
```

## Run

1. Start Beam from `inc/Beam` and open `dist/lux-stage.beam` in it. From source:
   ```
   npm install
   powershell -File tools/dev/launch.ps1 -Foreground -Show <full path to lux-stage.beam>
   ```
   Use the `lux-fixes` branch of the fork: without it Lux can't connect its
   laser output to Beam.
2. Start the [stand-in console](../console/README.md):
   ```
   python ../console/lux_console.py --sacn 127.0.0.1 --ponk 127.0.0.1
   ```
3. Run Lux. Either show works; the second also draws a laser from Lux itself.
   ```
   cargo run --release -p lux -- run examples/ma3-stage-demo.lux.yaml
   cargo run --release -p lux -- run visualizer/beam/stage-demo.lux.yaml
   ```

Turn the house lights off and set haze to about 15%. Both are Beam settings, not
part of the stage file. At the default 50% the front view washes out.

## What differs from the grandMA3 stage

| Part | Here |
|---|---|
| Cube set | Plain light grey. The picture is thrown on it by a real projector, so it moves and casts shadows with the projector. |
| Cube edges (801-861) | Drawn by one more laser, "Laser FOH Cube edges", as the real set would do it. |
| Lasers (401-408) | Point streams over Ponk instead of DMX patterns. |
| "Laser FOH Lux direct" | New. Beam answers as an Ether Dream, and Lux's own laser output plays into it. |
| LED panels, strobes | Beam's own kinds. The same panels as GDTF fixtures ran at under 1 frame a second. |
| Booth backlight (701), projector fill (602) | Left as a GDTF light, and left out. |

`max_brightness` and arming in `stage-demo.lux.yaml` are for a pretend laser. The
show names Beam's controller so it can't arm a real one. If `lux lasers` lists a
different id for Beam on your PC, put that in the file.
