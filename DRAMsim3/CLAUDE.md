# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Building

CMake out-of-source build (recommended):
```bash
mkdir build && cd build
cmake ..
make -j4
```

This produces `build/dramsim3main` executable and `libdramsim3.so` shared library in the project root.

**Build variants:**
```bash
cmake .. -DTHERMAL=1   # Enable thermal simulation (requires BLAS, OpenMP, SuperLU)
cmake .. -DCMD_TRACE=1  # Enable DRAM command trace output
cmake .. -DADDR_TRACE=1 # Enable address trace output
```

Thermal build requires SuperLU built separately:
```bash
git submodule update --init
cd ext/SuperLU_MT_3.1 && make lib
```

Fallback Makefile (no CMake):
```bash
make   # produces libdramsim3.so and dramsim3main.out
```

## Running

```bash
# Random traffic stream
./build/dramsim3main configs/DDR4_8Gb_x8_3200.ini --stream random -c 100000

# Trace-based simulation
./build/dramsim3main configs/DDR4_8Gb_x8_3200.ini -c 100000 -t tests/example.trace

# Redirect output
./build/dramsim3main configs/DDR4_8Gb_x8_3200.ini --stream random -c 100000 -o /tmp/output/
```

## Testing

```bash
cd build
make dramsim3test   # builds and immediately runs tests
```

Tests use the Catch framework and are in `tests/`. Do NOT use `make test` — it won't rebuild updated test files.

## Architecture

DRAMsim3 is a cycle-accurate DRAM simulator. The main simulation loop ticks each channel's controller forward one cycle at a time.

**External API (for integrating with CPU simulators):**
- `src/dramsim3.h` — public header exposing `MemorySystem`
- `src/memory_system.h/.cc` — `MemorySystem` wraps either `JEDECSystem` or `HMCMemorySystem`; call `AddTransaction(addr, is_write)` and `ClockTick()` each cycle; results delivered via registered read/write callbacks

**Core simulation components:**
- `configuration.cc` — Parses `.ini` config files via `inih`; the `Config` object holds all timing, power, and system parameters
- `dram_system.cc` — `BaseDRAMSystem` base class; `JEDECSystem` manages multiple channels, each with its own `Controller`
- `controller.cc` — Per-channel FR-FCFS memory controller; holds a transaction queue and command queue, issues DRAM commands
- `command_queue.cc` — Per-bank or per-rank FIFO queues; determines which commands can issue each cycle
- `bankstate.cc` — Bank state machine (Closed/Open/Refresh states), enforces timing constraints
- `channel_state.cc` — Tracks bus occupancy and channel-level timing
- `refresh.cc` — Generates refresh commands (per-rank or per-bank)
- `timing.cc` — Initializes timing constraint tables from `Config`
- `hmc.cc` — HMC-specific system: translates HMC packets to DRAM transactions, models crossbar
- `cpu.cc` — Three front-end drivers: `RandomCPU`, `StreamCPU`, `TraceBasedCPU`
- `simple_stats.cc` — Statistics collection (JSON and text output, epoch-based)

**Supported protocols:** DDR3, DDR4, LPDDR3, LPDDR4, GDDR5, GDDR5X, GDDR6, HBM, HBM2, HMC

**Config files:** `configs/` directory contains `.ini` files for each protocol variant. Key sections: `[dram_structure]`, `[timing]`, `[power]`, `[system]`.

**Address mapping:** Controlled by `address_mapping` string in config (e.g., `"rorabgbachco"` = row, rank, bank group, bank, channel, column). The `Config::AddressMapping()` method decodes physical addresses.

**Output:** JSON stats (`dramsim3.json`, `dramsim3epoch.json`) and text stats. Visualize with `scripts/plot_stats.py`.

## Gem5 Integration

Use `--mem-type=dramsim3 --dramsim3-ini=configs/DDR4_4Gb_x4_2133.ini`. Requires a forked Gem5 at `dramsim3` branch.
