# Cube wall: effect templates

Every effect from the [ISAM-style show](../isam-master/README.md),
[Alma](../alma/README.md) and [Nowhere](shows/nowhere.toml), each saved as a
template for this set. Pick some, put them in a show file, and build a new show
for Beam.

![Every effect in Beam](preview.jpg)

They fit this set only: the same cubes, three projectors and four lasers. The set
itself comes from `isam-master`, so keep that folder.

## Make a show

Needs the same things as the [master show](../isam-master/README.md#play-it).
Run these in this folder:

1. Copy [`shows/starter.toml`](shows/starter.toml) and list the effects you want, in order.
2. `python build.py shows/my-show.toml` makes the videos, the lasers and the Beam
   file, in `dist/my-show`. It takes about as long as the show itself on an RTX 3060.
   Add `--still 0.5 9` to get only pictures of those bars.
3. Open `dist/my-show/my-show.beam` in Beam, with the
   [master's Beam settings](../isam-master/README.md#play-it).
4. `python play.py shows/my-show.toml --now` plays it. To start it from Lux, leave
   out `--now` and run `lux run dist/my-show/show.lux.yaml`.

After building again, reopen the file in Beam and restart `play.py`.

```toml
name = "My show"
bpm = 120
track = "my-track.mp3"  # optional, beside the show file
start = 0.4             # seconds into the track where bar 0 begins

[[clips]]
effect = "gather"
bars = 4

[[clips]]
effect = "flip"
bars = 8
hue = 90
lasers = ["spin", "ripple"]
[clips.settings]
seconds = 0.5
```

| Example | What it shows |
|---|---|
| [`starter.toml`](shows/starter.toml) | A short new show with changed colours, drums and lasers |
| [`alma.toml`](shows/alma.toml) | The whole Alma show from templates, in time with its track. It needs `visualizer/alma.mp3`, which isn't in Git. |
| [`nowhere.toml`](shows/nowhere.toml) | A five-minute journey from sparks in the dark to a black hole that swallows the wall. A new effect for nearly every measure, joined by transitions. It needs `visualizer/nowhere.mp3`, which isn't in Git. |
| [`samples.toml`](shows/samples.toml) | The newest effects and every transition in turn, without a track |
| [`catalogue.toml`](shows/catalogue.toml) | Every effect from ISAM and Alma in turn |

## Effects

The pictures are from Beam. "Lasers" is what plays unless the clip says otherwise.

| | Effect | What it does | Lasers | Settings |
|---|---|---|---|---|
| ![](effects/breath/preview.jpg) | **`breath`** | Dark, shapeless fog that breathes around the big cube. For music without drums | Off | `breath_bars` |
| ![](effects/gather/preview.jpg) | **`gather`** | Soft lumps hang loose in the fog, then slam home as the clip ends. Put it before the drums | Off | `breath_bars`, `spread` |
| ![](effects/spin/preview.jpg) | **`spin`** | Each drum hit swings some cubes round a quarter turn. Only those are lit, on black | Spin | `share`, `share_end`, `seconds`, `edges` |
| ![](effects/pulse/preview.jpg) | **`pulse`** | The Machine tracks driven by the drums: edges on the kick, whole cubes on the snare | Trace, then Blink | none |
| ![](effects/rooms/preview.jpg) | **`rooms`** | Dark fog, with windows and edges that open on each hit and slowly close | Hits | `breath_bars`, `share`, `glass`, `heart` |
| ![](effects/blaze/preview.jpg) | **`blaze`** | Fire that surges on the kick, with hard edges and a ring of light from the big cube | Ripple | none |
| ![](effects/flip/preview.jpg) | **`flip`** | Every hit turns every cube over to a new colour: in rings, then in sweeps, then all at once | Spin | `seconds`, `paint_1`, `paint_2`, `paint_3`, `paint_4` |
| ![](effects/tumble/preview.jpg) | **`tumble`** | The wall jolts, topples from the top and lands in a heap. Give it at least 5 seconds | Fly | none |
| ![](effects/notes/preview.jpg) | **`notes`** | The dark fog again, dimmer, with a soft glow for each note. For an ending | Off | `breath_bars`, `glow` |
| ![](effects/assemble/preview.jpg) | **`assemble`** | Loose cubes swarm in, build the wall, slip, rebuild and scatter | Fly | none |
| ![](effects/shadows/preview.jpg) | **`shadows`** | White cubes slide out under one hard moving light, with a flame in the big cube | Turn | `share` |
| ![](effects/smoke/preview.jpg) | **`smoke`** | Blue and cyan smoke pours in from both sides over the bare cubes | Contour | none |
| ![](effects/fire/preview.jpg) | **`fire`** | Slow cream, pink and red fire that swells every two bars | Slice | none |
| ![](effects/machine/preview.jpg) | **`machine`** | Straight tracks, falling light bars and a climbing slab of light | Trace | none |
| ![](effects/windows/preview.jpg) | **`windows`** | Amber windows that swap every two beats, with sparks | Blink | none |
| ![](effects/circuit/preview.jpg) | **`circuit`** | Green columns, moss and dots, with a white line that scans the set | Slice | none |
| ![](effects/stars/preview.jpg) | **`stars`** | A net of joined-up points, then a sky of stars | Web | none |
| ![](effects/crackle/preview.jpg) | **`crackle`** | The breathing fog, and a few cubes that spark and twitch on each note. For clicks without drums | Off | `breath_bars`, `share`, `spark` |
| ![](effects/pistons/preview.jpg) | **`pistons`** | Every hit drives the columns in and out. The ones in front burn, the rest stay dark | Hits | `travel`, `seconds`, `cold`, `hot` |
| ![](effects/whirl/preview.jpg) | **`whirl`** | The wall is torn into a whirlwind, faster and brighter, and slams home as the clip ends. For a build-up | Fly | `turns`, `tear`, `slam`, `glow` |
| ![](effects/shock/preview.jpg) | **`shock`** | Every kick sends a shockwave through the wall. The snare lights cubes at random | Ripple | `speed`, `cold`, `hot` |
| ![](effects/glitch/preview.jpg) | **`glitch`** | Rows of cubes jump sideways on each note and split into two colours. For choppy sounds without a beat | Slice | `share`, `seconds`, `one`, `two` |
| ![](effects/echoes/preview.jpg) | **`echoes`** | A slow, soft swell rolls out on each deep hit and dies away in the dark. For an ending | Off | `breath_bars`, `speed`, `last`, `swell` |
| ![](effects/impulse/preview.jpg) | **`impulse`** | Thin bright impulses race along the cubes' edges, and the cubes at both ends flicker as they pass | Impulse | `seconds`, `trail`, `wander`, `to_middle`, `spark`, `fog_level` |
| ![](effects/murk/preview.jpg) | **`murk`** | A dark, broken signal that tears sideways, and single cubes that show static. For quiet parts | Off | `share`, `tear`, `cold`, `warm` |
| ![](effects/voice/preview.jpg) | **`voice`** | The track itself, drawn as one bright line like a heart monitor. Noise tears it apart. Needs a track | Voice | `height`, `copies`, `one`, `two` |
| ![](effects/constellation/preview.jpg) | **`constellation`** | Every note lights a star and draws a line to it. It can end by diving in | Stars | `ready`, `dive`, `turn`, `star`, `thread` |
| ![](effects/galaxy/preview.jpg) | **`galaxy`** | A crash zoom through one galaxy into the next. Every kick punches further in | Warp | `drift`, `punch`, `rush`, `first`, `push` |
| ![](effects/orbits/preview.jpg) | **`orbits`** | The big cube is a sun, and loose cubes circle it as planets. They can fall in at the end | Orbits | `planets`, `speed`, `gather`, `sun`, `world`, `collapse` |
| ![](effects/warp/preview.jpg) | **`warp`** | Stars stretch into lines that pour out of the middle, faster and faster. For a build-up | Warp | `slow`, `fast`, `cold`, `hot`, `shake` |
| ![](effects/blackhole/preview.jpg) | **`blackhole`** | A black hole that bends light around it and drags cubes in from the edges. It can swallow the whole wall | Horizon | `size`, `size_end`, `eat`, `lean`, `roll`, `speed`, `disc`, `close` |
| ![](effects/checker/preview.jpg) | **`checker`** | A chessboard. On each hit the other half of the cubes punches out | Hits | `depth`, `one`, `two`, `size` |
| ![](effects/sweep/preview.jpg) | **`sweep`** | A blade of light crosses the wall, and every cube it cuts turns over. The lasers are the blade | Sweep | `way`, `bars_each`, `blade`, `wake` |
| ![](effects/split/preview.jpg) | **`split`** | The wall cracks open on each kick and slams shut, with light in the crack | Hits | `gap`, `upright`, `zigzag`, `heat`, `skin` |
| ![](effects/cascade/preview.jpg) | **`cascade`** | The columns jump one after another, like a hand run along piano keys | Fly | `steps`, `jump`, `back`, `key`, `land` |
| ![](effects/snake/preview.jpg) | **`snake`** | Chains of lit cubes slither through the wall | Fly | `speed`, `long`, `heads`, `lift`, `one`, `two` |

## Transitions

A transition plays at the end of a clip and lands exactly as the next one begins, so
it ends on the beat. The cubes carry it: each one leaves with the old picture and
comes back with the new one.

```toml
[[clips]]
effect = "checker"
bars = 1
transition = "domino"      # how this clip arrives
transition_seconds = 0.5   # optional
```

| Transition | What it does |
|---|---|
| `domino` | The cubes turn over one after another, in a wave that crosses the wall. It changes direction each time |
| `drop` | Columns fall out of the wall, and new ones drop in from above and land one by one |
| `impulse` | A spark crawls through the wall from cube to cube. Each one flickers, jolts and comes back changed |
| `inward` | The whole wall is sucked into the big cube, then bursts out again as the new picture |
| `ring` | A ring runs out from the big cube, and every cube it passes flips to the new picture |
| `shuffle` | Rows slide out to the left and right, like drawers, and slide back with the new picture |
| `sink` | Cubes let go at random and sink away, and the new picture floats up out of the dark. For going quiet |
| `spiral` | A spiral winds in from the edge to the big cube, and turns every cube over on its way |
| `zoom` | A crash zoom: the wall rushes at the audience and past them, and the next one arrives from far behind |

## Laser looks

Any look works with any effect. `spin` and `fly` need cubes that move.
`horizon`, `impulse`, `orbits`, `stars` and `voice` draw only with the effect they belong to.

| Look | What it draws |
|---|---|
| `blink` | New cubes light up on each beat; the big one breathes |
| `contour` | The skyline of the set, with a wave of light running through it |
| `fly` | Follows loose cubes through the air, then flashes each one as it locks. The outline when nothing moves |
| `hits` | A few cubes flash on each drum hit, and nothing in between |
| `horizon` | A thin burning ring round the black hole, and boxes round the cubes it pulls in. Goes with the blackhole effect |
| `impulse` | Rides on the tips of the impulses, and rings the cubes at both ends. Goes with the impulse effect |
| `orbits` | Draws the paths the planets fly on, with a pulse of light running round each. Goes with the orbits effect |
| `ripple` | A ring of outlined cubes runs out from the big one after each kick, and the snare answers at the edges |
| `slice` | Sheets of light that cut the set and wrap over every cube they cross |
| `spin` | Boxes in the cubes that are turning, in 3D, and flashes each one as it lands |
| `stars` | Draws the threads between the stars, the newest ones brightest. Goes with the constellation effect |
| `sweep` | A sheet of light that crosses the wall and wraps over every cube. With the sweep effect it is the blade itself |
| `trace` | Cubes draw themselves, one stroke at a time, like a plotter |
| `turn` | On every other beat a few cubes swing right round and drop back in |
| `voice` | All four lasers draw the track's own waveform across the wall. Goes with the voice effect |
| `warp` | Streaks that race out from the middle of the wall, faster in the brightest moments |
| `web` | Threads from cube to cube that grow, hold and let go |

## Settings every clip has

| Setting | Meaning |
|---|---|
| `bars` | How long it lasts. Default 8. |
| `at` | When it starts, in seconds of the track, for music that drifts off the beat. The clip before it runs until then. |
| `lasers` | A look, a list of looks to play in turn, or `"none"` |
| `laser_level` | 0 to 1, or `[from, to]` |
| `laser_colours` | Two colours, each `[red, green, blue]` from 0 to 1 |
| `kicks`, `snares`, `notes` | When they fall: 16 steps to a bar, `x` for a hit, repeated through the clip. `""` for none, `"x"` for one at the start. Or a list of times in the track: `[12.4, 13.1]`. |
| `level` | Brightness, 0 to 1. Without it, a show with a track follows how loud the track sounds. |
| `hue` | Turns the picture's colours round the wheel, in degrees |
| `tint` | Multiplies the picture's red, green and blue |
| `flash` | How hard the clip lands. 0 for no flash. |
| `fade_in`, `fade_out`, `dark_end` | In bars |
| `breath` | `"track"` makes the fog swell with the track's chords, instead of every `breath_bars` |
| `transition` | How the clip arrives: one of the transitions above |
| `transition_seconds`, `transition_colour` | How long that takes, and the colour of its edges and lasers |
| `loop` | `true` blends the end into the start, for effects without moving cubes |

A show with a track can also set `end`, in seconds, and `loudness`: the decibels
that count as dark and as full brightness, normally `[-53, -25]`. Raise them for a
louder track.

When clips are short, write the drums once for the whole show. A clip follows them
unless it has its own `kicks` or `snares`:

```toml
[[drums]]
at = 61.47   # seconds into the track
end = 93.97
kicks = "x...x........... ........x......."
snares = "................ ...........x...."
```

`python library.py` lists every effect's own settings and their usual values.

## Make a new template

Copy a folder in `effects/` and rename it. The new name works in show files at once.

- `picture.glsl` is the light on the set. [`engine/shared.glsl`](engine/shared.glsl)
  explains what it can use, such as the kick, the breath and each cube's edges.
- `effect.py` holds its description, its settings and, if the cubes move, how they
  move. Each setting is also available in `picture.glsl` as a `uniform`. It can send
  more with `uniforms(now)`, and lists of points or cubes with `data(now)`.

A laser look is one file in `looks/`, and a transition is one file in `transitions/`.

## Control

`play.py` listens for OSC on port 8010: `/cubes/play`, `/cubes/stop`,
`/cubes/projector` (0 to 1), `/cubes/laser` (0 to 1) and `/cubes/look` (0 for the
show's own, or a look's number in the table above, counting from 1).

A show is one video from start to end, so Lux can start it and ride its levels, but
can't jump between effects while it plays.
