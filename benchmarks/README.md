# GF(2^13) mod 0x201B Bit-Sliced SIMD Micro-Benchmark Bundle

Preliminary single-host, single-compiler (`gcc 12.2.0 -O3`, Intel Xeon Platinum 8481C) bit-sliced SIMD micro-benchmark artifacts for Classic McEliece `GF(2^13) mod 0x201B` multiplier circuits.

## Contents
- `run_simd_bench.py`: Generates straight-line AVX2 (`__m256i`, 256-way) and AVX-512 (`__m512i`, 512-way) C harnesses, verifies every compiled function against scalar `GF(2^13) mod 0x201B` reference multiplication, runs `rdtscp` throughput & chained-latency measurements, and parses `objdump -d` instruction/stack/`vpternlog` counts.
- `session1_15trials.json`: First session raw summary (15 trials x 40,000 calls, median + static instruction/stack/`vpternlog` counts).
- `session2_25trials.json`: Second session raw distribution (25 trials x 40,000 calls, min/Q1/median/Q3/max/IQR for throughput and chained latency).
- `environment.txt`: Exact kernel, `gcc --version`, `lscpu` flags, and compilation commands.

## Units & Caveats
- Timing units are **constant-rate reference TSC ticks** (`rdtscp`), not core clock cycles.
- Divide per-call ticks by SIMD width (`256` for AVX2, `512` for AVX-512) for normalized ticks per single multiplication.
- Single cloud VM CPU, single compiler (`gcc 12.2.0 -O3`), isolated multiplication kernel (not end-to-end Classic McEliece keygen/encap/decap).
