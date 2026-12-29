# Push 2 emulator

An Ableton Push 2 on screen: all its pads, buttons, encoders, lights, touch strip and
display, in a window of its own. Use it to build and test Push 2 control without the
hardware. To play the cube-wall shows in Beam with it, see
[Play from a Push](../../visualizer/cube-wall/README.md#play-from-a-push).

```
cargo run --release -p lux-push2-sim
```

The window is Edge or Chrome without tabs or an address bar. With `--no-window`, open
http://127.0.0.1:8092 in any browser instead.

## Use the controls

| Control | Mouse | Keyboard |
|---|---|---|
| Pad | Press. Lower on the pad is harder; hold and move for aftertouch | |
| Button | Press. Right-click keeps it down, for Shift and other combinations | Space = Play, Esc = Stop Clip, arrows, Shift |
| Encoder | Drag up or down, or scroll. Touching it counts as a touch | |
| Touch strip | Drag | |

**Pad names** writes on the pads what the connected program says they do. A real Push
has nowhere to show that. **MIDI log** lists every message in both directions.

## Use it from a Lux show

Give the `midi` adapter the emulator's address in place of a port name:

```yaml
devices:
  push: { adapter: midi, port: "tcp://127.0.0.1:9202" }
```

Pads, buttons and encoders arrive at `/midi/in/push/…`, and `/midi/out/push/…` sets the
lights, as with the real one. For the real Push, change `port` back to `"Push 2"`.
Add `/user` to the address for the Push's User port.

## Use it from another program

Connect to TCP port 9202, on this PC only. Every packet, either way, is one byte for its
kind, four for its length (big-endian), then the body:

| Kind | Body | Direction |
|---|---|---|
| 1 | One MIDI message, Live port | both |
| 2 | One MIDI message, User port | both |
| 3 | One display frame, exactly as USB takes it: the 16-byte header and 327,680 bytes | to the Push |
| 4 | Captions as JSON: `note`, `cc`, `encoder` and `strip`, each number to text | to the Push |

`GET http://127.0.0.1:8092/state.json` gives the lights and settings, for tests.

## How close it is

It follows Ableton's
[Push 2 MIDI and display manual](https://github.com/Ableton/push-interface):
messages, light animations in time with MIDI clock, the palette, touch strip modes,
aftertouch modes, Live and User mode, and the display going dark after two seconds
without a frame. What differs:

- The manual doesn't list every colour of the palette that a Push starts with, so some
  of those are close guesses. Colours a program sets itself are exact.
- It isn't a USB or MIDI device, so Ableton Live can't see it.
- Pad sensitivity settings are accepted but change nothing.
