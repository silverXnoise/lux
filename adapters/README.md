# adapters/

Device bridges that live **outside** the Rust core: Max for Live devices,
AbletonOSC configs, helper scripts. Adapters that run inside the core live in
`core/lux-core/src/adapters/`.

- [laser-bridge/](laser-bridge/README.md): C++ program that connects Lux to
  laser controllers through Libera.
