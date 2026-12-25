# Lasers

Lux drives RGB galvo lasers through [Libera](https://github.com/sebleedelisle/libera-laser).
It works with Ether Dream, Helios, LaserCube, IDN and LightSpace Net
controllers. Why it is built this way: [ADR 0004](adr/0004-laser-output.md).

## Before you use a real laser

Show lasers can blind people and start fires. The limits below catch mistakes
in a show file. They do **not** make a show safe, and nothing here has been
tried on real hardware yet.

- Use a projector with an interlock, a key switch and its own scan-fail
  protection, and keep an emergency stop that cuts power within reach.
- Never point beams where people, aircraft, cameras or reflective surfaces
  could catch them. Check your local rules for laser shows.
- Start at the lowest brightness, aimed at a wall you control.

## Try it without a laser

1. Build the bridge once: [adapters/laser-bridge](../adapters/laser-bridge/README.md).
2. Start the simulated laser and open <http://127.0.0.1:8088>:
   ```sh
   cargo run -p lux-laser-sim
   ```
3. In a second terminal, run the example:
   ```sh
   cargo run -p lux -- run examples/laser-shapes.lux.yaml
   ```

You should see a ring, a spinning star and a turning wave.

## Use a real controller

`cargo run -p lux -- lasers` lists what Libera can find, with name, type, id
and address. Put the name or id in the show file. `auto` works when there is
only one. `examples/laser-pads.lux.yaml` arms while you hold a pad.

```yaml
devices:
  beam:
    adapter: laser
    controller: auto
    max_brightness: 0.1
    zone: [-1, 0, 1, 1]
    layers:
      ring: { shape: circle, size: 0.4, y: 0.5, color: [0, 1, 0] }
```

| Setting | Default | Meaning |
|---|---|---|
| `controller` | `auto` | Name or id from `lux lasers` |
| `max_brightness` | `0.1` | Ceiling for each colour, 0 to 1 |
| `zone` | `[-1, -1, 1, 1]` | Where light may go: left, bottom, right, top |
| `rate` | `30000` | Points a second. Stay within the scanner's rating |
| `fps` | `60` | New frames a second |
| `latency_ms` | `50` | Buffering. Raise it if Wi-Fi drops out |
| `scanner_sync` | Libera's (2) | Colour delay in tenths of a millisecond. Adjust it if line ends look clipped |
| `allow_static_beams` | `false` | Allow beams that stand still and very small pictures |
| `audio` | `false` | Also look for sound cards wired to a laser |
| `bridge` | found automatically | Path to `lux-laser-bridge`; `LUX_LASER_BRIDGE` works too |

Each layer takes `shape` (`line`, `circle`, `polygon`, `star`, `wave`, `path`),
`size`, `x`, `y`, `rotate` (degrees), `spin` (turns a second), `sides`, `color`
(red, green, blue), `level`, and for `path` its `points` and `closed`. Positions
run from -1 to 1 with 0,0 in the centre.

## The planned controller: ILDAWaveX16V2

Lux will use our fork of
[ILDAWaveX16V2](https://github.com/silverXnoise/ILDAWaveX16V2)
(`inc/ILDAWaveX16V2`), a board that drives any projector with a standard ILDA
input. Lux reaches it through Libera as an Ether Dream. Its network code works
with Lux in a test on a computer. None of this has been tried on a board yet.

The designer offers it through
[PCBWay](https://www.pcbway.com/project/shareproject/ILDAWaveX16_V2_StanleyProjects_com_46b9b287.html),
bare or assembled, but does not let others download the board layout. Changing
the board itself means reworking a finished one, or a new design from the
schematic.

The board's designer sells it through
[PCBWay](https://www.pcbway.com/project/shareproject/ILDAWaveX16_V2_StanleyProjects_com_46b9b287.html),
bare or assembled, but doesn't let others download the board layout. Changes to
the board itself therefore mean reworking a finished one, or a new design from
the schematic.

Set these on the board's web page:

- **Use the wired network.**
- **Scanner rating:** set the limit to what the scanners can do at the angle you
  use. The default is 30,000 points a second. Lux follows the limit.
- **Protocols:** leave Ether Dream on. Turn IDN and ILW off, because a board
  that offers two network protocols can be listed twice, and then
  `controller: auto` won't pick one.
- **Colour shift:** use the board's Colour Shift pattern to line up colours.

Know these limits until the fork is changed (#59):

- **No arm switch or emergency stop on the board.** The projector needs its own
  key switch, emergency stop, interlock and scan-fail protection.
- **The interlock wires are joined on the board**, so it can't open the
  projector's interlock loop. The shutter signal always says open.
- **If the output chip hangs, the last point can stay lit.** The board has no
  watchdog. When data simply stops, it does go dark.
- **Don't use its web page during a show.** File playback and test patterns can
  mix with Lux's picture, and the page has no password.

## Control it from the show

Under `/laser/out/<device>/`:

| Address | Values |
|---|---|
| `arm` | `1` or `0`. Nothing lights up until this is 1 |
| `blackout` | `1` or `0`. Stays armed, sends no light |
| `brightness` | 0 to 1, within `max_brightness` |
| `<layer>/<setting>` | Any layer setting except `points` and `closed`, plus `position` (x y) |

Lux reports `connected`, `armed` and `status` under `/laser/in/<device>/`.

## When output stops

| What happens | Result |
|---|---|
| `arm 0` | Dark once the buffer empties, about `latency_ms`, and disarmed |
| Controller drops off | Disarmed. It reconnects by itself but stays dark until armed |
| Lux stops, crashes or is killed | The bridge disarms and exits |
| The bridge crashes | Lux restarts it, disarmed |
| Lux freezes | Dark after 100 ms, disarmed after 1 s |
| The beam stands still for 1 ms | That part goes dark |
| Something draws outside `zone` | That part goes dark |

If the Lux computer or the network fails, what happens next is up to the laser
controller. That is one reason the projector needs its own protection.

## Lasers far from the Lux computer

USB lasers need a computer nearby. Run
[Libera Link](https://github.com/sebleedelisle/libera-link) there: it offers
them on the network and `lux lasers` lists them, usually with a name starting
with `LL`. Use a wired network. If the laser is a network controller itself, it
shows up twice. Pick the `LL` entry by name, because the two can share an id.
