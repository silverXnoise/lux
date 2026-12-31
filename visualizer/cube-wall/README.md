# Cube wall: effect templates

Every effect from the [ISAM-style show](../isam-master/README.md),
[Alma](../alma/README.md), [Nowhere](shows/nowhere.toml), [Drive](shows/drive.toml),
[Funeral](shows/funeral.toml), [Signs of Distress](shows/distress.toml),
[The Answer Is Still No](shows/still-no.toml), [Sway](shows/sway.toml),
[Bricolage](shows/bricolage.toml), [the Aeronaut](shows/aeronaut.toml) and [Shirin](shows/shirin.toml),
each saved as a template for this set. Pick some, put them in a show file, and build a new show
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
| [`nowhere.toml`](shows/nowhere.toml) | A five-minute journey from sparks in the dark to a black hole that swallows the wall. A new effect for nearly every measure, joined by transitions. It needs `visualizer/03 - this far to nowhere.mp3`, which isn't in Git. |
| [`drive.toml`](shows/drive.toml) | A black sky, and something in it that is never shown: the light goes missing and the cubes move as it passes. Fires simmer inside the wall the whole time. It uses the `noir` palette. Every clip is in bars, so it is the easiest long show to copy. It needs `visualizer/04 - drive away, just keep going.mp3`, which isn't in Git. |
| [`broke.toml`](shows/broke.toml) | A minute and a half, in three. A cold stone wall cracks, breaks on the first drum, and is put back together with gold in the seams. A new effect for nearly every measure. It needs `visualizer/broke.mp3`, which isn't in Git. |
| [`funeral.toml`](shows/funeral.toml) | A slow dirge. One stone wall starts whole and straight, gets older each time the rain comes back, and ends as dust. It shows how to use [`age`](#an-old-wall). It needs `visualizer/06 - funeral for a society.mp3`, which isn't in Git. |
| [`distress.toml`](shows/distress.toml) | A wall that carries too much. The strain in it shows as bands of light, folds and glowing seams, until it breaks. Sea green and amber. It needs `visualizer/02 - signs of distress.mp3`, which isn't in Git. |
| [`still-no.toml`](shows/still-no.toml) | A small light keeps asking its way in to the big cube, and the wall turns it away each time. Ink blue and white, with a long, quiet end. The kicks [ripple through the cubes and the glitches break them apart](#the-track-in-the-cubes), and the two voices in the track speak from [old film](#old-film) on the big cube. It needs `visualizer/09 - the answer is still no.mp3`, which isn't in Git. |
| [`sway.toml`](shows/sway.toml) | One night over a city. Lights run in the gaps between the cubes, then the camera falls out of the sky into the streets, chases down them onto a highway of headlights, and is swept back up. At the end the city puts its lights out. It needs `visualizer/01 - sway.mp3`, which isn't in Git. |
| [`bricolage.toml`](shows/bricolage.toml) | A wall made from scraps. They are swapped, sewn and moved about on the hits, and on the two big melodies they find their places and become one picture. Copper, chalk and verdigris. It needs `visualizer/05 - bricolage.mp3`, which isn't in Git. |
| [`aeronaut.toml`](shows/aeronaut.toml) | One long climb in a balloon, from the fields through the clouds to the edge of the world. It needs `visualizer/07 - earth and the ecstatic aeronaut.mp3`, which isn't in Git. |
| [`shirin.toml`](shows/shirin.toml) | A lantern looks for a small blue light that has always just gone. On the way there is a pierced screen, a carpet that grows and a doorway cut into a mountain, and at the end the two meet. It needs `visualizer/08 - search for shirin.mp3`, which isn't in Git. |
| [`samples.toml`](shows/samples.toml) | The effects made for Nowhere and nine of the transitions in turn, without a track |
| [`catalogue.toml`](shows/catalogue.toml) | Every effect from ISAM and Alma in turn |

## Play a set

A set is a list of finished shows that play one after another.
[`sets/signs-of-distress.toml`](sets/signs-of-distress.toml) is the whole record in the
order of its track numbers, 47 minutes, with two seconds of dark between songs.

1. Build each show in it with `build.py`.
2. `python setlist.py sets/signs-of-distress.toml` packs them into one Beam file. Beam
   can't open more than 2 GB, so the set gets smaller copies of the videos.
3. Open `dist/signs-of-distress/signs-of-distress.beam` in Beam.
4. `python play.py sets/signs-of-distress.toml --now` plays all of it. The first time, it
   takes a minute to get the music ready.

Send `/cubes/song` with a number to go to a song. When the set is stopped, the next
start begins with that song. After you build a show again, run `setlist.py` again. It only
packs what has changed.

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
| ![](effects/constellation/preview.jpg) | **`constellation`** | Every note lights a star and draws a line to it. It can end by diving in | Stars | `ready`, `dive`, `turn`, `star`, `thread`, `haze` |
| ![](effects/galaxy/preview.jpg) | **`galaxy`** | A crash zoom through one galaxy into the next. Every kick punches further in | Warp | `drift`, `punch`, `rush`, `first`, `push` |
| ![](effects/orbits/preview.jpg) | **`orbits`** | The big cube is a sun, and loose cubes circle it as planets. They can fall in at the end | Orbits | `planets`, `speed`, `gather`, `sun`, `world`, `collapse` |
| ![](effects/warp/preview.jpg) | **`warp`** | Stars stretch into lines that pour out of the middle, faster and faster. For a build-up | Warp | `slow`, `fast`, `cold`, `hot`, `shake` |
| ![](effects/blackhole/preview.jpg) | **`blackhole`** | A black hole that bends light around it and drags cubes in from the edges. It can swallow the whole wall | Horizon | `size`, `size_end`, `eat`, `lean`, `roll`, `speed`, `disc`, `close` |
| ![](effects/checker/preview.jpg) | **`checker`** | A chessboard. On each hit the other half of the cubes punches out | Hits | `depth`, `one`, `two`, `size` |
| ![](effects/sweep/preview.jpg) | **`sweep`** | A blade of light crosses the wall, and every cube it cuts turns over. The lasers are the blade | Sweep | `way`, `bars_each`, `blade`, `wake` |
| ![](effects/split/preview.jpg) | **`split`** | The wall cracks open on each kick and slams shut, with light in the crack | Hits | `gap`, `upright`, `zigzag`, `heat`, `skin` |
| ![](effects/cascade/preview.jpg) | **`cascade`** | The columns jump one after another, like a hand run along piano keys | Fly | `steps`, `jump`, `back`, `key`, `land` |
| ![](effects/snake/preview.jpg) | **`snake`** | Chains of lit cubes slither through the wall | Fly | `speed`, `long`, `heads`, `lift`, `one`, `two` |
| ![](effects/rain/preview.jpg) | **`rain`** | Rain on dark glass. Drops run down the cubes, and each note swells a blurred light behind them. For quiet parts | Rain | `heavy`, `wet`, `behind` |
| ![](effects/float/preview.jpg) | **`float`** | Every cube comes loose and hangs weightless over clouds, then settles back as the clip ends | Float | `rise`, `turn`, `loose`, `land`, `cloud`, `light` |
| ![](effects/gears/preview.jpg) | **`gears`** | Rings of cubes turn a notch on every hit, each ring against the next | Spin | `notch`, `seconds`, `wide`, `one`, `two` |
| ![](effects/cooling/preview.jpg) | **`cooling`** | The glow dies away, each kick makes the lights stutter, and each note is a tick from a few cubes. For an ending | Cooling | `warm`, `warm_end`, `ticks`, `metal`, `spark` |
| ![](effects/storm/preview.jpg) | **`storm`** | A black sky rolls over the top of the wall. Lightning goes off in the clouds on every hit, and part of the sky stays dark, as if something were in the way | Bolt | `speed`, `low`, `low_end`, `shape`, `size`, `forks`, `flare`, `glow` |
| ![](effects/presence/preview.jpg) | **`presence`** | Something passes overhead, and it is never shown. The dim sky goes out from the top down, and the cubes are pushed aside where it moves | None | `above`, `above_end`, `side`, `side_end`, `crowd`, `sky` |
| ![](effects/overhang/preview.jpg) | **`overhang`** | The top of the wall leans out over the crowd like a wave about to break, and its shadow slides down | Rim | `low`, `high`, `reach`, `light`, `under` |
| ![](effects/hunt/preview.jpg) | **`hunt`** | A narrow light from overhead searches the wall. It jumps on each snare, and the cubes shrink back from it | Hunt | `lights`, `wide`, `relief`, `light` |
| ![](effects/simmer/preview.jpg) | **`simmer`** | A fire simmers under a crust of dark stone. It brightens with every breath, and the gaps between the cubes burn | Embers | `low_end`, `high_end`, `from_floor`, `swell`, `drifting`, `ember`, `white` |
| ![](effects/furnace/preview.jpg) | **`furnace`** | Cubes open like furnace doors, each with a fire inside, and every hit opens others | Embers | `share`, `big`, `seconds`, `out`, `ember`, `white` |
| ![](effects/rake/preview.jpg) | **`rake`** | One hard lamp skims across dark stone, so close that every cube throws a long shadow | None | `bars_each`, `way`, `relief`, `near`, `reach`, `pulse`, `light` |
| ![](effects/seams/preview.jpg) | **`seams`** | A light behind the wall leaks out as the cubes part, on the breath or on each hit. It can strain and shake for a build-up | None | `gap`, `on_hits`, `strain`, `low_end`, `high_end`, `light` |
| ![](effects/strobe/preview.jpg) | **`strobe`** | Every hit is one hard flash from a new side, and finds the wall in a different shape | Hits | `relief`, `share`, `decay`, `light`, `snare_light` |
| ![](effects/blinds/preview.jpg) | **`blinds`** | Hard bars of light, as if through a blind, slide over the cubes and break on them. The snare tips them the other way | None | `bars_wide`, `open`, `tilt`, `speed`, `light` |
| ![](effects/tide/preview.jpg) | **`tide`** | Black liquid metal. A slow swell tips every cube, and each kick drops a stone in it | Spin | `swell`, `bars_each`, `drop`, `light` |
| ![](effects/fracture/preview.jpg) | **`fracture`** | The stone cracks open from the big cube, further on every kick, with something red inside | Ripple | `low_end`, `high_end`, `wide`, `heave`, `burn`, `light` |
| ![](effects/core/preview.jpg) | **`core`** | A light burns close to the wall, and shadows stretch away from it on each kick | Rim | `relief`, `hover`, `swing`, `turn`, `reach`, `low_end`, `high_end`, `light`, `deep` |
| ![](effects/solo/preview.jpg) | **`solo`** | Everything goes black but the big cube, which turns under one lamp. For the emptiest moment | None | `turn`, `knock`, `out`, `light`, `rim` |
| ![](effects/blast/preview.jpg) | **`blast`** | The wall is blown apart from inside, hangs there, and is sucked back in until it slams shut as the clip ends | Float | `force`, `turn`, `slam`, `fire`, `light` |
| ![](effects/slabs/preview.jpg) | **`slabs`** | The wall is a few huge blocks. Every hit drives some of them out, and light spills from the gaps | Rim | `blocks`, `travel`, `seconds`, `gap_light`, `light` |
| ![](effects/downpour/preview.jpg) | **`downpour`** | Rain on a stone wall. Light falls down the wall stone by stone, runs over the wet faces and breaks on the ledges. Give the clip an age, and the wall gives way in it | Drizzle | `heavy`, `speed`, `wet`, `slant`, `knock`, `light`, `glint` |
| ![](effects/moon/preview.jpg) | **`moon`** | A pale round light behind a sky that never clears. It is made of the stones themselves, each one a little nearer to light or dark, and they roll like cloud. On an old wall it shines through where they are gone | Orb | `size`, `size_end`, `across`, `across_end`, `high`, `high_end`, `cloud`, `cloud_end`, `drift`, `blocky`, `roll`, `light`, `sky` |
| ![](effects/toll/preview.jpg) | **`toll`** | A slow bell. Each kick sets the columns swinging from the top like something hung, and a heavy glow hums down the wall and dies away | Rim | `swing`, `bars_each`, `last`, `light`, `low_light` |
| ![](effects/veil/preview.jpg) | **`veil`** | Long folds of thin light hang down the wall and drift, like cloth in slow air. The stones rise and turn with the folds | None | `speed`, `deep`, `narrow`, `sway`, `light`, `under` |
| ![](effects/procession/preview.jpg) | **`procession`** | Tall, dim shapes cross the wall in a slow line, one step on every beat. Each carries a small low light. The stones lean out as they pass, and nothing is ever clear | None | `many`, `way`, `stride`, `every`, `relief`, `back`, `carried` |
| ![](effects/vigil/preview.jpg) | **`vigil`** | A few stones each keep a small, low light. They waver, and one by one they go out, or come on. For the quietest parts | None | `lights`, `lights_end`, `waver`, `flame`, `dim` |
| ![](effects/eclipse/preview.jpg) | **`eclipse`** | The round light is covered from one side until only its rim burns. Pale streamers reach out of it on each kick, and the stones around it are pushed outward | Orb | `size`, `across`, `high`, `cover`, `cover_end`, `reach`, `push`, `light`, `far` |
| ![](effects/flood/preview.jpg) | **`flood`** | Black water climbs the wall. Its surface is one pale moving line, thin light wanders below it, and the stones under it come loose and sway | Waterline | `level`, `level_end`, `swell`, `sway`, `light`, `deep` |
| ![](effects/squall/preview.jpg) | **`squall`** | Rain driven sideways in sheets. Each gust crosses the wall as a bank of thin light, and the stones shudder as it goes by. The snare sends a harder one. For a build, it can end by drawing rain, light and stones in to one place | Drizzle | `bars_each`, `slant`, `heavy`, `heavy_end`, `shudder`, `gather`, `across`, `high`, `size`, `way`, `light` |
| ![](effects/lament/preview.jpg) | **`lament`** | Long threads of light sag across the wall. The melody makes them tremble and swell, and their light runs down the stone below them. Best with a track | Threads | `threads`, `sag`, `tremble`, `pull`, `light`, `runs` |
| ![](effects/shafts/preview.jpg) | **`shafts`** | Pale light comes down at a slant through a moving sky, in shafts that open and close. Every stone throws a real shadow. It shows best what is left of an old wall | None | `from_side`, `from_side_end`, `steep`, `open`, `speed`, `relief`, `light`, `shade` |
| ![](effects/dust/preview.jpg) | **`dust`** | Fine grains let go of the stone and drift off through a low, pale light, until there is nothing left. Give the clip an age that ends at 1. For an ending | None | `grains`, `grains_end`, `wind`, `fall`, `light`, `shade` |
| ![](effects/strain/preview.jpg) | **`strain`** | Stress you can see: bands of light crowd round each place that is pressed, and break at every cube. Each kick presses harder | Marks | `loads`, `press`, `press_end`, `jolt`, `bands`, `wander`, `one`, `two` |
| ![](effects/beacon/preview.jpg) | **`beacon`** | One cube at a time leans out and burns, and is the only light there is. Each note, another one calls. Others can answer | Marks | `seconds`, `answers`, `answers_end`, `after`, `lean`, `reach`, `together`, `one`, `two` |
| ![](effects/buckle/preview.jpg) | **`buckle`** | The wall bows under a weight from above. Each kick drives it further out of line, with light in the folds | Rim | `bow`, `bow_end`, `folds`, `twist`, `jolt`, `light`, `heat` |
| ![](effects/shear/preview.jpg) | **`shear`** | On every hit whole layers of the wall grind sideways past each other, and light shows where they rub | Slice | `slip`, `seconds`, `thick`, `out`, `light`, `heat` |
| ![](effects/press/preview.jpg) | **`press`** | The wall is squeezed from both sides, a turn tighter on each kick. Cubes are forced out, and the seams glow. For a build-up | Rim | `squeeze`, `start`, `burst`, `shake`, `release`, `light`, `heat` |
| ![](effects/settle/preview.jpg) | **`settle`** | Every cube is a little out of true. On each note a few find their way back, and glow as they do. For an ending | Marks | `bent`, `first`, `last`, `seconds`, `light`, `glow` |
| ![](effects/ask/preview.jpg) | **`ask`** | A small light steps from cube to cube toward the big one, a step on each note. On the snare it is turned away. Then it tries another way | Marks | `at_once`, `lean`, `reach`, `trail`, `one`, `no` |
| ![](effects/refuse/preview.jpg) | **`refuse`** | A light comes from one side, and every cube turns its face from it. On each hit it tries the other side, and the wall turns away again | Spin | `turn`, `seconds`, `late`, `on`, `light`, `shade` |
| ![](effects/gate/preview.jpg) | **`gate`** | The wall is two great doors. They begin to swing open, and on each kick they slam shut | Hits | `open`, `slow`, `slam`, `stay`, `light`, `shade` |
| ![](effects/knock/preview.jpg) | **`knock`** | Every hit drives the same cubes in a little deeper, and the ones around them jump. Then it tries another place | Hits | `every`, `deep`, `wide`, `jump`, `light`, `shade` |
| ![](effects/enclose/preview.jpg) | **`enclose`** | The light in the middle is shut in: from the edges inward the cubes turn their backs and lean over it. For a build-up | Rim | `first`, `last`, `forward`, `over`, `light`, `shade` |
| ![](effects/flag/preview.jpg) | **`flag`** | A worn flag, too big for the wall, turns slowly until it hangs upside down. Every stone turns its own piece a little late, so it comes apart on the way | None | `first`, `last`, `turn`, `late`, `billow`, `stripe`, `pale`, `corner`, `star` |
| ![](effects/withdraw/preview.jpg) | **`withdraw`** | From the outside in, cube after cube draws back into the dark, each on a note, and leaves its outline for a moment. For an ending | Marks | `first`, `last`, `seconds`, `breathing`, `light`, `line_` |
| ![](effects/city/preview.jpg) | **`city`** | A city at night, built from the wall's own cubes. The camera hangs far above it, dives into the streets, comes out on a highway full of headlights, and sweeps back into the sky. The real cubes stand out where a tower is near | City | `route`, `lean`, `kick_lean`, `wake`, `wake_end`, `traffic`, `relief`, `sodium`, `night`, `head`, `tail` |
| ![](effects/sway/preview.jpg) | **`sway`** | The columns stand like tall towers in a slow wind, and sway from the foot up. Each note lights one of them, and a kick throws them all | Marks | `swing`, `bars_each`, `after`, `throw`, `ground`, `air`, `call` |
| ![](effects/stream/preview.jpg) | **`stream`** | The gaps between the cubes are roads. White lights stream one way through them and red ones the other, and the cubes draw back as they pass | Stream | `roads`, `upright`, `speed`, `full`, `steps`, `draw`, `head`, `tail`, `stone_` |
| ![](effects/rise/preview.jpg) | **`rise`** | Out of the dark, the wall stands up as towers, one storey on each sixteenth, and each new cube carries a light. For a build-up | Marks | `first`, `last`, `out`, `light`, `work` |
| ![](effects/scraps/preview.jpg) | **`scraps`** | Every stone is a scrap of something else: a few lit windows, a bit of sky, hatching, an ember, a line of rain. On each hit some of them turn over and are something new | Marks | `share`, `share_end`, `swaps`, `seconds`, `relief`, `one`, `two`, `three` |
| ![](effects/puzzle/preview.jpg) | **`puzzle`** | A picture in the wrong order. On every hit a few stones pull out, slide past each other and find the right place, until the whole of it is there | Fly | `first`, `last`, `seconds`, `out`, `relief`, `one`, `two`, `three` |
| ![](effects/stitch/preview.jpg) | **`stitch`** | A bright thread sews the wall together. The needle dips in and out between the stones, and on every kick the thread is pulled tight and draws them in | Stitch | `threads`, `bars_each`, `first`, `loops`, `tug`, `one`, `two`, `cloth` |
| ![](effects/aloft/preview.jpg) | **`aloft`** | The earth from a balloon. Fields and a river slide by far below, then cloud, then the edge of the world, bent, with a thin line of air on it and the dark above. The stones hang in it and bob | None | `high`, `high_end`, `look`, `look_end`, `wind`, `turn_`, `cloud`, `bob`, `sun`, `air`, `land` |
| ![](effects/billow/preview.jpg) | **`billow`** | The wall fills like a balloon. It hangs limp, then swells out in one great curve of long panels, lit from below, and each kick is a burst of flame | Rim | `fill`, `fill_end`, `deep`, `panels`, `roll`, `fire`, `one`, `two`, `shade` |
| ![](effects/updraft/preview.jpg) | **`updraft`** | Warm air climbs the wall in long bending streams. The stones in it come loose and ride up on it, and the snare sends a gust | Updraft | `streams`, `speed`, `lift`, `gust`, `wander`, `warm`, `cold`, `land_` |
| ![](effects/lattice/preview.jpg) | **`lattice`** | A lamp is carried past a pierced screen, and its stars and crosses slide over the wall, near and far. Each note lights one star more | Lattice | `size`, `near`, `bars_each`, `turn_`, `swell`, `relief`, `lamp_`, `sky`, `crosses` |
| ![](effects/seek/preview.jpg) | **`seek`** | A lantern goes looking through the dark. Somewhere ahead there is another light, small and blue. Each time the lantern gets there, on a note, it has gone somewhere else | Marks | `reach`, `lean`, `early`, `meet`, `lantern`, `other`, `stone_` |
| ![](effects/carve/preview.jpg) | **`carve`** | Someone cuts a doorway into the mountain. On every hit a few more stones are driven back, course inside course, until there is a tall pointed arch with a light at the bottom of it | Marks | `first`, `last`, `deep`, `seconds`, `jump`, `glow`, `rock` |
| ![](effects/weave/preview.jpg) | **`weave`** | A carpet grows on the wall. A shuttle of light runs across and leaves a row of knots behind it, the same on the left as on the right, and the finished rows move down | Weave | `rows_a_bar`, `first`, `relief`, `red`, `blue`, `gold` |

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
| `cloudover` | A bank of dark cloud drifts across and leaves the new picture behind it. The stones swell out slowly as it passes |
| `domino` | The cubes turn over one after another, in a wave that crosses the wall. It changes direction each time |
| `drop` | Columns fall out of the wall, and new ones drop in from above and land one by one |
| `gearshift` | The wall changes gear: its three parts jolt up and down past each other, clunk into neutral, and lock in as the new picture |
| `give` | The wall gives under its own weight: it sags in the middle, folds, and pushes itself up again as the new picture |
| `impulse` | A spark crawls through the wall from cube to cube. Each one flickers, jolts and comes back changed |
| `inward` | The whole wall is sucked into the big cube, then bursts out again as the new picture |
| `overtake` | Rows shoot past each other, all the same way, some much faster than others, and pull in as the new picture |
| `ring` | A ring runs out from the big cube, and every cube it passes flips to the new picture |
| `shuffle` | Rows slide out to the left and right, like drawers, and slide back with the new picture |
| `sink` | Cubes let go at random and sink away, and the new picture floats up out of the dark. For going quiet |
| `spiral` | A spiral winds in from the edge to the big cube, and turns every cube over on its way |
| `subside` | The ground gives a little: the wall drops, tilts and grinds to a stop as the new picture. Heavy, and lands on the beat |
| `wash` | A sheet of water runs down the wall and takes the old picture with it. The stones dip as it goes over them |
| `turnaway` | Column after column, the cubes turn their backs. What comes round is the new picture |
| `zoom` | A crash zoom: the wall rushes at the audience and past them, and the next one arrives from far behind |

## Laser looks

Any look works with any effect. `spin`, `fly`, `float` and `rim` need cubes that move.
Looks that "go with" an effect draw nothing without it.

| Look | What it draws |
|---|---|
| `blink` | New cubes light up on each beat; the big one breathes |
| `bolt` | Lightning: on every hit a jagged run of cubes lights up from the top of the wall to the floor, flickers, and is gone |
| `contour` | The skyline of the set, with a wave of light running through it |
| `cooling` | Rings each cube that ticks, and nothing else. Goes with the cooling effect |
| `drizzle` | Short threads of rain, and one stone in each quarter that lights as a drop lands on it. On an old wall it also outlines the stones that are falling |
| `embers` | A few cubes glow and fade slowly, like embers, wherever the fire is hottest. Goes with the simmer and furnace effects |
| `float` | Soft boxes that stay with a few floating cubes and turn with them. Needs cubes that move |
| `fly` | Follows loose cubes through the air, then flashes each one as it locks. The outline when nothing moves |
| `hits` | A few cubes flash on each drum hit, and nothing in between |
| `horizon` | A thin burning ring round the black hole, and boxes round the cubes it pulls in. Goes with the blackhole effect |
| `hunt` | Marks the cubes the light has found. Goes with the hunt effect |
| `city` | Rides on the cars nearest to the camera, and draws the roof of a tower or two as they go by. Goes with the city effect |
| `impulse` | Rides on the tips of the impulses, and rings the cubes at both ends. Goes with the impulse effect |
| `lattice` | Draws the stars that the notes have lit, with their eight points. Goes with the lattice effect |
| `orb` | Two short arcs that slide round the rim of the round light, never the whole circle. Goes with the moon and eclipse effects |
| `marks` | Rings the cubes the effect itself has lit. Goes with the strain, beacon, settle, ask, withdraw, sway and rise effects |
| `orbits` | Draws the paths the planets fly on, with a pulse of light running round each. Goes with the orbits effect |
| `rain` | Thin threads of rain that fall down the wall, and one bright one on each note |
| `rim` | Outlines the few cubes that stand out furthest, and flares on each hit. Needs cubes that move |
| `ripple` | A ring of outlined cubes runs out from the big one after each kick, and the snare answers at the edges |
| `slice` | Sheets of light that cut the set and wrap over every cube they cross |
| `spin` | Boxes in the cubes that are turning, in 3D, and flashes each one as it lands |
| `stars` | Draws the threads between the stars, the newest ones brightest. Goes with the constellation effect |
| `stitch` | Sews along with the needle: the newest stitches, brightest at the point. Goes with the stitch effect |
| `stream` | Rides on the lights in the gaps. Goes with the stream effect |
| `sweep` | A sheet of light that crosses the wall and wraps over every cube. With the sweep effect it is the blade itself |
| `threads` | Lies along the threads and trembles with them. Goes with the lament effect |
| `trace` | Cubes draw themselves, one stroke at a time, like a plotter |
| `turn` | On every other beat a few cubes swing right round and drop back in |
| `updraft` | Long threads that climb with the warm air and bend as it does. Goes with the updraft effect |
| `voice` | All four lasers draw the track's own waveform across the wall. Goes with the voice effect |
| `warp` | Streaks that race out from the middle of the wall, faster in the brightest moments |
| `waterline` | One line that lies on the water, and a fainter one just under it. Goes with the flood effect |
| `weave` | The shuttle: a short bright line that runs across the row it is making, with the thread behind it. Goes with the weave effect |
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
| `age` | How old the wall is, from 0 (new) to 1 (dust), or `[from, to]`. See [an old wall](#an-old-wall). |
| `ripple`, `glitch` | How far the track's low thumps and high clicks shake the wall, usually 0 to 1.5. See [the track in the cubes](#the-track-in-the-cubes). |
| `loop` | `true` blends the end into the start, for effects without moving cubes |
| `reveal`, `reveal_style`, `reveal_colour`, `dj` | When the DJ is shown, and what they do. See [the DJ](#the-dj). |

Any show can set `noir = 1`: whatever its effects' own colours are, they turn to
cold white and the red of embers, on a rough surface with deep shadows. `drive.toml` uses it.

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

## An old wall

Any clip can play on a wall that has aged, whatever its effect:

```toml
[[clips]]
effect = "downpour"
bars = 4
age = [0.24, 0.42]  # it gives way a little on every hit of this clip

[[clips]]
effect = "moon"
bars = 3
age = 0.42          # and stays like that
```

| Age | The wall |
|---|---|
| 0 | New and straight |
| 0.1 to 0.3 | Edges chip, faces crack, stones slip and lean |
| 0.3 to 0.9 | Stones fall, from the top first. Some lie there as rubble, the others break up |
| 0.9 to 1 | What is left goes to dust, the big cube last |

The same age always gives the same ruin, so start each clip at the age the one before
ended with. `moon`, `eclipse`, `veil`, `procession`, `flood`, `squall`, `lament`, `shafts` and
`dust` also light what is behind the wall, where stones are gone. [`ruin.py`](ruin.py) holds the movement,
and `weather` in [`engine/main.glsl`](engine/main.glsl) the chips and cracks.

## The track in the cubes

The track itself can shake the wall, whatever effect is playing:

```toml
[[clips]]
effect = "ask"
bars = 3
ripple = 1.0  # each low thump sends a wave out from the big cube, through every cube
glitch = 0.7  # each high click knocks cubes apart for a blink. The louder it is, the more of them
```

Both are heard in the track, so rolls and stutters come through as they sound, and faint
hits do little. Where the drums play all the time, that can be too much. Then say when:

```toml
ripple_hits = "........x..x...."                  # 16 steps to a bar, like the kicks
glitch_hits = "........xxxx.... ................"
```

Without a track, they follow the clip's kicks and notes. Waves are lit in the second of
the clip's laser colours, and the pieces in both. While the wall is apart, the lasers draw the pieces.
A roll breaks it at most ten times a second. The movement is in [`jolts.py`](jolts.py), and the light is `jolt`
in [`engine/main.glsl`](engine/main.glsl). [`still-no.toml`](shows/still-no.toml) uses both.

## Old film

A show can play old film over its effects, timed in seconds of the track:

```toml
[[footage]]
at = 150.3
seconds = 30.2
source = "inauguration-1941"      # a name from `python footage.py`, or the path of your own film
from = 432                        # where to start in the film, in seconds
crop = [0.31, 0.07, 0.4, 0.5333]  # the part to use: left, top, width, height, 0 to 1
turns = 6                         # quarter turns of the big cube meanwhile
leak = [0, 0.4, 0.9]              # how far it gets out onto the wall, as it plays
```

It is on every face of the big cube. As `leak` rises, it smears over the stones next to it, and
whole stones carry pieces of it away, further when the voice is loud. With `on = "wall"` it
covers the wall instead, and `leak` is the share of the cubes that show it. `speed`, `level` and
`fade` (seconds) work as you would expect. To fit film to a voice, give `times` instead of
`from`: pairs of a second in the track and a second in the film.

The film is downloaded the first time, into `dist/footage`. It's all from the FDR Library and the
National Archives. The code is [`footage.py`](footage.py), and `projected` in
[`engine/main.glsl`](engine/main.glsl). [`still-no.toml`](shows/still-no.toml) uses it.

## The DJ

A DJ stands at a desk inside the big cube. The cube is hollow, and so are the cubes
under it, back to front. Its front is one thin white sheet, so with the projectors on it
looks like any other cube. The DJ shows through it when four small spotlights inside
flash on. Each cube is 18 inches, so the DJ (1.75 m) stands on the floor with the cube's top
2.26 m above it. The files count in units of 1.125 m, and Beam gets real metres.

```toml
[[clips]]
effect = "rooms"
bars = 8
dark_end = 0.25
reveal = "-2 1, -1 1, -0.25 1"  # a bar of the clip, then how many beats. Below 0 counts back from its end.
reveal_style = "black"
reveal_colour = [1, 0.12, 0.06]
dj = "headphones, -2 mix"       # a move, or a bar and a move, one after another. Leave it out for the usual one
```

| `reveal_style` | What the picture does |
|---|---|
| `frame` | Square frames run out from the big cube over the effect |
| `burst` | Rays of light shoot out from behind it |
| `black` | Everything goes dark but its outline |
| `halo` | A soft glow around it |

Unless a clip says otherwise, the DJ nods along with the beat, one hand on the headphones.
The moves are `mix`, `headphones`, `pump`, `arms_up`, `jump`, `clap`, `point` and `rise`.
Keep reveals short and rare, on build-ups, drops and breaks. Don't put one inside a
transition.

The sheet needs a Beam that lets projectors and lasers light see-through surfaces: the
`lux/see-through-surfaces` branch in `inc/Beam`. In any other Beam it is a dark hole.

In Beam, the DJ moves through Beam's developer port (9223), on the PC that runs
`play.py`. `launch.ps1` turns it on. Without it the DJ still shows, but stands still.

[`booth.py`](booth.py) holds the desk and spotlights, [`performer.py`](performer.py) the
body and its moves, and [`beam_stage.py`](beam_stage.py) puts them in Beam. The
spotlights use channels 7 to 22 of universe 1. `python build.py <show> --only dj` works
the DJ out again without drawing the videos.

## Make a new template

Copy a folder in `effects/` and rename it. The new name works in show files at once.

- `picture.glsl` is the light on the set. [`engine/shared.glsl`](engine/shared.glsl)
  explains what it can use, such as the kick, the breath and each cube's edges.
- `effect.py` holds its description, its settings and, if the cubes move, how they
  move. Each setting is also available in `picture.glsl` as a `uniform`. It can send
  more with `uniforms(now)`, and lists of points or cubes with `data(now)`.
- To draw behind the wall too, put `#define BEYOND` in `picture.glsl` and add
  `vec3 beyond(vec2 p, float t)`: the light at a spot of the flat picture where a stone is gone.

A laser look is one file in `looks/`, and a transition is one file in `transitions/`.

## Play from a Push

`push.py` plays the shows from an Ableton Push 2 emulator in a window beside Beam. It
needs [Rust](https://rustup.rs), and `inc/Beam` at the version this repository names:

```
git submodule update --init inc/Beam
python push.py shows/drive.toml
```

That opens Beam with the show, the player and the Push window. The first time, Rust
builds the emulator, which can take a few minutes. Without a show it opens the list of
shows. `--mute` leaves the music out, and `--no-beam` uses the Beam that is already
open. Close the Push window to end; Beam stays open.

| Control | Does |
|---|---|
| Play | Plays and pauses. With Shift, from the top |
| Stop Clip | Stops the show |
| Pads, **Clips** tab | Jump to a clip |
| Left, Right | The clip before, the next clip |
| Repeat | Stays in this clip |
| Quantize | Jumps wait for the next bar, or happen at once. Shift: this one at once |
| Touch strip | Goes to any bar when you let go |
| Tempo encoder | Goes a bar back or on |
| Encoders 1 to 8 | Levels: front, left and right projector, DJ light, lasers 1 to 4 |
| Buttons below the display | Turn each of those off and on |
| Master encoder, Master | Every level at once; everything back to full |
| Pads, **Lasers** tab | A laser look over the show's own. The first pad, or Delete, gives the show its lasers back |
| Bottom row, **Lasers** tab | While held: blackout, show the DJ, no video, no lasers |
| Mute | Blackout while held |
| Pads, **Shows** tab | Open another show. Grey ones have to be built first |
| Buttons 1 to 3 above the display | The tabs. Session, Note and Browse do the same |
| Buttons 5 to 8 above the display | Beam's front, audience, close and DJ cameras |

Don't run the show's `show.lux.yaml` at the same time: it sets the projector and laser
levels on every beat, so the two would fight.

For now it only works with the emulator. A real Push needs its USB display and MIDI
port added to `push.py`.

## Control

`play.py` listens for OSC on port 8010: `/cubes/play`, `/cubes/stop`,
`/cubes/projector` (0 to 1), `/cubes/laser` (0 to 1) and `/cubes/look` (0 for the
show's own, or a look's number in the table above, counting from 1).

It can also jump to a clip or a time, pause, loop, go dark and set each projector and
laser by itself, and in a [set](#play-a-set) it can go to a song. The top of `play.py` lists those addresses. Jumps move Beam's videos
through its developer port, so they only work with Beam on this PC.
