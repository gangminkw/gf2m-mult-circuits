#!/usr/bin/env python3
"""
Hardened standalone verifier for Classic McEliece GF(2^12) multiplication
mod (x^12 + x^3 + 1) [0x1009] in strict NIST (usnistgov/Circuits) SLP format.

Python 3 standard library only. Checks:
  1. Strict NIST SLP syntax (no trailing periods), block nesting/counts,
     Inputs/Outputs/Internal/GateSyntax declarations, and Tally/Depth metadata.
  2. Structural DAG validity: 2-input {AND, XOR} only, no self-input gates,
     no syntactic or semantic (ANF) duplicate gates, no constant-valued gates,
     no unused inputs, no reused outputs, no unreachable/zero-fanout internals.
  3. Independent irreducibility check for x^12 + x^3 + 1 (0x1009) over GF(2).
  4. Exact symbolic ANF verification across all 12 outputs (equivalent to all 2^24 inputs).
  5. Exhaustive bit-sliced check over all 4,096 x 4,096 = 16,777,216 input pairs,
     plus reference spot-check against scalar carry-less multiply + mod and log/antilog.
  6. Exact symbolic single-gate fault injection over all 2^24 inputs (no blind spots).
  7. Must-fail mutant controls (gate flips, operand rewires, input swap, wrong modulus).
  8. Exact Kraft sum lower-bound proof check for the 81-AND bilinear decomposition:
     verifies F_2 rank 81/81, minimal pre-AND depths, and Kraft(C11, D=6) = 45/32 = 1.40625 > 1.
"""

import hashlib
import random
import re
import sys
from collections import Counter, defaultdict, deque
from fractions import Fraction
from pathlib import Path

M = 12
POLY = 0x1009
EXPECTED_TOTAL = 207
EXPECTED_AND = 81
EXPECTED_XOR = 126
EXPECTED_DEPTH = 7
EXPECTED_AND_DEPTH = 1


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
    state = "outside"  # outside -> circuit -> slp -> after_slp -> after_circuit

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
            f"Line {lineno}: trailing period is not valid NIST usnistgov/Circuits syntax: {line!r}"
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
    assert (meta["begin_circuit"], meta["end_circuit"], meta["begin_slp"], meta["end_slp"]) == (1, 1, 1, 1), (
        f"Expected exactly 1 of each begin/end block, got {meta}"
    )
    assert meta["inputs"] is not None, "Missing Inputs: declaration"
    assert meta["outputs"] is not None, "Missing Outputs: declaration"
    assert meta["internal"] is not None, "Missing Internal: declaration"
    assert meta["gate_syntax"] == "GateName Output Inputs", (
        f"Unexpected GateSyntax: {meta['gate_syntax']!r}"
    )
    return gates, meta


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
    raise AssertionError(f"Polynomial 0x{poly:x} has no multiplicative generator (not irreducible)")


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


def verify_kraft_lower_bound(gates, depth: dict[str, int], base_anf: dict[str, frozenset[int]], exp_anf):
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
            assert depth[out_w] == min_d, f"{out_w}: actual depth {depth[out_w]} != theoretical min {min_d}"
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
    assert rank == len(and_info) == EXPECTED_AND, f"Expected rank {EXPECTED_AND}, got {rank}"

    kraft_d6 = {}
    for k in range(M):
        mask = post_mask[f"C{k}"]
        terms = [and_info[r] for r in range(len(and_info)) if (mask >> r) & 1]
        xor_vec = 0
        for _, _, _, vec in terms:
            xor_vec ^= vec
        assert xor_vec == anf_to_bitvec(exp_anf[k])
        k6 = sum((Fraction(2) ** (t[1] - 6) for t in terms), Fraction(0))
        kraft_d6[f"C{k}"] = (k6, len(terms), dict(sorted(Counter(t[1] for t in terms).items())))

    assert kraft_d6["C11"][0] == Fraction(45, 32) and kraft_d6["C11"][0] > 1, (
        f"Unexpected Kraft(C11, D=6): {kraft_d6['C11']}"
    )
    return rank, kraft_d6


def verify_slp(slp_path: Path):
    gates, meta = parse_nist_slp(slp_path)
    sha256 = hashlib.sha256(slp_path.read_bytes()).hexdigest()

    assert is_irreducible_f2(POLY, M), f"Polynomial 0x{POLY:x} is not irreducible!"
    gen, exp_tbl, log_tbl = build_log_tables(M, POLY)

    expected_inputs = [f"A{i}" for i in range(M)] + [f"B{i}" for i in range(M)]
    expected_outputs = [f"C{i}" for i in range(M)]
    assert meta["inputs"] == expected_inputs, f"Unexpected Inputs: {meta['inputs']}"
    assert meta["outputs"] == expected_outputs, f"Unexpected Outputs: {meta['outputs']}"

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
    assert out_set.issubset(gate_by_out.keys()), f"Missing output gates: {out_set - set(gate_by_out)}"
    actual_internals = [w for w in assigned_order if w not in out_set]
    assert set(meta["internal"]) == set(actual_internals) and len(meta["internal"]) == len(actual_internals), (
        "Internal: declaration does not match assigned internal wires"
    )
    assert not self_input, f"Self-input gates found: {self_input}"
    assert not syntactic_dups, f"Syntactic duplicate gates found: {syntactic_dups}"
    assert not [c for c in expected_outputs if uses[c]], "Output wire reused as gate input"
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
    max_and_depth = max(and_depth[f"C{k}"] for k in range(M))
    assert (len(gates), n_and, n_xor) == (EXPECTED_TOTAL, EXPECTED_AND, EXPECTED_XOR)
    assert max_depth == EXPECTED_DEPTH and max_and_depth == EXPECTED_AND_DEPTH
    if meta["tally"] is not None:
        assert meta["tally"] == (2 * M, M, len(gates), n_and, n_xor), f"Tally mismatch: {meta['tally']}"
    if meta["depth_gate"] is not None:
        assert meta["depth_gate"] == max_depth, f"Depth(Gate) mismatch: {meta['depth_gate']} != {max_depth}"
    if meta["depth_outputs"] is not None:
        assert meta["depth_outputs"] == out_depths, f"Per-output depth mismatch: {meta['depth_outputs']} != {out_depths}"
    if meta["depth_and"] is not None:
        assert meta["depth_and"] == max_and_depth, f"Depth(AND) mismatch: {meta['depth_and']} != {max_and_depth}"

    # 2. Exact symbolic ANF verification + semantic duplicate & constant checks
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
    assert not semantic_dups, f"Semantic (ANF) duplicate gates found: {semantic_dups}"

    exp_anf = target_bilinear_anf(M, POLY)
    assert all(base_anf[f"C{k}"] == exp_anf[k] for k in range(M)), "Symbolic ANF mismatch!"

    # 3. Exhaustive bit-sliced verification over all 4,096 x 4,096 = 16,777,216 input pairs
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

    mismatches = exhaustive_bitsliced(gates, M, POLY, b_bits, all_ones)
    assert mismatches == 0, f"Exhaustive verification failed with {mismatches} mismatches!"

    # 4. Exact symbolic single-gate fault injection (covers ALL 2^24 inputs with zero blind spots)
    active_gates = 0
    for fidx in range(len(gates)):
        f_env = eval_anf(gates, M, fault_idx=fidx, base_env=base_anf)
        if any(f_env[f"C{k}"] != exp_anf[k] for k in range(M)):
            active_gates += 1
    assert active_gates == len(gates), f"Dead gate found: {active_gates}/{len(gates)} active"

    # 5. Must-fail mutant controls (each must fail BOTH symbolic and exhaustive checks)
    ctl_rng = random.Random(3)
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

    # 6. Exact Kraft sum lower-bound verification for this 81-AND bilinear decomposition
    rank, kraft_d6 = verify_kraft_lower_bound(gates, depth, base_anf, exp_anf)
    c11_kraft, c11_cnt, c11_dist = kraft_d6["C11"]

    print(f"File             : {slp_path.name}")
    print(f"SHA-256          : {sha256}")
    print(f"Modulus          : x^12 + x^3 + 1 (0x{POLY:x}, irreducible=True, gen=0x{gen:x})")
    print(f"NIST syntax      : PASS (no trailing periods; declarations & metadata verified)")
    print(f"Gates            : {len(gates)} ({n_and} AND + {n_xor} XOR)")
    print(f"Output depths    : {out_depths} (max = {max_depth})")
    print(f"AND depth        : {max_and_depth}")
    print(f"Duplicates       : 0 syntactic, 0 semantic (ANF), 0 self-input, 0 constant")
    print(f"Symbolic ANF     : PASS (exact match on all {M} outputs)")
    print(f"Exhaustive check : {size * size - mismatches:,}/{size * size:,} passed (mismatches={mismatches})")
    print(f"Fault injection  : {active_gates}/{len(gates)} gates active (exact symbolic over 2^24 inputs)")
    print(f"Mutant controls  : {caught}/{len(muts)} caught (symbolic + exhaustive)")
    print(f"81-AND F_2 rank  : {rank}/{EXPECTED_AND} (all AND gates at theoretical min depth)")
    print(f"Kraft(C11, D=6)  : {c11_kraft} ({float(c11_kraft):.5f}) > 1 | terms={c11_cnt}, depth dist={c11_dist}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("gf4096-12-3-0-mult-207g-d7.slp")
    verify_slp(target)
