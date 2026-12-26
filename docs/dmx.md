# DMX output

Lux sends DMX in three ways. Mappings look the same for all of them.

| `adapter:` | Goes to | Use it for |
|---|---|---|
| `sacn` | Anything that takes sACN (E1.31) | Visualizers and network DMX boxes. The first choice when both ends support it. |
| `artnet` | Anything that takes Art-Net | Gear and LED controllers without sACN |
| `ola` | The [OLA](dev-setup.md#dmx-output-ola) daemon | USB DMX interfaces. OLA doesn't run on Windows. |

`examples/network-dmx.lux.yaml` runs with nothing else installed.

## In a show file

```yaml
devices:
  beam:  { adapter: sacn, universe: "1-10", send: "127.0.0.1" }
  stage: { adapter: sacn, universe: 1 }
  node:  { adapter: artnet, universe: 0, send: "192.168.1.50" }
mappings:
  - on: /midi/in/pads/note/36
    do:
      - { set: /dmx/out/beam/3/17, value: 255 }          # universe 3, channel 17
      - { emit: /dmx/out/stage/2, args: [255, 0, 128] }  # channels 2, 3 and 4
```

Leaving the universe out of the address means the device's first one.

| Setting | Default | |
|---|---|---|
| `universe` | `1` for sACN, `0` for Art-Net | A number, a range `"1-10"` or a list `"1-4, 7"` |
| `send` | `multicast` for sACN; required for Art-Net | An address, or a list of them. A port can follow: `"10.0.0.5:6454"`. |
| `interface` | chosen by the system | This computer's own address on the lighting network |
| `fps` | `40` | Most frames a second, 1 to 44 |
| `keepalive` | `0.8` | Seconds between repeats when nothing changes, 0.1 to 2 |
| `priority` | `100` | sACN only, 0 to 200. When two consoles send the same universe, the higher one wins. |
| `source_name` | `Lux <device>` | sACN only. The name receivers show. |

**Universe numbers** are the ones on the wire. sACN starts at 1. Art-Net starts
at 0, though some gear and software calls that one 1. If the wrong lights react,
try one higher or lower.

## Good to know

- **Multicast** needs no addresses, but the computer picks one network to send it
  on. If nothing arrives and it has several (Wi-Fi, Ethernet, virtual machines),
  set `interface`, or name the receiver in `send`. Prefer a cable: Wi-Fi handles
  multicast badly.
- **Art-Net** receivers aren't searched for. A broadcast address such as
  `"192.168.1.255"` reaches all of them, at the cost of loading the whole network.
- **Starting** a show sends every channel of its universes at zero until a mapping
  sets it.
- **Stopping** Lux doesn't black out. sACN receivers are told that the stream
  ended and then do what they are set to do. Art-Net has no such message, so
  lights usually hold the last look. Set the channels to 0 first if you want dark.
- If an adapter crashes and restarts, it carries on with the values it had.
- Each device in a show is a separate sACN source. Don't send one universe from
  two of them.

Not supported: receiving DMX, finding Art-Net nodes, synchronised frames across
universes, RDM and IPv6.
