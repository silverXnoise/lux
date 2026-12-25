# lux-laser-bridge

The program Lux starts to talk to a laser controller. It links
[Libera](https://github.com/sebleedelisle/libera-laser) (MIT licence), which
CMake downloads at a pinned commit. How to use lasers: [docs/lasers.md](../../docs/lasers.md).

## Build

You need CMake 3.18 or newer, Git and a C++17 compiler. On Windows that is
Visual Studio 2022 with "Desktop development with C++". On Debian or Ubuntu
also run `sudo apt install libusb-1.0-0-dev`, and on macOS `brew install libusb`.

From the repository root:

```sh
cmake -S adapters/laser-bridge -B target/laser-bridge -DCMAKE_BUILD_TYPE=Release
cmake --build target/laser-bridge --config Release --parallel
```

Lux finds it there when you run Lux from the repository root. Otherwise put it
next to the `lux` program, or set `LUX_LASER_BRIDGE` to its path. On Windows,
keep `libusb-1.0.dll` in the same folder.

## Messages

Lux writes binary messages to stdin: `L` `X`, a type byte, a zero byte, the
payload length as a little-endian uint32, then the payload.

| Type | Payload |
|---|---|
| `F` | A frame: x, y, red, green, blue as little-endian float32 for each point |
| `A` | One byte: 1 arms, 0 disarms |

The bridge writes one JSON object per line to stdout: `hello`, `waiting`,
`controller`, `connected`, `armed`, `status`, or `list` with `--list`. Lines
that aren't JSON come from driver libraries and are ignored. Closing stdin
disarms the laser and ends the program.
