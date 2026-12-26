# Alma

The mapped cubes, lasers and video from the [master show](../isam-master/README.md),
re-timed to `visualizer/alma.mp3`. Every cut, kick and snare is placed on the track.

![Scenes from the show in Beam](preview.jpg)

## Play it

Needs the same things as the master show, plus Windows for the sound. Run these
in this folder:

1. `python content.py` renders the three videos. It takes about two and a half
   minutes on an RTX 3060.
2. `python lights.py` works out the lasers, about 40 seconds.
3. `python build_beam.py` writes `dist/alma.beam`. Open it in Beam, with the
   [master's Beam settings](../isam-master/README.md#play-it).
4. `python player.py` and leave it running. It plays the music too.
5. `lux run show.lux.yaml`

Lux counts one silent bar, then the music starts. To play it again, restart Lux
once the player says it is ready. `python player.py --now` runs it without Lux.

## How it follows the track

88 BPM throughout. Bars count from the first downbeat, 0.375 s into the file.

| Bars | Starts | Music | Picture | Lasers |
|---|---|---|---|---|
| 0–7 | 0:00 | Low drone | Stars, and a net that spreads from the big cube | Join up points |
| 8–11 | 0:22 | Bass drops out, builds | Loose cubes build the wall, and the last one locks as the drums start | Outline cubes in flight |
| 12–23 | 0:33 | Drums | Kick throws cubes forward, snare swings the light round | Cubes turn on kick and snare, then rings spread on the kick |
| 24–35 | 1:06 | Same groove | Tracks and light bars, snare lights whole cubes | Plot edges, then blink on every beat |
| 36–43 | 1:39 | Breakdown | Dark, with amber windows that open on each hit | Flash on the hits only |
| 44–55 | 2:00 | The big drop | Fire that surges on the kick, after one beat of darkness | Rings from the big cube |
| 56–67 | 2:33 | Drop, second half | The wall becomes a level meter of the sound | Four level lines |
| 68–69 | 3:06 | Last hit and tail | The wall flies apart | Outline cubes in flight |
| 70–85 | 3:11 | Drone, fading | Blue smoke that dims with the music | Trace the wall's outline |

The file has about 33 seconds of silence at the end, which the show leaves out.

## Change it

| To change | Edit |
|---|---|
| Sections, and which hits count | `music.py` (run it to check the hits against the sound) |
| Laser looks, by bar | `PLAN` in `lights.py`, then run it again |
| Pictures | `scenes.glsl`, then `content.py` and `build_beam.py`. `content.py --still 44 47.5` draws single frames at those bars. |
| Projector and laser levels | `show.lux.yaml`, live from Lux |

The set, projectors, laser drawing and base scenes come straight from
`isam-master`, so leave that folder as it is.

If the picture seems early or late against your speakers, change `--sound-delay`
on the player.
