# Classic McEliece GF(2^13) mod (x^13 + x^4 + x^3 + x + 1) [0x201B] — Discovered Non-Dominated Circuits (Verified Correct)

All circuits in this directory implement exact multiplication in $\mathbb{F}_{2^{13}} \cong \mathbb{F}_2[X] / (X^{13} + X^4 + X^3 + X + 1)$ (`0x201B`, Classic McEliece standard field) in the **standard polynomial basis** $\{1, X, \dots, X^{12}\}$ using strictly **2-input `{AND, XOR}` gates** (`AD = 1`, `0 NOT`, `0 XNOR`, `0 alias`, `0 self-input`, `0 syntactic/ANF duplicates`, `0 constants`, `0 dead/unreachable gates`, `0 unused inputs`).

- **Excluded models:** Non-standard bases (normal, dual, or arbitrary linear-transform bases), multi-input gates (`XOR3`/`MUX`, etc.), and `AD > 1`. Note that because `13` is prime, $\mathbb{F}_{2^{13}}$ has no nontrivial subfields and therefore no composite-field decomposition.
- **Note on "sink-only" outputs (`uses[C_k] == 0`):** The upstream `usnistgov/Circuits` NIST SLP format itself **permits** output wires to be reused as inputs to subsequent gates (for example, the official `bin-poly-mult-12.slp` reuses output wires). Enforcing `uses[C_k] == 0` (`reused=[]`) in `nist_slp/` and `contrib_slp/` is **this repository's own strict sink-only port constraint** matching `nist_slp/verify_mceliece_gf12.py` and `nist_slp/verify_slp.py`. Output-reuse-allowed variants discovered during search are exported separately under `reuse_allowed_slp/` and compared fairly in their own table below.
- **Note on optimality scope:** The 7 circuits in Table 1 represent the **discovered non-dominated set on the 2-objective axes `(Total Gates, Max Depth)`** from this search (712 verified candidates; 468 with `reused=[]`), **not** a proven global Pareto frontier over all circuits for `0x201B` (nor a 3-axis `(Total Gates, Max Depth, AND)` non-dominated set).
- **Repository isolation:** Existing tracked files in the parent repository (`SHA256SUMS`, `LICENSE`, `nist_slp/`, `pr_contrib/`) were **not modified**; only the root `README.md` was updated with a summary and link to this directory. All new deliverables live exclusively under `gf13_0x201b/`.

## 1. Strict Sink-Only (`reused=[]`) Discovered Non-Dominated Circuits (7 Verified Circuits)

Selected from **712 verified candidates** (468 strict sink-only) generated across structured decomposition sweep (539,464 splits), bilinear flip-graph search (`flip_opt` 674M moves + `flip_opt_v2` 1.65B moves), transposed SLP plateau optimization (`wt_opt`, `wt_opt_v2`, `wt_opt_v3`, `wt_opt_zr`), depth-focused transposed BP (`wt_depth_opt`), and Kraft-Paar + DCLO depth synthesis (`depth_opt`).

| NIST SLP (`nist_slp/`) | Swapnil Contrib (`contrib_slp/`) | Total Gates | AND | XOR | Max Depth | Avg Depth | AD | Peak Live (`non-in`)* | Output Depths `[C0..C12]` | AND F₂ Rank | Conditional Kraft LB (`min_d`) | vs. Prior `274g/d10` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| `gf8192-13-4-3-1-0-mult-265g-d29-48a.slp` | `f13_265g_d29_48a.slp` | **265** | **48** | 217 | 29 | 26.23 | 1 | 81 (67) | `[27,25,25,27,24,25,26,25,26,25,28,29,29]` | 48/48 | `C11 D>=9` (`K(8)=243/128`) | **-9g, +19d, -50A** |
| `gf8192-13-4-3-1-0-mult-267g-d27-48a.slp` | `f13_267g_d27_48a.slp` | **267** | **48** | 219 | 27 | 24.00 | 1 | 76 (64) | `[25,22,23,25,21,23,24,22,24,23,26,27,27]` | 48/48 | `C11 D>=9` (`K(8)=243/128`) | **-7g, +17d, -50A** |
| `gf8192-13-4-3-1-0-mult-268g-d25-48a.slp` | `f13_268g_d25_48a.slp` | **268** | **48** | 220 | 25 | 22.15 | 1 | 68 (65) | `[23,21,21,23,20,20,22,21,22,21,24,25,25]` | 48/48 | `C11 D>=9` (`K(8)=243/128`) | **-6g, +15d, -50A** |
| `gf8192-13-4-3-1-0-mult-269g-d11.slp` | `f13_269g_d11.slp` | **269** | 90 | 179 | **11** | **9.54** | 1 | 81 (60) | `[11,11,11,10,11,9,11,10,7,7,8,9,9]` | 90/90 | `C1 D>=8` (`K(7)=87/64`) | **-5g, +1d, -8A** |
| `gf8192-13-4-3-1-0-mult-270g-d10.slp` | `f13_270g_d10.slp` | **270** | 90 | 180 | **10** | **9.23** | 1 | 82 (61) | `[10,10,10,10,10,9,10,9,8,7,8,9,10]` | 90/90 | `C1 D>=8` (`K(7)=87/64`) | **-4g, same d, -8A** |
| `gf8192-13-4-3-1-0-mult-272g-d9.slp` | `f13_272g_d9.slp` | **272** | 90 | 182 | **9** | **8.85** | 1 | 78 (59) | `[9,9,9,9,9,9,9,8,9,8,9,9,9]` | 90/90 | `C11 D>=8` (`K(7)=45/32`) | **-2g, -1d, -8A** |
| `gf8192-13-4-3-1-0-mult-289g-d8.slp` | `f13_289g_d8.slp` | **289** | 98 | 191 | **8** | **8.00** | 1 | 78 (69) | `[8,8,8,8,8,8,8,8,8,8,8,8,8]` | 98/98 | `C11 D>=8` (`K(7)=41/32`) | **+15g, -2d, same A** |

*\*`Peak Live (non-in)` reports the maximum simultaneously live wires (all wires / excluding primary inputs `A0..A12, B0..B12`) in the exported topological order. Register-aware scheduling can substantially reduce this, but peak liveness is still reported because it governs register spills on SIMD targets.*

### Comparison Against Strict Sink-Only (`reused=[]`) Baselines & Prior Art

| Circuit / Source | Total Gates | AND | XOR | Max Depth | Avg Depth | Notes |
|---|---:|---:|---:|---:|---:|---|
| **This work — min-gate 48-AND** | **265** | **48** | 217 | 29 | 26.23 | `-83g (-23.9%), +1d` vs VerifyHash 48-AND; `-18g (-6.4%), same d` vs Swapnil |
| **This work — low-depth 48-AND** | **268** | **48** | 220 | 25 | 22.15 | `-80g (-23.0%), -3d` vs VerifyHash 48-AND; `-15g (-5.3%), -4d` vs Swapnil |
| **This work — min-gate low-depth (90-AND)** | **269** | 90 | 179 | **11** | **9.54** | `-14g, -18d` vs Swapnil; `-5g, +1d, -8A` vs prior internal `274g/d10` |
| **This work — depth-10 (90-AND)** | **270** | 90 | 180 | **10** | **9.23** | `-4g, -8A` vs prior internal `274g/d10` at same depth |
| **This work — depth-9 (90-AND)** | **272** | 90 | 182 | **9** | **8.85** | `-2g, -1d, -8A` vs prior internal `274g/d10` |
| **This work — depth-8 (98-AND)** | **289** | 98 | 191 | **8** | **8.00** | Attains conditional Kraft LB (`D=8`) for fixed `spec_274` 98-AND split |
| Prior internal baseline `gf13_0x201b_274g_d10_slp.txt` | 274 | 98 | 176 | 10 | 9.46 | Had alias lines; `reused=[]`; zero functional bugs |
| Find–Peralta `M(13)` `s_13_m_0.opt.rem` + merged Transposed-BP | 276 | 106 | 170 | — | — | Stronger reduction-merged baseline from same unreduced `M(13)` |
| `Swapnil-jain/gf2m-circuits` (`final_f13.slp`, 2026-10-11) | 283 | 94 | 189 | 29 | 23.54 | `reused=[]`; drops to `d=18` under zero-cost rebalance |
| *90-AND depth-8 (`kp8_269/dag_d8.txt`, not exported)* | 293 | 90 | 203 | 8 | 7.85 | `reused=[]`; dominated on `(Total Gates, Max Depth)` by `289g/d8` (`+4g` total), though non-dominated if AND count is added as a third axis (`-8A`) |
| Find–Peralta `M(13)` `s_13_m_0.opt.rem` + naive `0x201B` red | 303 | 106 | 197 | — | — | 255g unreduced `M(13)` + 48 XOR naive reduction (weak baseline) |
| `verifyhash/pqc-classic-mceliece-gf12-gf13-circuits` (`mceliece_gf2_13_mul_sym_48and.slp`, 2026-12-12) | 348 | 48 | 300 | 28 | 26.85 | `reused=[]`; drops to `d=25` under zero-cost rebalance; seed for our 48-AND search |
| PQClean `mceliece6688128/avx2` schoolbook | 361 | 169 | 192 | — | — | Schoolbook bilinear baseline |

## 2. Output-Reuse-Allowed Variants (`reuse_allowed_slp/`) — Equal-Model Comparison

Because `usnistgov/Circuits` permits reusing output wires as inputs to subsequent gates, the following 2 reuse-allowed circuits are archived separately under `reuse_allowed_slp/` (verified with exact syntax, `0` alias/dup/const/dead, `2,197/2,197` ANF, `67,108,864/67,108,864` exhaustive `2^26`, `total/total` fault injection, and `12/12` mutant controls) and compared fairly against the prior internal `269g/d12` baseline (which also reuses `C0, C7`):

| File (`reuse_allowed_slp/` or baseline) | Total Gates | AND | XOR | Max Depth | Avg Depth | AD | Peak Live (`non-in`) | Reused Outputs | Output Depths `[C0..C12]` |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `gf8192-13-4-3-1-0-mult-264g-d30-48a-reuse.slp` | **264** | **48** | 216 | 30 | 26.08 | 1 | 75 (68) | `[3, 7, 8]` (`C3, C7, C8`) | `[25,25,27,27,26,24,28,21,23,24,29,30,30]` |
| `gf8192-13-4-3-1-0-mult-268g-d13-reuse.slp` | **268** | 90 | 178 | 13 | 11.54 | 1 | 72 (51) | `[0, 7]` (`C0, C7`) | `[11,12,12,13,11,12,12,9,10,12,11,13,12]` |
| Prior internal baseline `gf13_0x201b_269g_d12_slp.txt` | 269 | 90 | 179 | 12 | 10.69 | 1 | — | `[0, 7]` (`C0, C7`) | Had alias lines; zero functional bugs |

- `264g/d30` (`48A`) is `-5g, +18d, -42A` vs the prior internal `269g/d12` baseline and `-84g` (`-24.1%`), `+2d` vs VerifyHash's `348g/d28` 48-AND circuit.
- `268g/d13` (`90A`) is `-1g, +1d` vs the prior internal `269g/d12` baseline (same `reused=[0, 7]` pattern, no alias lines).

## 3. Theoretical Context & Conditional Lower Bounds

1. **48-AND is NOT a new bilinear-complexity record or optimum:**
   - The Winograd/Fiduccia–Zalcstein lower bound for $\mathbb{F}_{2^{13}}$ is $2n - 1 = 25$.
   - Theoretical bilinear-complexity upper bounds $\mu_2(13)$ from algebraic-curve (Chudnovsky–Chudnovsky) constructions are studied separately in the literature (consult primary tables directly for exact proven bounds); this work makes no claim of optimality on AND-gate count.
   - **What this work actually achieved:** Starting from VerifyHash's existing symmetric 48-AND decomposition (`348g`, `300 XOR`, `F=212`), bilinear flip-graph search sparsified the tensor to `F=206` (`u=39, v=39, w=45`), and linear-SLP optimization (`wt_opt_zr`) reduced the XOR count from `300` to `217` (`265g`, strict `reused=[]`) or `216` (`264g`, reuse-allowed). We make **no** claim that `48` ANDs is a new theoretical bilinear-rank record or optimum.
2. **Depth-8 Kraft lower bound on `289g/d8` is conditional on the fixed 98-AND split:**
   - The proof `Kraft(C11, D=7) = 41/32 = 1.2812 > 1 ⇒ D >= 8` applies **only** when fixing the `spec_274` 98-AND Karatsuba bilinear decomposition — it is **not** a field-wide minimum depth for `GF(2^13) mod 0x201B`.
   - For reference, naive 169-AND schoolbook multiplication mod `0x201B` has exact per-output term counts `[18, 29, 26, 41, 49, 44, 40, 36, 33, 30, 27, 24, 21]` (`max = 49 < 64` at `C4`), so a depth-`7` (`1 + ceil(log2(49)) = 7`) circuit exists trivially using more gates.
3. **Pre-AND depth sharing on the 48-AND circuits:**
   - For `265g/d29`, `267g/d27`, and `268g/d25`, `10/48` AND gates sit at their theoretical minimum pre-AND depth because the symmetric `u=39` pre-XOR SLP shares deep XOR chains to minimize total gates (actual-depth Kraft LB is `C11 D>=21` for `265g/d29`, `C11 D>=18` for `267g/d27` and `268g/d25`). For all four `90/98-AND` circuits in Table 1, **100%** of AND gates sit at their theoretical minimum pre-AND depth.

## 4. Practical Caveats

- **ASIC/FPGA area & latency:** Raw 2-input gate counts do not map 1:1 to silicon area or critical-path delay because standard-cell XOR gates are larger/slower than AND gates, and `d=25..29` on the 48-AND variants imposes substantial combinational latency compared to `d=8..11`.
- **Bitsliced software (e.g., AVX2):** Depth does not limit straight-line SIMD execution, so fewer gates can help, **but** with only 16 YMM registers on AVX2, **register pressure / spills** strongly affect real performance. In the exported topological order, `peak_live` is `68–82` wires (`51–69` non-input); register-aware instruction scheduling would be needed before claiming software speedups.
- **Side-channel masking / MPC:** Lower AND counts (`48` vs `90`) are attractive where nonlinear gates dominate cost, **but** whether the `AD=1` decomposition meets a specific masking/security model (e.g., probing/glitch resistance) requires separate analysis.
- **End-to-end Classic McEliece impact:** No claim is made about full keygen/encap/decap speedup without profiling the fraction of runtime spent in `GF(2^13)` multiplication.

## 5. Scope of Prior-Art Check & Impact Assessment

- **What was checked:** `Swapnil-jain/gf2m-circuits` (`final_f13.slp` verified directly as `283g/94A+189X/d29`), all 169 repositories under `verifyhash` (including `pqc-classic-mceliece-gf12-gf13-circuits`, `mceliece_gf2_13_mul_sym_48and.slp` verified directly as `348g/48A+300X/d28`), `usnistgov/Circuits`, Find–Peralta `s_13_m_0.opt.rem`, PQClean `mceliece6688128/avx2`, and authenticated GitHub code/repo/commit/issue searches.
- **Caveat:** Exhaustive absence across private repos, unindexed brand-new GitHub repos, non-GitHub hosts (GitLab/Codeberg), and recent paywalled/preprint papers cannot be guaranteed.
- **Significance:** This is an incremental, engineering-focused improvement (`-6.4%`, `283 -> 265` vs the smallest publicly available circuit identified in our prior-art check `Swapnil 283g`; `-23.9%`, `348 -> 265` vs VerifyHash `348g` 48-AND; and `-4.0%`, `276 -> 265` vs our internally derived Find–Peralta merged-reduction baseline `276g`, derived from Find–Peralta's unreduced `s_13_m_0.opt.rem` via merged `0x201B` reduction + Transposed-BP, not an independently published circuit). It is relevant to circuit-minimization benchmarks and nonlinear-gate-constrained applications, with no impact on Classic McEliece cryptographic security.

## 6. Standalone Verification Summary

Run inside `gf13_0x201b/`:

```sh
python3 verify_mceliece_gf13.py
shasum -a 256 -c SHA256SUMS
```

Every one of the 7 strict sink-only circuits in `nist_slp/` passed all 9 verification gates (0.56s–0.67s per circuit, Python 3 stdlib only):
1. Strict NIST SLP syntax (no trailing periods, exact `Inputs/Outputs/Internal/GateSyntax`, `Tally`, `Depth(Gate)`, `Depth(AND)`).
2. Structural DAG validity (2-input `{AND, XOR}`, `0` self-input, `0` syntactic dup, `0` ANF dup, `0` constant, `0` dead/unreachable, `0` unused input, `0` reused output).
3. Independent irreducibility verification of `0x201B` + primitive generator (`gen=0x2`) + 256 scalar/log-antilog spot checks.
4. Exact symbolic ANF match across all 13 outputs (2,197 bilinear coefficients).
5. Exhaustive bit-sliced check across all `8,192 × 8,192 = 67,108,864` input pairs (`0` mismatches).
6. Exact symbolic single-gate fault injection (`total/total` gates active over all `2^26` inputs).
7. `12/12` must-fail mutant controls caught (5 gate flips, 5 operand rewires, `A0↔A1` swap, alternate irreducible polynomial).
8. Exact AND-set `F_2` rank + conditional theoretical/actual Kraft depth lower bound.
9. Exact 1:1 gate equivalence with paired `contrib_slp/f13_*.slp`.

Both reuse-allowed variants in `reuse_allowed_slp/` independently passed the same syntax, structural (`0` alias/dup/const/dead), symbolic ANF, exhaustive `2^26`, fault injection, `12/12` mutant control, and `F_2`-rank/Kraft checks (with their exact `reused` output indices verified and recorded in the headers).

## 7. SHA-256 Checksums

See [`SHA256SUMS`](./SHA256SUMS) (covers `nist_slp/*.slp`, `contrib_slp/*.slp`, `reuse_allowed_slp/*.slp`, `verify_mceliece_gf13.py`, and `RESULTS.md`).
