# Lux Device Protocol (LUXP) — Specification v0.1

**Status:** Draft (Phase 5) · **Applies to:** all custom Lux hardware — controllers
(Teensy, ESP32, nRF), fixture driver boards, and any future node.

Goal: one discovery mechanism, one identity model and one message format so any
custom device can join a Lux show without bespoke glue on either side.

---

## 1. Design goals

1. **One spec, several transports.** The message format is transport-agnostic;
   discovery and addressing adapt per transport.
2. **Deterministic latency over throughput.** Control messages are small
   (≤ 255-byte payloads typical); fixed binary headers, no parsing ambiguity.
3. **Fail visible.** Devices that go silent are detected within a bounded
   time and Lux drops their outputs to a defined safe state (see §7).
4. **Implementable on small MCUs.** No dynamic allocation, no floating point in
   the core format, little-endian throughout, single struct definitions.

## 2. Transports

| Transport | Used by | Addressing | MTU guidance |
|---|---|---|---|
| USB CDC / USB-MIDI | Teensy, ESP32-S2/S3 | Fixed USB port; device announced on connect | Packets per message, no framing needed beyond header |
| UDP over Wi-Fi | ESP32 | IPv4 unicast; discovery via broadcast (§3) | One message per datagram; keep ≤ 1200 bytes |
| ESP-NOW | ESP32 (low latency, no AP) | 6-byte MAC peer addresses | One message per frame, ≤ 250 bytes |
| BLE-MIDI (BLE 5) | nRF52, ESP32-C3 | GATT MIDI-BLE service; identity via advertisement | MIDI-BLE timestamping wraps LUXP control messages (§6.4) |

Transports may be combined (e.g. ESP-NOW for control, USB for firmware update).

## 3. Discovery

### 3.1 UDP/IP (Wi-Fi)

- Lux listens on UDP port **0x1C5C (7260)** — mnemonic: "LUXC".
- A device that joins the network sends a `DISCOVER`-triggered `ANNOUNCE`
  broadcast to `255.255.255.255:7260` (and to the link-local subnet broadcast)
  every 5 s for the first 30 s, then every 30 s, and immediately whenever it
  renews a DHCP lease or reconnects.
- Lux may also poll: `DISCOVER` broadcast; every device responds with a
  unicast `ANNOUNCE` after a random delay of 0–250 ms (collision avoidance).

### 3.2 USB

On enumeration the host sends `HELLO` over the CDC/MIDI port; the device replies
with `ANNOUNCE`. No broadcast is needed.

### 3.3 ESP-NOW / BLE

- ESP-NOW: devices listen on the well-known Lux ESP-NOW channel (default **6**)
  and respond to a broadcast `DISCOVER` with a unicast `ANNOUNCE`.
- BLE: the peripheral name MUST start with `LUX-` followed by the short id
  (§4.2), e.g. `LUX-FOOT1`. Full identity is read from the `ANNOUNCE`
  characteristic after connection.

## 4. Identity

### 4.1 Device UUID

Every device carries a stable 16-byte UUID (factory-written into flash/EEPROM;
may be derived from the MCU's unique ID with a Lux namespace hash). The UUID
never changes, regardless of transport or address.

### 4.2 Short id

A human-friendly 4–8 character name (`FOOT1`, `SENS2`) set once by the operator
(via `CONFIG_SET`, stored in flash) and used in patch files, logs and the BLE
name. Lux patches devices by UUID; the short id is a label.

### 4.3 Identity fields (carried in `ANNOUNCE`)

| Field | Size | Notes |
|---|---|---|
| uuid | 16 B | stable identity |
| short_id | 8 B | zero-padded ASCII label |
| device_type | 1 B | enum: `0x01` foot controller, `0x02` instrument sensor, `0x03` fixture driver, `0x04` fader/encoder surface, `0x7F` generic |
| hw_rev | 1 B | hardware revision |
| fw_ver | 3 B | semver-ish: major.minor.patch |
| caps | 4 B | capability bitmask (§5.4) |
| transport | 1 B | `0x01` USB, `0x02` UDP, `0x03` ESP-NOW, `0x04` BLE |

## 5. Message format

### 5.1 Frame header (12 bytes, little-endian)

```c
typedef struct {
    uint8_t  magic[4];   // 'L','U','X','P' (0x4C 0x55 0x58 0x50)
    uint8_t  version;    // protocol version, currently 0x01
    uint8_t  type;       // message type (§5.3)
    uint8_t  flags;      // bit0 RELIABLE, bit1 REPLY, bit2 BROADCAST
    uint8_t  reserved;   // 0x00
    uint16_t seq;        // per-direction rolling sequence number
    uint16_t length;     // payload length in bytes (0..4096)
    uint32_t crc32;      // CRC-32 (IEEE) of header-from-type onward + payload
} luxp_header_t;
```

Rules:

- Receiver MUST validate magic, version and crc32; invalid frames are dropped
  and counted (count exposed in `STATUS`, §5.3).
- `flags.RELIABLE` marks messages that require an ack (`ACK`/`NACK` with the
  sender's seq). Unacked RELIABLE messages are retransmitted up to 3 times with
  50/150/450 ms backoff; after that the sender raises a link error.
- Non-RELIABLE messages (control streams, heartbeats) are fire-and-forget;
  sequence gaps are tolerated.

### 5.2 Endianness and versioning

All multi-byte fields are little-endian. `version` in the header lets the host
and device disagree gracefully: a mismatch triggers `ANNOUNCE` re-exchange and
the device is flagged incompatible (shown in the operator UI), never assumed.

### 5.3 Message types

| Type | Name | Direction | Payload |
|---|---|---|---|
| 0x01 | `DISCOVER` | host → device | empty |
| 0x02 | `ANNOUNCE` | device → host | identity fields (§4.3) |
| 0x03 | `HELLO` | host → device | host protocol version + show epoch (§7) |
| 0x04 | `ACK` | receiver → sender | echoed seq |
| 0x05 | `NACK` | receiver → sender | echoed seq + error code |
| 0x06 | `HEARTBEAT` | both | uptime ms (u32), link rssi/quality (u8) |
| 0x10 | `CTRL_EVENT` | device → host | control input (§5.4) |
| 0x11 | `CTRL_STATE` | host → device | LED/pad/display output state (§5.4) |
| 0x12 | `CTRL_MAP` | host → device | persistent control mapping slot write |
| 0x20 | `DMX_FRAME` | host → fixture driver | universe slice: universe u16, start u16, count u16, slots |
| 0x21 | `SENSOR_DATA` | device → host | sensor id u8, type u8, timestamp u32, samples |
| 0x30 | `CONFIG_GET` | host → device | config key u16 |
| 0x31 | `CONFIG_SET` | host → device | key u16, value |
| 0x32 | `STATUS` | device → host | error counters, battery, temperature |
| 0x33 | `TIME_SYNC` | host → device | host clock ms (u64), round-trip measured via `REPLY` flag |
| 0x40 | `REBOOT` / `BOOTLOAD` | host → device | magic + image CRC for `BOOTLOAD` |

### 5.4 Control payload (`CTRL_EVENT` / `CTRL_STATE`)

One event per message element, fixed 8-byte items so a host can batch N items:

```c
typedef struct {
    uint8_t  source;     // control index on the device (pad/encoder/pedal id)
    uint8_t  kind;       // 0x01 momentary, 0x02 toggle, 0x03 analog(14-bit),
                         // 0x04 encoder delta (int8), 0x05 encoder push
    uint8_t  value_lo;   // little-endian 16-bit value (0..16383 for analog)
    uint8_t  value_hi;
    uint8_t  flags;      // bit0: state change vs. periodic resync
    uint8_t  reserved[3];
} luxp_ctrl_item_t;
```

`CTRL_STATE` (host → device) uses the same item shape to drive LEDs, pad
colours and simple display pages; rich display content (Push-2-style pages) is
out of scope for v0.1 and will be a separate display message type.

### 5.5 Time sync

`TIME_SYNC` uses the NTP-style offset exchange (t1 sent, t2 echoed, t3 reply):
`offset ≈ ((t2−t1)+(t3−t4))/2`. Devices stamp `SENSOR_DATA` and high-rate
inputs with the synced clock so the core can place them on the master clock
timeline. Accuracy target: ±1 ms on Wi-Fi/USB, ±5 ms on BLE.

## 6. Firmware obligations (any conformant device)

1. Answer `DISCOVER` with `ANNOUNCE` on all transports it supports.
2. Send `HEARTBEAT` every 1 s (Wi-Fi/ESP-NOW) or on request (USB/BLE).
3. Apply the safe-state behaviour of §7 within 100 ms of deciding the link is
   dead, and never emit stale control state after reconnection until a fresh
   `CTRL_STATE` arrives.
4. Persist `short_id`, `CTRL_MAP` slots and config writes to flash with a
   wear-levelled write (writes are rare; a simple counter-bounded slot is fine).
5. Report `STATUS` every 10 s when polled-capable (battery %, temperature,
   dropped-frame counters).

## 7. Show epoch and safe state

`HELLO` carries a **show epoch** — a counter the core increments each time it
starts a show or resets control state. A device that sees a new epoch clears
its cached mappings and LED state. If a device misses heartbeats for
**3 s** (Wi-Fi/ESP-NOW) or **1 s** (USB), the host marks it offline and:

- fixture-driver outputs go to the fixture's defined blackout/safe look;
- controller inputs are ignored (last-value hold is NOT applied to show state);
- the operator UI flags the device.

A device that goes dark MUST, on its own side, drop any local outputs (LED
feedback, driver pass-through) if it has not heard `HEARTBEAT`/`HELLO` for the
same timeouts — "goes dark reliably" is a requirement both directions.

## 8. Open questions (to resolve against real hardware in later P5 tasks)

- ESP-NOW channel negotiation when multiple Lux rigs share a venue.
- Whether `DMX_FRAME` should instead reuse the existing Art-Net/sACN path for
  fixture drivers, with LUXP only handling control devices.
- Display page format for rich screens (post-v0.1).
- Firmware-update block size and scratch layout per MCU family.
