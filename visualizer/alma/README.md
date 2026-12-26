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

- **Without drums** the picture is dark and soft, with no edges and no lasers.
  It breathes with the chords, which swell every two bars.
- **With drums** everything has sharp, bright edges that fire on the hits.
- **Louder is brighter.** `intensity` in `music.py` measures how loud the track
  sounds, and it sets the picture's brightness all the way through.

| Bars | Starts | Music | Picture | Lasers |
|---|---|---|---|---|
| 0–7 | 0:00 | Rumble, then swelling chords | Dark fog that breathes around the big cube | Off |
| 8–11 | 0:22 | Rumble drops out, chords grow | Soft lumps hang loose, breathe, and slam home on the first drum | Off |
| 12–23 | 0:33 | Drums | The wall locks with a flash, then goes black. Each hit turns a few cubes, and only those are lit | Box in the turning cubes, in 3D |
| 24–35 | 1:06 | Same groove | Tracks and light bars, snare lights whole cubes | Plot edges, then blink on every beat |
| 36–43 | 1:39 | Breakdown | Dark fog, with windows and edges only on the hits | Flash on the hits only |
| 44–55 | 2:00 | The big drop | Fire that surges on the kick, after one beat of darkness | Rings from the big cube |
| 56–67 | 2:33 | The loudest part | Every hit flips every cube over to a new colour: in rings from the big cube, then in sweeps across the wall, then all at once | Box in the cubes as they turn |
| 68–69 | 3:06 | Last hit and tail | The wall jolts, topples from the top and lands in a heap | Outline the falling cubes, then fade |
| 70–85 | 3:11 | Rumble and soft notes, fading | The dark fog again, with a glow for each note | Off |

The file has about 33 seconds of silence at the end, which the show leaves out.

## Change it

| To change | Edit |
|---|---|
| Sections, and which hits count | `music.py` (run it to check the hits against the sound) |
| Laser looks, by bar | `PLAN` in `lights.py`, then run it again |
| Pictures | `scenes.glsl`, then `content.py` and `build_beam.py`. `content.py --still 44 47.5` draws single frames at those bars. Beam makes bright colours paler than they look there. |
| Projector and laser levels | `show.lux.yaml`, live from Lux |
| How the cubes breathe, turn, flip and fall | `motion.py` |

The set, projectors, laser drawing and base scenes come straight from
`isam-master`, so leave that folder as it is.

If the picture seems early or late against your speakers, change `--sound-delay`
on the player.
