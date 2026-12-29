# Live Music Performance Automation System Architecture

## Overview
This document describes the architecture for a live music performance application that provides tools for performers to plan, arrange, trigger, automate, track, synchronize, and mix between audio/video sources, interface with hardware (including MIDI), and integrate with Ableton Live using Ableton Link.

The system will focus on **automated triggering of audio samples/effects based on performance cues** as the primary user requirement.

## Core Components

### 1. Central Synchronization Engine
- Uses Ableton Link library from `inc/link/` for time synchronization across all components
- Maintains a shared timeline with beat, tempo, and phase information
- Provides timing reference for all trigger operations
- Supports both local standalone operation and network-synchronized multi-device setups

### 2. Trigger Source Manager
- Modular plugin system supporting multiple input sources:
  - MIDI (via MIDIMonster backend)
  - OSC (via MIDIMonster backend)
  - Ableton Link (direct integration)
  - Hardware controllers (MIDI, HID via MIDIMonster)
- Real-time cue detection with configurable sensitivity thresholds
- Timestamping of all incoming cues with high precision

### 3. Sample Library Manager
- Database for organizing audio/video samples and effects
- Metadata tagging system including:
  - Cue points (start/end times, loop points)
  - Trigger conditions (MIDI note, OSC message, tempo-based triggers)
  - Performance context tags (e.g., "intro", "verse", "chorus", "outro")
  - Technical metadata (sample rate, format, duration)
- Integration with Ableton Live browser for sample management

### 4. Trigger Processing Pipeline
- Real-time signal processing chain:
  ```
  [Input Source] → [Cue Detection] → [Timing Synchronization] 
    → [Condition Evaluation] → [Sample/Effect Activation] → [Output]
  ```s
- Support for complex trigger conditions (AND/OR logic across multiple sources)
- Priority system for handling conflicting triggers

### 5. Ableton Live Integration Layer
- Dual integration approach:
  - **Ableton Link** (from `inc/link/`) for timing synchronization
  - **Ableton MCP Server** (from `inc/ableton-mcp/`) for direct control of clips, tracks, and devices
- API for triggering Ableton Live scenes/clips based on performance cues
- Support for remote control of Ableton parameters via MIDI/OSC

### 6. Hardware Abstraction Layer (HAL)
- Unified interface for different hardware controllers:
  - MIDI interfaces (via MIDIMonster backend)
  - HID devices (keyboards, mice, gamepads via MIDIMonster evdev/wininput backends)
  - Lighting consoles (ArtNet/sACN via MIDIMonster)
- Plugin-based architecture for supporting new hardware types

### 7. User Interface (UI) Components
- **Cue Editor**: Visual timeline for creating and editing trigger conditions
- **Sample Library Browser**: Searchable interface with metadata filtering
- **Performance Dashboard**: Real-time visualization of:
  - Current tempo/beat position
  - Active triggers/samples playing
  - Hardware input status
  - Network synchronization status
- **Setup Wizard**: Guided configuration for different performance scenarios

## Technology Stack
### Existing Libraries (inc/ directory):
1. **Ableton Link** (`inc/link/`): Core timing synchronization
2. **MIDIMonster** (`inc/midimonster/`): Protocol translation and hardware integration
3. **Ableton MCP Server** (`inc/ableton-mcp/`): Ableton Live control API

### Additional Required Components:
- Audio engine (e.g., PortAudio, JACK) for sample playback
- Database (SQLite or embedded NoSQL) for sample library management
