# PR Title

Add verified polynomial-basis multipliers for GF(2^12) 0x1009 (207 gates, depth 7) and GF(2^7) 0x89 (81 gates, depth 6)

# PR Body

Adds two verified fan-in-2 `{AND, XOR}` **standard polynomial-basis** (`{1, x, ..., x^{m-1}}`) binary-field multiplier circuits in `multipliers/contrib/`. Nothing under `circuits/`, `commitment/`, `lean/`, `sources/`, or `tools/` is touched.

Both circuits are upper-bound constructions obtained by local search / heuristic linear-layer synthesis; **no global optimality or unrestricted gate-count lower bound is claimed** (and tower/composite-basis multipliers or richer gate sets with `XNOR`/`MUX` are outside this model).

## Circuits & comparisons

Compared against the existing polynomial-basis `{AND, XOR}` circuits in `multipliers/circuits/` and `multipliers/sources/circuits/` (re-verified with `multipliers/tools/verify.py`):

| field | polynomial | prior / existing in pack | ours (`total = AND + XOR`) | depth (AND depth) | output depths | layered floor | sha256 (12) | file |
|---|---|---|---|---|---|---|---|---|
| GF(2^12) | `x^12+x^3+1` (`0x1009`, Classic McEliece) | VerifyHash `gf4096_1230_207_d7.slp` (2026-12-11, DOI `10.5281/zenodo.25080640`): **207** (`81 + 126`), depth **7** (3 outputs at d6, mean 6.75); `circuits/final_f12.slp`: 210 (`78 + 132`), depth 17 | **207** (`81 + 126`) | **7** (1) | `[7, 6, 6, 7, 6, 6, 7, 6, 6, 7, 7, 7]` (6 outputs at d6, mean 6.50) | 207 | `9d92d434860b` | `f12_d7.slp` |
| GF(2^7) | `x^7+x^3+1` (`0x89`) | `circuits/final_f73_d6.slp`: 83 (`32 + 51`), depth 6; CMT `slp_730.txt`: 85 (`40 + 45`), **depth 5** | **81** (`32 + 49`) | **6** (1) | `[6, 5, 6, 6, 6, 6, 6]` | 81 | `470d368151c4` | `f73_d6.slp` |

Both circuits match the best published **unreduced** polynomial multiplier counts (`M(12) = 207` of Find–Peralta 2019 and `M(7) = 81` of Bernstein 2009 / Find–Peralta 2019, i.e., `+0` net gate overhead for modular reduction) and sit directly on the paper's Section 3.1 layered floor heuristic (`2K - m + d(alpha) + d(beta) + d(W)`: `2*81 - 12 + 15 + 15 + 27 = 207` and `2*32 - 7 + 7 + 7 + 10 = 81`).

## Provenance, trade-offs, and lower-bound scope

- **GF(2^12) (`f12_d7.slp`, 207 gates, depth 7 — matches prior art)**:
  - **Prior art**: [`verifyhash/gf2m-multipliers`](https://github.com/verifyhash/gf2m-multipliers) (`circuits/gf4096_1230_207_d7.slp`, committed **2026-12-11**, Zenodo DOI `10.5281/zenodo.25080640`) already published a `207 = 81 AND + 126 XOR, max depth 7` circuit for `0x1009` (`[7, 7, 6, 7, 7, 7, 7, 6, 6, 7, 7, 7]`, 3 outputs at depth 6, mean `6.75`). This submission is an **independent reproduction** of `(207 gates, max depth 7)` with a slightly lower per-output depth profile (`6` outputs at depth 6, mean `6.50`).
  - **Provenance**: Reuses the 81-AND product set of Find and Peralta (2019) (`sources/circuits/peralta_cmt/BinPolMult_extracted/BinPolMult/s_12_m_6.opt.rem`, 2-level Karatsuba over `3 x 3` schoolbook blocks, `30` top XORs + `81` ANDs), merges the `x^12 + x^3 + 1` (`0x1009`) reduction directly into the `12 x 81` output matrix, and synthesizes/rebalances the bottom layer in `96` XORs at total depth 7 (the same pipeline as `contrib/scripts/build_field.py` + `tools/depth.py`).
  - **AND/XOR trade-off vs `circuits/final_f12.slp`**: Reduces total 2-input gates by **-3** (207 vs 210) and gate depth by **-10** (7 vs 17), while **increasing AND count by +3** (81 vs 78) and reducing XOR count by **-6** (126 vs 132). Where multiplicative complexity (AND count) dominates, `final_f12.slp` remains smaller in ANDs (78 vs 81).
  - **Scope of the depth-6 Kraft lower bound**: The 81 AND bilinear forms have full $\mathbb{F}_2$-rank (`81/81`) and every AND gate attains its theoretical minimum arrival depth (`36` at depth 1, `36` at depth 2, `9` at depth 3). Under a 2-input XOR post-layer, output `c11` uniquely sums 24 of these products (`9` at depth 1, `12` at depth 2, `3` at depth 3), giving a depth-6 Kraft sum of `9/32 + 12/16 + 3/8 = 45/32 = 1.40625 > 1` (`c0` and `c10` also have `9/8 = 1.125 > 1`). Hence depth 6 is impossible **for this fixed 81-AND bilinear decomposition + 2-input XOR post-layer** (this does not rule out depth 6 for other decompositions of `0x1009`).

- **GF(2^7) (`f73_d6.slp`, 81 gates, depth 6)**:
  - **Provenance**: Uses a **distinct 32-AND bilinear product set** (`18/32` product overlap with `circuits/final_f73_d6.slp`, corresponding to the dual `3 + 4` split rather than `4 + 3`), lowering the layered floor from 83 to 81 (`14` top XORs + `32` ANDs + `35` bottom XORs).
  - **Pareto comparison vs `final_f73_d6.slp` and CMT `slp_730.txt`**: Saves **-2 XORs** (81 vs 83) against `circuits/final_f73_d6.slp` at the same 32 ANDs and same max depth 6 (`[6, 5, 6, 6, 6, 6, 6]` vs `[6, 5, 5, 6, 5, 5, 5]`). Against CMT (2010) `slp_730.txt` (`85 = 40 AND + 45 XOR`, **depth 5**), it saves **-4 total gates** (and -8 ANDs) at +1 depth, so `(85, depth 5)` and `(81, depth 6)` are **both Pareto-optimal** on the size–depth front.
  - **Scope of the depth-5 Kraft lower bound**: The 32 AND bilinear forms have full $\mathbb{F}_2$-rank (`32/32`) and every AND gate attains its theoretical minimum arrival depth. Output `c5` uniquely sums 9 products (`3` at depth 1, `4` at depth 2, `2` at depth 3), giving a depth-5 Kraft sum of `3/16 + 4/8 + 2/4 = 19/16 = 1.1875 > 1`. Thus depth 5 is impossible **for this fixed 32-AND bilinear decomposition + 2-input XOR post-layer** (whereas depth 5 *is* achieved at 85 gates / 40 ANDs by CMT `slp_730.txt`).

## Structural checks

For both circuits (independently checked in addition to `tools/verify.py`):
- Strictly bilinear, AND depth 1, valid DAG with no undefined or reassigned wires.
- Zero syntactic duplicates, zero semantic (ANF) duplicates, zero self-input gates (`x == y`), zero constant-valued gates, zero dead/unreachable gates (`live == total`).
- Full-domain exact symbolic single-gate fault injection confirms every gate affects at least one output ANF.

## Verification

Run from `multipliers/`:

```sh
python3 -I tools/verify.py contrib/circuits/f12_d7.slp --field 0x1009 --controls 12
python3 -I tools/verify.py contrib/circuits/f73_d6.slp --field 0x89 --controls 12
```

Saved outputs in `multipliers/contrib/verify/f12_d7.txt` and `multipliers/contrib/verify/f73_d6.txt`:
- `f12_d7.slp`: `{'AND': 81, 'XOR': 126, 'XNOR': 0, 'NOT': 0, 'total': 207, 'live': 207, 'depth': 7}`, `{'reference_spot': True, 'symbolic': True, 'exhaustive': True, 'controls': (26, 26, []), 'ok': True, 'secs': 1.23}`
- `f73_d6.slp`: `{'AND': 32, 'XOR': 49, 'XNOR': 0, 'NOT': 0, 'total': 81, 'live': 81, 'depth': 6}`, `{'reference_spot': True, 'symbolic': True, 'exhaustive': True, 'controls': (26, 26, []), 'ok': True, 'secs': 0.14}`

SHA-256 checksums are added to `multipliers/contrib/SHA256SUMS` and verified with `cd multipliers/contrib/circuits && shasum -a 256 -c ../SHA256SUMS`.

## References & Archive

- Standalone repository (incl. strict NIST SLP files & hardened verifiers): https://github.com/gangminkw/gf2m-mult-circuits
- Zenodo DOI (`v1.0.0`): https://doi.org/10.5281/zenodo.25412326
- Public Gist SHA-256 timestamp: https://gist.github.com/gangminkw/b7238116ce011f328f13ab23776c1df3
- Prior GF(2^12) 207g/d7 circuit (2026-12-11): https://github.com/verifyhash/gf2m-multipliers (DOI `10.5281/zenodo.25080640`)

## License

Contributed circuits and verification outputs are licensed under **Apache-2.0**, matching this repository's `LICENSE`.
