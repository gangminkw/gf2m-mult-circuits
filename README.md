# gf2m-mult-circuits

Verified fan-in-2 `{AND, XOR}` **standard polynomial-basis** (`{1, x, ..., x^{m-1}}`) multiplier circuits for:

- **$\text{GF}(2^{12}) \bmod (x^{12} + x^3 + 1)$ (`0x1009`, Classic McEliece `mceliece348864`)**: **207 gates** (`81 AND + 126 XOR`), **depth 7**, AND depth 1.
- **$\text{GF}(2^7) \bmod (x^7 + x^3 + 1)$ (`0x89`)**: **81 gates** (`32 AND + 49 XOR`), **depth 6**, AND depth 1.

Both circuits are upper-bound constructions obtained via local search / heuristic linear-layer synthesis. **No global optimality or unrestricted total-gate lower bound is claimed** (and tower/composite-basis multipliers or richer gate sets such as `XNOR`/`MUX` are outside this model).

Public SHA-256 timestamp (GitHub Gist, 2026-12-19):
`https://gist.github.com/gangminkw/b7238116ce011f328f13ab23776c1df3`

## Summary & Comparisons

All comparisons below are in the **standard polynomial basis** and **2-input `{AND, XOR}`** gate model (fan-out free, cost 1 per gate):

| Field | Modulus | Prior published circuits | Ours (`total = AND + XOR`) | Depth (AND depth) | Output depths | Layered floor |
|---|---|---|---|---|---|---|
| $\text{GF}(2^{12})$ | $x^{12}+x^3+1$ (`0x1009`) | VerifyHash `gf4096_1230_207_d7.slp` (2026-12-11, DOI `10.5281/zenodo.25080640`): **207** (`81 + 126`), depth **7** (3 outputs at d6, avg 6.75); Jain (Oct 2026) `final_f12.slp`: 210 (`78 + 132`), depth 17 | **207** (`81 + 126`) | **7** (1) | `[7, 6, 6, 7, 6, 6, 7, 6, 6, 7, 7, 7]` (6 outputs at d6, avg 6.50) | 207 |
| $\text{GF}(2^7)$ | $x^7+x^3+1$ (`0x89`) | Jain (Oct 2026) `final_f73_d6.slp`: 83 (`32 + 51`), depth 6; CMT (2010) `slp_730.txt`: 85 (`40 + 45`), **depth 5** | **81** (`32 + 49`) | **6** (1) | `[6, 5, 6, 6, 6, 6, 6]` | 81 |

Both circuits match the best published **unreduced** binary polynomial multiplier gate counts ($M(12) = 207$ of Find–Peralta 2019; $M(7) = 81$ of Bernstein 2009 / Find–Peralta 2019), absorbing modular reduction at `+0` net gate overhead, and sit directly on Swapnil Jain's Section 3.1 layered floor heuristic (`2K - m + d(alpha) + d(beta) + d(W)`).

## Provenance, Trade-offs, and Depth Lower-Bound Scope

- **$\text{GF}(2^{12})$ (`0x1009`, 207 gates, depth 7 — matches prior art)**:
  - **Prior art**: [`verifyhash/gf2m-multipliers`](https://github.com/verifyhash/gf2m-multipliers) (`circuits/gf4096_1230_207_d7.slp`, committed **2026-12-11**, Zenodo DOI `10.5281/zenodo.25080640`) already published a `207 = 81 AND + 126 XOR, max depth 7` circuit for `0x1009` (`[7, 7, 6, 7, 7, 7, 7, 6, 6, 7, 7, 7]`, 3 outputs at depth 6, mean depth `6.75`). Our circuit is an **independent reproduction** of the same `(207 gates, max depth 7)` metric with a slightly lower per-output depth profile (`6` outputs at depth 6, mean depth `6.50`).
  - **Provenance**: Reuses the 81-AND product set of Find and Peralta (2019) (`s_12_m_6.opt.rem`, 2-level Karatsuba over `3 x 3` schoolbook blocks: 30 top XORs + 81 ANDs), merges the `0x1009` modular reduction into the `12 x 81` output map, and synthesizes/rebalances the bottom layer in 96 XORs at depth 7.
  - **Trade-off**: Compared to `final_f12.slp` (210 = 78 AND + 132 XOR, depth 17), this achieves **-3 total gates** and **-10 depth**, with a **+3 AND / -6 XOR** trade-off. Where multiplicative complexity (AND count) is the primary metric, `final_f12.slp` uses 3 fewer AND gates (78 vs 81).
  - **Depth-6 impossibility (this decomposition only)**: The 81 AND bilinear forms have full $\mathbb{F}_2$-rank (`81/81`) and every AND gate attains its theoretical minimum arrival depth. Output `C11` uniquely sums 24 products (`9` at depth 1, `12` at depth 2, `3` at depth 3), yielding a depth-6 Kraft sum of `9/32 + 12/16 + 3/8 = 45/32 = 1.40625 > 1` (`C0` and `C10` also have `9/8 = 1.125 > 1`). Depth 6 is therefore impossible for **this fixed 81-AND bilinear decomposition + 2-input XOR post-layer** (this does not rule out depth 6 for other decompositions of `0x1009`).

- **$\text{GF}(2^7)$ (`0x89`, 81 gates, depth 6)**:
  - **Provenance**: Uses a **distinct 32-AND bilinear product set** (`18/32` product overlap with `final_f73_d6.slp`, corresponding to the dual `3 + 4` split rather than `4 + 3`), lowering the layered floor from 83 to 81 (14 top XORs + 32 ANDs + 35 bottom XORs).
  - **Pareto comparison**: Saves **-2 XORs** (81 vs 83) over `final_f73_d6.slp` at the same 32 ANDs and max depth 6. Against CMT (2010) `slp_730.txt` (`85 = 40 AND + 45 XOR`, **depth 5**), it saves **-4 total gates** (-8 ANDs) at +1 depth, so `(85, depth 5)` and `(81, depth 6)` are both Pareto-optimal on the size–depth front.
  - **Depth-5 impossibility (this decomposition only)**: The 32 AND bilinear forms have full $\mathbb{F}_2$-rank (`32/32`) and every AND gate attains its theoretical minimum arrival depth. Output `C5` uniquely sums 9 products (`3` at depth 1, `4` at depth 2, `2` at depth 3), yielding a depth-5 Kraft sum of `3/16 + 4/8 + 2/4 = 19/16 = 1.1875 > 1`. Depth 5 is therefore impossible for **this fixed 32-AND bilinear decomposition + 2-input XOR post-layer** (whereas depth 5 is achieved with 40 ANDs / 85 gates by CMT `slp_730.txt`).

## Repository Layout

- `nist_slp/` — Strict NIST (`usnistgov/Circuits`) SLP format (no trailing periods) and standalone Python 3 (stdlib-only) verifiers:
  - `gf4096-12-3-0-mult-207g-d7.slp`
  - `gf128-730-mult-81g-d6.slp`
  - `verify_mceliece_gf12.py` — strict NIST parser, irreducibility check, syntactic + semantic (ANF) duplicate check, exact symbolic ANF verification, exhaustive 16,777,216-pair bit-sliced check, exact symbolic single-gate fault injection, 12 must-fail mutant controls, and 81-AND rank + `C11` depth-6 Kraft proof check.
  - `verify_slp.py` — same checks for $\text{GF}(2^7)$ (exhaustive 16,384 pairs scalar + log/antilog check) plus 32-AND rank + `C5` depth-5 Kraft proof check.
  - `SHA256SUMS`
- `pr_contrib/` — Ready-to-submit contribution files formatted for [`Swapnil-jain/gf2m-circuits`](https://github.com/Swapnil-jain/gf2m-circuits) (`multipliers/contrib/`, leaving committed paper files untouched):
  - `circuits/f12_d7.slp`, `circuits/f73_d6.slp` (canonical `circuit.py` infix SLP format)
  - `verify/f12_d7.txt`, `verify/f73_d6.txt` (outputs of `multipliers/tools/verify.py --controls 12`)
  - `SHA256SUMS`, `SHA256SUMS.new`, `README.md`, `PR_DESCRIPTION.md`
- `SHA256SUMS` — Top-level checksum manifest for all files.
- `LICENSE` — Apache-2.0.

## Verification

Requires Python 3 (standard library only):

```sh
# 1) Standalone verification of strict NIST SLP circuits
cd nist_slp
python3 verify_mceliece_gf12.py
python3 verify_slp.py
shasum -a 256 -c SHA256SUMS

# 2) Verify all repository checksums
cd ..
shasum -a 256 -c SHA256SUMS
```

To verify `pr_contrib/circuits/*.slp` inside a clone of `Swapnil-jain/gf2m-circuits` (from `multipliers/`):

```sh
python3 -I tools/verify.py contrib/circuits/f12_d7.slp --field 0x1009 --controls 12
python3 -I tools/verify.py contrib/circuits/f73_d6.slp --field 0x89 --controls 12
cd contrib/circuits && shasum -a 256 -c ../SHA256SUMS
```

## SHA-256 Checksums (Circuits & Verifiers)

```text
9d92d434860bccd84d96620bd0acc2590e7a93141f2d908d623b46fe70113d7c  pr_contrib/circuits/f12_d7.slp
470d368151c4fb7d5e39684ca467d512ecf0dc47be04ecd2c8c5410eba39d617  pr_contrib/circuits/f73_d6.slp
6e41c8f267301c36492308c06b720f93dab49a4e3a7977034808f39179d57cac  nist_slp/gf4096-12-3-0-mult-207g-d7.slp
a626056f2d984864ccdbaf533b9824acf51ab70522ea039de70464507273268a  nist_slp/gf128-730-mult-81g-d6.slp
8e3d37f74c15b2b9203c8fa80a5219aea106c2a5dfc0508f413653a4caad830b  nist_slp/verify_mceliece_gf12.py
cc547e06a72b360dc891ec2f0defcab397d465a2c07a7e8ee01cc51b3bfab5d5  nist_slp/verify_slp.py
```

## License

Licensed under the Apache License, Version 2.0 (see `LICENSE`).
