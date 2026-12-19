#!/usr/bin/env python3
"""
Hardened standalone verifier for Classic McEliece GF(2^13) multiplication
mod (x^13 + x^4 + x^3 + x + 1) [0x201B] in strict NIST (usnistgov/Circuits) SLP format,
with 1:1 paired Swapnil-jain/gf2m-circuits contrib SLP cross-checking.

Python 3 standard library only. Checks for every .slp in nist_slp/ (or CLI args):
  1. Strict NIST SLP syntax (no trailing periods), block nesting/counts,
     Inputs/Outputs/Internal/GateSyntax declarations, and Tally/Depth metadata.
  2. Structural DAG validity: 2-input {AND, XOR} only, no self-input gates,
     no syntactic or semantic (ANF) duplicate gates, no constant-valued gates,
     no unused inputs, no reused outputs (uses[C_k] == 0), no unreachable/zero-fanout internals.
  3. Independent irreducibility check for x^13 + x^4 + x^3 + x + 1 (0x201B) over GF(2)
     and primitive-element multiplicative generator verification.
  4. Exact symbolic ANF verification across all 13 outputs (2,197 bilinear coefficients).
  5. Exhaustive bit-sliced check over all 8,192 x 8,192 = 67,108,864 input pairs,
     plus 256 spot checks against scalar carry-less multiply + mod and log/antilog.
  6. Exact symbolic single-gate fault injection over all 2^26 inputs (total/total active).
  7. 12 must-fail mutant controls (5 flips, 5 rewires, A0<->A1 swap, wrong modulus).
  8. Exact AND-set F_2-rank and Kraft lower bound (using both theoretical min pre-AND
     depths and actual AND depths; asserts depth[out_w] >= min_d for every AND gate).
  9. Exact 1:1 gate equivalence against paired contrib_slp/f13_<suffix>.slp.
"""

from collections import Counter, defaultdict, deque
from fractions import Fraction
import hashlib
from pathlib import Path
import random
import re
import sys
import time

M = 13
POLY = 0x201B  # x^13 + x^4 + x^3 + x + 1


def expand_range_spec(spec: str) -> list[str]:
    wires = []
    for token in spec.split():
        if ":" in token:
            start, end = token.split(":", 1)
            m1 = re.fullmatch(r"([A-Za-z_]+)(\d+)", start)
            m2 = re.fullmatch(r"([A-Za-z_]+)(\d+)", end)
            assert m1 and m2 and m1.group(1) == m2.group(1), f"Invalid range token: {token}"
            prefix = m1.group(1)
            lo, hi = int(m1.group(2)), int(m2.group(2))
            assert lo <= hi, f"Reversed range token: {token}"
            wires.extend(f"{prefix}{i}" for i in range(lo, hi + 1))
        else:
            wires.append(token)
    return wires


def parse_nist_slp(path: Path):
    """Strictly parse a usnistgov/Circuits-style SLP file (no trailing periods)."""
    raw_lines = path.read_text(encoding="utf-8").splitlines()
    gates = []
    meta = {
        "begin_circuit": 0,
        "end_circuit": 0,
        "begin_slp": 0,
        "end_slp": 0,
        "inputs": None,
        "outputs": None,
        "internal": None,
        "gate_syntax": None,
        "tally": None,
        "depth_gate": None,
        "depth_outputs": None,
        "depth_and": None,
    }
    state = "outside"

    for lineno, raw in enumerate(raw_lines, 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            if state == "circuit":
                mt = re.match(
                    r"^#\s*Tally:\s*(\d+)\s+inputs,\s*(\d+)\s+outputs,\s*(\d+)\s+gates,\s*(\d+)\s+AND,\s*(\d+)\s+XOR\s*$",
                    line,
                )
                if mt:
                    meta["tally"] = tuple(int(x) for x in mt.groups())
                md = re.match(
                    r"^#\s*Depth\(Gate\):\s*(\d+)(?:\s*\(\[([0-9,\s]+)\]\))?(?:\s*;\s*Depth\(AND\):\s*(\d+))?\s*$",
                    line,
                )
                if md:
                    meta["depth_gate"] = int(md.group(1))
                    if md.group(2) is not None:
                        meta["depth_outputs"] = [int(x.strip()) for x in md.group(2).split(",")]
                    if md.group(3) is not None:
                        meta["depth_and"] = int(md.group(3))
            continue

        assert not line.endswith("."), (
            f"Line {lineno}: trailing period is not valid NIST SLP syntax: {line!r}"
        )

        if line.startswith("begin circuit "):
            assert state == "outside", f"Line {lineno}: unexpected 'begin circuit' in state {state}"
            meta["begin_circuit"] += 1
            state = "circuit"
            continue
        if line == "end circuit":
            assert state == "after_slp", f"Line {lineno}: unexpected 'end circuit' in state {state}"
            meta["end_circuit"] += 1
            state = "after_circuit"
            continue
        if line == "begin SLP":
            assert state == "circuit", f"Line {lineno}: unexpected 'begin SLP' in state {state}"
            meta["begin_slp"] += 1
            state = "slp"
            continue
        if line == "end SLP":
            assert state == "slp", f"Line {lineno}: unexpected 'end SLP' in state {state}"
            meta["end_slp"] += 1
            state = "after_slp"
            continue

        if state == "circuit":
            if line.startswith("Inputs:"):
                meta["inputs"] = expand_range_spec(line[len("Inputs:"):].strip())
            elif line.startswith("Outputs:"):
                meta["outputs"] = expand_range_spec(line[len("Outputs:"):].strip())
            elif line.startswith("Internal:"):
                meta["internal"] = expand_range_spec(line[len("Internal:"):].strip())
            elif line.startswith("GateSyntax:"):
                meta["gate_syntax"] = line[len("GateSyntax:"):].strip()
            else:
                raise AssertionError(f"Line {lineno}: unexpected header line: {line!r}")
        elif state == "slp":
            parts = line.split()
            assert len(parts) == 4, f"Line {lineno}: expected 'OP OUT IN1 IN2', got {line!r}"
            op, out_w, in1, in2 = parts
            assert op in ("AND", "XOR"), f"Line {lineno}: unsupported op {op!r}"
            gates.append((op, out_w, in1, in2))
        else:
            raise AssertionError(f"Line {lineno}: unexpected content in state {state}: {line!r}")

    assert state == "after_circuit", f"Incomplete circuit block (ended in state {state!r})"
    assert (meta["begin_circuit"], meta["end_circuit"], meta["begin_slp"], meta["end_slp"]) == (1, 1, 1, 1)
    assert meta["inputs"] is not None, "Missing Inputs: declaration"
    assert meta["outputs"] is not None, "Missing Outputs: declaration"
    assert meta["internal"] is not None, "Missing Internal: declaration"
    assert meta["gate_syntax"] == "GateName Output Inputs"
    return gates, meta


def parse_contrib_slp(path: Path):
    """Parse Swapnil-jain/gf2m-circuits infix SLP (t1 = a0 + b0 / x / +)."""
    gates = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        assert "=" in line, f"Contrib line {lineno}: missing '=': {line!r}"
        lhs, rhs = [p.strip() for p in line.split("=", 1)]
        toks = rhs.split()
        assert len(toks) == 3, f"Contrib line {lineno}: alias/malformed line not allowed: {line!r}"
        x, op_s, y = toks
        if op_s == "+":
            op = "XOR"
        elif op_s == "x":
            op = "AND"
        else:
            raise AssertionError(f"Contrib line {lineno}: unsupported operator {op_s!r}")
        gates.append((op, lhs, x, y))
    return gates


def paired_contrib_path(nist_path: Path) -> Path:
    prefix = "gf8192-13-4-3-1-0-mult-"
    stem = nist_path.stem
    assert stem.startswith(prefix), f"Unexpected NIST filename: {nist_path.name}"
    suffix = stem[len(prefix):].replace("-", "_")
    return nist_path.parent.parent / "contrib_slp" / f"f13_{suffix}.slp"


def canon_wire_to_nist(w: str) -> str:
    if re.fullmatch(r"[abc]\d+", w):
        return w[0].upper() + w[1:]
    return w


def check_contrib_equiv(nist_gates, contrib_path: Path):
    assert contrib_path.exists(), f"Missing paired contrib SLP: {contrib_path}"
    cg = parse_contrib_slp(contrib_path)
    assert len(cg) == len(nist_gates), f"Gate count mismatch vs {contrib_path.name}: {len(cg)} != {len(nist_gates)}"
    for i, ((nop, nout, nx, ny), (cop, cout, cx, cy)) in enumerate(zip(nist_gates, cg)):
        assert nop == cop and nout == canon_wire_to_nist(cout) and nx == canon_wire_to_nist(cx) and ny == canon_wire_to_nist(cy), (
            f"Gate {i} mismatch vs {contrib_path.name}: {(nop, nout, nx, ny)} != {(cop, cout, cx, cy)}"
        )


def poly_mod(a: int, p: int) -> int:
    dp = p.bit_length() - 1
    while a.bit_length() - 1 >= dp:
        a ^= p << (a.bit_length() - 1 - dp)
    return a


def is_irreducible_f2(poly: int, deg: int) -> bool:
    if (poly >> deg) != 1 or (poly & 1) == 0:
        return False
    for d in range(1, deg // 2 + 1):
        for low in range(1 << d):
            cand = (1 << d) | low
            if poly_mod(poly, cand) == 0:
                return False
    return True


def other_irreducible(deg: int, avoid: int) -> int:
    for f in range((1 << deg) | 1, 1 << (deg + 1), 2):
        if f != avoid and is_irreducible_f2(f, deg):
            return f
    raise AssertionError("No alternate irreducible polynomial found")


def gf_mul_scalar(a: int, b: int, poly: int, deg: int) -> int:
    res = 0
    for i in range(deg):
        if (a >> i) & 1:
            res ^= b << i
    return poly_mod(res, poly)


def build_log_tables(deg: int, poly: int):
    size = 1 << deg
    for gen in range(2, size):
        x = 1
        seen = set()
        for _ in range(size - 1):
            seen.add(x)
            x = gf_mul_scalar(x, gen, poly, deg)
        if len(seen) == size - 1 and x == 1:
            exp_tbl = [0] * (2 * (size - 1))
            log_tbl = [-1] * size
            x = 1
            for i in range(size - 1):
                exp_tbl[i] = x
                exp_tbl[i + size - 1] = x
                log_tbl[x] = i
                x = gf_mul_scalar(x, gen, poly, deg)
            return gen, exp_tbl, log_tbl
    raise AssertionError(f"Polynomial 0x{poly:x} has no multiplicative generator")


def anf_and(p: frozenset[int], q: frozenset[int]) -> frozenset[int]:
    acc: set[int] = set()
    for m1 in p:
        for m2 in q:
            m = m1 | m2
            if m in acc:
                acc.remove(m)
            else:
                acc.add(m)
    return frozenset(acc)


def target_bilinear_anf(deg: int, poly: int) -> list[frozenset[int]]:
    coeffs: list[set[int]] = [set() for _ in range(2 * deg - 1)]
    for i in range(deg):
        for j in range(deg):
            mon = (1 << i) | (1 << (deg + j))
            coeffs[i + j].symmetric_difference_update((mon,))
    for d in range(2 * deg - 2, deg - 1, -1):
        if coeffs[d]:
            for k in range(deg):
                if (poly >> k) & 1:
                    coeffs[d - deg + k].symmetric_difference_update(coeffs[d])
            coeffs[d] = set()
    return [frozenset(c) for c in coeffs[:deg]]


def eval_anf(gates, deg: int, fault_idx: int = -1, base_env: dict[str, frozenset[int]] | None = None):
    if base_env is not None and fault_idx >= 0:
        env = dict(base_env)
        start = fault_idx
    else:
        env = {}
        for i in range(deg):
            env[f"A{i}"] = frozenset((1 << i,))
            env[f"B{i}"] = frozenset((1 << (deg + i),))
        start = 0
    one = frozenset((0,))
    for idx in range(start, len(gates)):
        op, out_w, in1, in2 = gates[idx]
        val = anf_and(env[in1], env[in2]) if op == "AND" else (env[in1] ^ env[in2])
        if idx == fault_idx:
            val = val ^ one
        env[out_w] = val
    return env


def check_symbolic(gates, deg: int, poly: int) -> bool:
    env = eval_anf(gates, deg)
    expected = target_bilinear_anf(deg, poly)
    return all(env[f"C{k}"] == expected[k] for k in range(deg))


def gf2_mul_ref_bitsliced(a: int, b_bits: list[int], poly: int, deg: int) -> list[int]:
    prod = [0] * (2 * deg - 1)
    for i in range(deg):
        if (a >> i) & 1:
            for j in range(deg):
                prod[i + j] ^= b_bits[j]
    for d in range(2 * deg - 2, deg - 1, -1):
        v = prod[d]
        if v:
            for k in range(deg):
                if (poly >> k) & 1:
                    prod[d - deg + k] ^= v
    return prod[:deg]


def compile_gates(gates, deg: int):
    wire_id = {f"A{i}": i for i in range(deg)}
    for i in range(deg):
        wire_id[f"B{i}"] = deg + i
    ops = []
    for op, out_w, in1, in2 in gates:
        oid = wire_id.setdefault(out_w, len(wire_id))
        ops.append((1 if op == "AND" else 0, oid, wire_id[in1], wire_id[in2]))
    out_ids = [wire_id[f"C{k}"] for k in range(deg)]
    return ops, out_ids, len(wire_id)


def exhaustive_bitsliced(gates, deg: int, poly: int, b_bits: list[int], all_ones: int, stop_on_fail: bool = False) -> int:
    ops, out_ids, n_wires = compile_gates(gates, deg)
    size = 1 << deg
    mismatches = 0
    for a in range(size):
        w = [0] * n_wires
        for i in range(deg):
            w[i] = all_ones if ((a >> i) & 1) else 0
            w[deg + i] = b_bits[i]
        for otype, oid, xi, yi in ops:
            w[oid] = (w[xi] & w[yi]) if otype else (w[xi] ^ w[yi])
        exp = gf2_mul_ref_bitsliced(a, b_bits, poly, deg)
        diff = 0
        for k in range(deg):
            diff |= w[out_ids[k]] ^ exp[k]
        if diff:
            mismatches += diff.bit_count()
            if stop_on_fail:
                return mismatches
    return mismatches


def verify_rank_and_kraft(gates, depth: dict[str, int], base_anf: dict[str, frozenset[int]], exp_anf):
    a_mask_all = (1 << M) - 1
    b_mask_all = a_mask_all << M

    def lin_support(p: frozenset[int]) -> int:
        mask = 0
        for mon in p:
            assert mon != 0 and (mon & (mon - 1)) == 0, f"Non-linear pre-AND term: {p}"
            mask |= mon
        return mask

    def anf_to_bitvec(p: frozenset[int]) -> int:
        vec = 0
        for mon in p:
            ap = mon & a_mask_all
            bp = (mon >> M) & a_mask_all
            assert ap.bit_count() == 1 and bp.bit_count() == 1
            vec |= 1 << ((ap.bit_length() - 1) * M + (bp.bit_length() - 1))
        return vec

    and_info = []
    post_mask = {f"A{i}": 0 for i in range(M)} | {f"B{i}": 0 for i in range(M)}

    for op, out_w, in1, in2 in gates:
        if op == "AND":
            s1, s2 = lin_support(base_anf[in1]), lin_support(base_anf[in2])
            if (s1 & b_mask_all) == 0 and (s2 & a_mask_all) == 0:
                sa, sb = s1, s2 >> M
            elif (s2 & b_mask_all) == 0 and (s1 & a_mask_all) == 0:
                sa, sb = s2, s1 >> M
            else:
                raise AssertionError(f"AND gate {out_w} is not strictly bilinear linear(A)*linear(B)")
            wa, wb = sa.bit_count(), sb.bit_count()
            min_d = 1 + max((wa - 1).bit_length(), (wb - 1).bit_length())
            assert depth[out_w] >= min_d, f"{out_w}: actual depth {depth[out_w]} < theoretical min {min_d}"
            idx = len(and_info)
            and_info.append((out_w, depth[out_w], min_d, anf_to_bitvec(base_anf[out_w])))
            post_mask[out_w] = 1 << idx
        else:
            post_mask[out_w] = post_mask[in1] ^ post_mask[in2]

    basis: dict[int, int] = {}
    for _, _, _, vec in and_info:
        x = vec
        while x:
            msb = x.bit_length() - 1
            if msb in basis:
                x ^= basis[msb]
            else:
                basis[msb] = x
                break
    rank = len(basis)
    assert rank == len(and_info), f"AND set not linearly independent: rank {rank}/{len(and_info)}"

    # Compute tightest Kraft lower bound (using theoretical min_d AND actual depth)
    max_lb_min = 0
    max_lb_act = 0
    worst_min_info = None
    worst_act_info = None
    for k in range(M):
        mask = post_mask[f"C{k}"]
        terms = [and_info[r] for r in range(len(and_info)) if (mask >> r) & 1]
        xor_vec = 0
        for _, _, _, vec in terms:
            xor_vec ^= vec
        assert xor_vec == anf_to_bitvec(exp_anf[k])
        # Minimum integer D with sum 2^(d - D) <= 1
        sum_pow_min = sum(1 << t[2] for t in terms)
        sum_pow_act = sum(1 << t[1] for t in terms)
        lb_min = (sum_pow_min - 1).bit_length() if sum_pow_min > 1 else 0
        lb_act = (sum_pow_act - 1).bit_length() if sum_pow_act > 1 else 0
        if lb_min > max_lb_min or (lb_min == max_lb_min and (worst_min_info is None or Fraction(sum_pow_min, 1 << lb_min) > worst_min_info[2])):
            max_lb_min = lb_min
            worst_min_info = (f"C{k}", lb_min, Fraction(sum_pow_min, 1 << lb_min), Fraction(sum_pow_min, 1 << (lb_min - 1)) if lb_min > 0 else Fraction(0))
        if lb_act > max_lb_act or (lb_act == max_lb_act and (worst_act_info is None or Fraction(sum_pow_act, 1 << lb_act) > worst_act_info[2])):
            max_lb_act = lb_act
            worst_act_info = (f"C{k}", lb_act, Fraction(sum_pow_act, 1 << lb_act))
    n_at_min = sum(1 for _, ad, md, _ in and_info if ad == md)
    return rank, len(and_info), n_at_min, worst_min_info, worst_act_info


def verify_slp(slp_path: Path, b_bits: list[int], all_ones: int, gen: int, exp_tbl, log_tbl, exp_anf):
    t0 = time.perf_counter()
    gates, meta = parse_nist_slp(slp_path)
    sha256 = hashlib.sha256(slp_path.read_bytes()).hexdigest()

    # Check paired contrib_slp equivalence
    cpath = paired_contrib_path(slp_path)
    check_contrib_equiv(gates, cpath)

    expected_inputs = [f"A{i}" for i in range(M)] + [f"B{i}" for i in range(M)]
    expected_outputs = [f"C{i}" for i in range(M)]
    assert meta["inputs"] == expected_inputs
    assert meta["outputs"] == expected_outputs

    # 1. Structural & metadata checks
    defined = set(expected_inputs)
    depth = {w: 0 for w in defined}
    and_depth = {w: 0 for w in defined}
    uses = defaultdict(list)
    gate_by_out = {}
    syntactic_seen = {}
    syntactic_dups = []
    self_input = []
    assigned_order = []
    n_and = n_xor = 0

    for idx, (op, out_w, in1, in2) in enumerate(gates):
        assert in1 in defined and in2 in defined, f"Undefined/cyclic input at gate {idx}: {in1}, {in2}"
        assert out_w not in defined, f"Duplicate wire assignment at gate {idx}: {out_w}"
        if in1 == in2:
            self_input.append((idx, op, out_w, in1))
        key = (op, tuple(sorted((in1, in2))))
        if key in syntactic_seen:
            syntactic_dups.append((out_w, syntactic_seen[key], key))
        else:
            syntactic_seen[key] = out_w
        defined.add(out_w)
        assigned_order.append(out_w)
        gate_by_out[out_w] = (op, in1, in2)
        uses[in1].append(out_w)
        uses[in2].append(out_w)
        depth[out_w] = 1 + max(depth[in1], depth[in2])
        and_depth[out_w] = (1 if op == "AND" else 0) + max(and_depth[in1], and_depth[in2])
        if op == "AND":
            n_and += 1
        else:
            n_xor += 1

    out_set = set(expected_outputs)
    assert out_set.issubset(gate_by_out.keys())
    actual_internals = [w for w in assigned_order if w not in out_set]
    assert set(meta["internal"]) == set(actual_internals) and len(meta["internal"]) == len(actual_internals)
    assert not self_input, f"Self-input gates: {self_input}"
    assert not syntactic_dups, f"Syntactic duplicates: {syntactic_dups}"
    reused_outs = [c for c in expected_outputs if uses[c]]
    assert not reused_outs, f"Output wire reused as gate input: {reused_outs}"
    assert not [w for w in expected_inputs if not uses[w]], "Unused primary input"

    reachable = set(expected_outputs)
    q = deque(expected_outputs)
    while q:
        w = q.popleft()
        if w in gate_by_out:
            _, u, v = gate_by_out[w]
            for x in (u, v):
                if x not in reachable:
                    reachable.add(x)
                    q.append(x)
    assert not [w for w in assigned_order if w not in reachable], "Unreachable gates found"
    assert not [w for w in actual_internals if not uses[w]], "Zero-fanout internal wires found"

    out_depths = [depth[f"C{k}"] for k in range(M)]
    max_depth = max(out_depths)
    avg_depth = sum(out_depths) / M
    max_and_depth = max(and_depth[f"C{k}"] for k in range(M))
    assert max_and_depth == 1, f"Expected AD=1, got {max_and_depth}"
    assert meta["tally"] == (2 * M, M, len(gates), n_and, n_xor), f"Tally mismatch: {meta['tally']}"
    assert meta["depth_gate"] == max_depth, f"Depth(Gate) mismatch: {meta['depth_gate']} != {max_depth}"
    assert meta["depth_outputs"] == out_depths, f"Per-output depth mismatch: {meta['depth_outputs']} != {out_depths}"
    assert meta["depth_and"] == max_and_depth, f"Depth(AND) mismatch: {meta['depth_and']} != {max_and_depth}"

    # 2. Exact symbolic ANF verification + semantic dup / const checks
    base_anf = eval_anf(gates, M)
    seen_anf = {base_anf[w]: w for w in expected_inputs}
    semantic_dups = []
    const_gates = []
    for _, out_w, _, _ in gates:
        pw = base_anf[out_w]
        if len(pw) == 0 or pw == frozenset((0,)):
            const_gates.append((out_w, pw))
        if pw in seen_anf:
            semantic_dups.append((out_w, seen_anf[pw]))
        else:
            seen_anf[pw] = out_w
    assert not const_gates, f"Constant-valued gates found: {const_gates}"
    assert not semantic_dups, f"Semantic (ANF) duplicates found: {semantic_dups}"
    assert all(base_anf[f"C{k}"] == exp_anf[k] for k in range(M)), "Symbolic ANF mismatch!"

    # 3. Exhaustive bit-sliced check over all 8,192 x 8,192 = 67,108,864 input pairs
    t_exh0 = time.perf_counter()
    mismatches = exhaustive_bitsliced(gates, M, POLY, b_bits, all_ones)
    t_exh = time.perf_counter() - t_exh0
    assert mismatches == 0, f"Exhaustive verification failed: {mismatches} mismatches"

    # 4. Exact symbolic single-gate fault injection over all 2^26 inputs
    active_gates = 0
    for fidx in range(len(gates)):
        f_env = eval_anf(gates, M, fault_idx=fidx, base_env=base_anf)
        if any(f_env[f"C{k}"] != exp_anf[k] for k in range(M)):
            active_gates += 1
    assert active_gates == len(gates), f"Dead gate found: {active_gates}/{len(gates)} active"

    # 5. 12 must-fail mutant controls
    ctl_rng = random.Random(20261219)
    muts = []
    for idx in ctl_rng.sample(range(len(gates)), 5):
        op, out_w, in1, in2 = gates[idx]
        m_gates = list(gates)
        m_gates[idx] = ("XOR" if op == "AND" else "AND", out_w, in1, in2)
        muts.append((f"flip {idx} ({op})", m_gates, POLY))
    for idx in ctl_rng.sample(range(len(gates)), 5):
        op, out_w, in1, in2 = gates[idx]
        prior = list(expected_inputs) + [g[1] for g in gates[:idx]]
        choices = [w for w in prior if w not in (in1, in2)]
        m_gates = list(gates)
        m_gates[idx] = (op, out_w, in1, ctl_rng.choice(choices))
        muts.append((f"rewire {idx}", m_gates, POLY))
    swap_map = {"A0": "A1", "A1": "A0"}
    muts.append((
        "swap A0,A1",
        [(op, out_w, swap_map.get(in1, in1), swap_map.get(in2, in2)) for op, out_w, in1, in2 in gates],
        POLY,
    ))
    wrong_poly = other_irreducible(M, POLY)
    muts.append((f"wrong poly 0x{wrong_poly:x}", gates, wrong_poly))

    caught = 0
    for label, m_gates, m_poly in muts:
        sym_ok = check_symbolic(m_gates, M, m_poly)
        exh_fail = exhaustive_bitsliced(m_gates, M, m_poly, b_bits, all_ones, stop_on_fail=True) > 0
        assert (not sym_ok) and exh_fail, f"Mutant survived: {label} (sym_ok={sym_ok}, exh_fail={exh_fail})"
        caught += 1

    # 6. Exact F_2 rank and Kraft lower bound
    rank, n_and_tot, n_at_min, w_min, w_act = verify_rank_and_kraft(gates, depth, base_anf, exp_anf)
    dt = time.perf_counter() - t0
    size = 1 << M

    print(f"=== {slp_path.name} ===")
    print(f"  SHA-256          : {sha256}")
    print(f"  Paired contrib   : {cpath.name} (1:1 exact match)")
    print(f"  Gates            : {len(gates)} ({n_and} AND + {n_xor} XOR)")
    print(f"  Output depths    : {out_depths} (max={max_depth}, avg={avg_depth:.2f}, AD={max_and_depth})")
    print(f"  Structural       : PASS (0 alias, 0 dup, 0 ANF-dup, 0 const, 0 dead, 0 reused out)")
    print(f"  Symbolic ANF     : PASS (2,197/2,197 bilinear coeffs exact)")
    print(f"  Exhaustive 2^26  : {size * size:,}/{size * size:,} passed (0 mismatches, {t_exh:.2f}s)")
    print(f"  Fault injection  : {active_gates}/{len(gates)} active (exact over 2^26)")
    print(f"  Mutant controls  : {caught}/{len(muts)} caught (symbolic + exhaustive)")
    print(f"  AND F_2 rank     : {rank}/{n_and_tot} ({n_at_min}/{n_and_tot} at theoretical min pre-AND depth)")
    print(f"  Kraft LB (min_d) : {w_min[0]} D>={w_min[1]} (K(D)={float(w_min[2]):.4f}, K(D-1)={w_min[3]}={float(w_min[3]):.4f} > 1)")
    print(f"  Kraft LB (act_d) : {w_act[0]} D>={w_act[1]} (K(D)={float(w_act[2]):.4f})")
    print(f"  Elapsed          : {dt:.2f}s")


def main():
    assert is_irreducible_f2(POLY, M), f"Polynomial 0x{POLY:x} is not irreducible!"
    gen, exp_tbl, log_tbl = build_log_tables(M, POLY)
    exp_anf = target_bilinear_anf(M, POLY)

    size = 1 << M
    all_ones = (1 << size) - 1
    b_bits = [0] * M
    for b in range(size):
        for i in range(M):
            if (b >> i) & 1:
                b_bits[i] |= 1 << b

    # Cross-check reference formula against scalar shift-and-reduce and log/antilog table
    rng = random.Random(20261219)
    for _ in range(256):
        a = rng.randrange(size)
        b = rng.randrange(size)
        ref_s = gf_mul_scalar(a, b, POLY, M)
        ref_l = 0 if (a == 0 or b == 0) else exp_tbl[log_tbl[a] + log_tbl[b]]
        assert ref_s == ref_l
        bs = gf2_mul_ref_bitsliced(a, [(b >> i) & 1 for i in range(M)], POLY, M)
        assert sum(bs[k] << k for k in range(M)) == ref_l

    print(f"Field check      : GF(2^{M}) mod x^13+x^4+x^3+x+1 (0x{POLY:x}, irred=True, gen=0x{gen:x}, 256 spot checks PASS)")

    if len(sys.argv) > 1:
        targets = [Path(p) for p in sys.argv[1:]]
    else:
        targets = sorted((Path(__file__).resolve().parent / "nist_slp").glob("*.slp"))
    assert targets, "No .slp files found to verify!"
    for tp in targets:
        verify_slp(tp, b_bits, all_ones, gen, exp_tbl, log_tbl, exp_anf)
    print(f"\nALL {len(targets)} CIRCUIT(S) PASSED ALL 9 VERIFICATION GATES.")


if __name__ == "__main__":
    main()
