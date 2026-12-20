import json
import os
import re
import subprocess
import sys

BENCH_DIR = "/working_dir/c_b2d6ab2743877233/artifacts/file_generation/ttl=63d/intermediate/bench"


def parse_slp(path):
    with open(path, "r") as f:
        lines = [l.strip() for l in f if l.strip()]

    gates = []
    in_map = {}
    for i in range(13):
        in_map[f"A{i}"] = f"A[{i}]"
        in_map[f"B{i}"] = f"B[{i}]"
        in_map[f"x{i}"] = f"A[{i}]"
        in_map[f"y{i}"] = f"B[{i}]"

    out_wires = [f"C{i}" for i in range(13)]
    in_slp_block = False
    is_nist = any(l.startswith("begin SLP") for l in lines)

    for l in lines:
        if l.startswith("# Output wires:"):
            out_wires = l.split(":", 1)[1].strip().split()
            continue
        if l.startswith("#"):
            continue
        if is_nist:
            if l == "begin SLP":
                in_slp_block = True
                continue
            if l == "end SLP":
                in_slp_block = False
                continue
            if not in_slp_block:
                continue
            parts = l.split()
            op, dst, a, b = parts[0], parts[1], parts[2], parts[3]
            gates.append((op, dst, a, b))
        else:
            # infix: dst = a op b
            m_alias = re.match(r"^C(\d+)\s*=\s*(\S+)$", l)
            if m_alias:
                out_wires[int(m_alias.group(1))] = m_alias.group(2)
                continue
            m = re.match(r"^(\S+)\s*=\s*(\S+)\s*([\+\*\^&x])\s*(\S+)$", l)
            if not m:
                continue
            dst, a, sym, b = m.groups()
            op = "XOR" if sym in ("+", "^") else "AND"
            gates.append((op, dst, a, b))

    # Check if outputs are Z0..Z12 in Swapnil
    defined = {g[1] for g in gates}
    if not all(w in defined for w in out_wires):
        if all(f"Z{i}" in defined for i in range(13)):
            out_wires = [f"Z{i}" for i in range(13)]
        elif all(f"c{i}" in defined for i in range(13)):
            out_wires = [f"c{i}" for i in range(13)]
    assert all(w in defined for w in out_wires), f"Missing outputs in {path}: {out_wires}"
    return gates, in_map, out_wires


def build_schoolbook():
    gates = []
    in_map = {}
    for i in range(13):
        in_map[f"A{i}"] = f"A[{i}]"
        in_map[f"B{i}"] = f"B[{i}]"
    # Degree-24 product p[0..24]
    p = {}
    t_idx = 0
    for i in range(13):
        for j in range(13):
            r = i + j
            w = f"m_{i}_{j}"
            gates.append(("AND", w, f"A{i}", f"B{j}"))
            if r not in p:
                p[r] = w
            else:
                t_idx += 1
                nw = f"s_{t_idx}"
                gates.append(("XOR", nw, p[r], w))
                p[r] = nw
    # Reduce mod x^13 + x^4 + x^3 + x + 1 from r=24 down to 13
    for r in range(24, 12, -1):
        src = p[r]
        for off in (0, 1, 3, 4):
            tgt = r - 13 + off
            t_idx += 1
            nw = f"r_{t_idx}"
            gates.append(("XOR", nw, p[tgt], src))
            p[tgt] = nw
    out_wires = [p[i] for i in range(13)]
    return gates, in_map, out_wires


def emit_c_func(name, gates, in_map, out_wires, isa):
    if isa == "avx2":
        vtype = "__m256i"
        vand = "_mm256_and_si256"
        vxor = "_mm256_xor_si256"
    else:
        vtype = "__m512i"
        vand = "_mm512_and_si512"
        vxor = "_mm512_xor_si512"

    lines = []
    lines.append(f"__attribute__((noinline)) void mul_{name}(const {vtype} * restrict A, const {vtype} * restrict B, {vtype} * restrict C) {{")
    # Load inputs into locals
    for i in range(13):
        lines.append(f"    {vtype} a_{i} = A[{i}];")
    for i in range(13):
        lines.append(f"    {vtype} b_{i} = B[{i}];")

    var_map = {}
    for k, v in in_map.items():
        if v.startswith("A["):
            idx = int(v[2:-1])
            var_map[k] = f"a_{idx}"
        else:
            idx = int(v[2:-1])
            var_map[k] = f"b_{idx}"

    declared = set()
    for idx, (op, dst, a, b) in enumerate(gates):
        cname = f"w_{dst}"
        fn = vand if op == "AND" else vxor
        va = var_map[a]
        vb = var_map[b]
        if cname not in declared:
            lines.append(f"    {vtype} {cname} = {fn}({va}, {vb});")
            declared.add(cname)
        else:
            lines.append(f"    {cname} = {fn}({va}, {vb});")
        var_map[dst] = cname

    for i, ow in enumerate(out_wires):
        lines.append(f"    C[{i}] = {var_map[ow]};")
    lines.append("}")
    return "\n".join(lines)


CIRCUITS = [
    ("schoolbook_361g", None, "Schoolbook (PQClean)", 361, 169, 192, 7),
    ("verifyhash_348g", "circuits/verifyhash_348g.slp", "VerifyHash 48-AND", 348, 48, 300, 28),
    ("swapnil_283g", "circuits/swapnil_283g.slp", "Swapnil Jain (2026)", 283, 94, 189, 29),
    ("ours_264g_d30", "reuse_allowed_slp/gf8192-13-4-3-1-0-mult-264g-d30-48a-reuse.slp", "Ours 264g (48A, reuse)", 264, 48, 216, 30),
    ("ours_265g_d29", "nist_slp/gf8192-13-4-3-1-0-mult-265g-d29-48a.slp", "Ours 265g (48A, d29)", 265, 48, 217, 29),
    ("ours_268g_d25", "nist_slp/gf8192-13-4-3-1-0-mult-268g-d25-48a.slp", "Ours 268g (48A, d25)", 268, 48, 220, 25),
    ("ours_269g_d11", "nist_slp/gf8192-13-4-3-1-0-mult-269g-d11.slp", "Ours 269g (90A, d11)", 269, 90, 179, 11),
    ("ours_272g_d9", "nist_slp/gf8192-13-4-3-1-0-mult-272g-d9.slp", "Ours 272g (90A, d9)", 272, 90, 182, 9),
    ("ours_289g_d8", "nist_slp/gf8192-13-4-3-1-0-mult-289g-d8.slp", "Ours 289g (98A, d8)", 289, 98, 191, 8),
]


def parse_objdump_stats(bin_path, func_names):
    out = subprocess.check_output(["objdump", "-d", bin_path], text=True)
    stats = {}
    cur = None
    for line in out.splitlines():
        m = re.match(r"^[0-9a-f]+\s+<mul_([^>]+)>:", line)
        if m:
            cur = m.group(1)
            if cur in func_names:
                stats[cur] = {"total_insns": 0, "logic_insns": 0, "stack_mem_insns": 0, "vpternlog": 0}
            else:
                cur = None
            continue
        if cur is not None:
            if not line.strip():
                cur = None
                continue
            parts = line.split("\t")
            if len(parts) >= 3:
                asm = parts[2].strip()
                stats[cur]["total_insns"] += 1
                op = asm.split()[0]
                if any(op.startswith(p) for p in ("vpand", "vpxor", "vpternlog")):
                    stats[cur]["logic_insns"] += 1
                if op.startswith("vpternlog"):
                    stats[cur]["vpternlog"] += 1
                if "(%rsp)" in asm or "(%rbp)" in asm:
                    if not (op.startswith("push") or op.startswith("pop")):
                        stats[cur]["stack_mem_insns"] += 1
    return stats


def run_for_isa(isa):
    vtype = "__m256i" if isa == "avx2" else "__m512i"
    nlanes = 256 if isa == "avx2" else 512
    c_parts = [
        "#include <immintrin.h>",
        "#include <stdint.h>",
        "#include <stdio.h>",
        "#include <stdlib.h>",
        "#include <string.h>",
        "#include <x86intrin.h>",
        "",
        "static uint16_t gf_mul_ref(uint16_t a, uint16_t b) {",
        "    uint32_t res = 0;",
        "    for (int i = 0; i < 13; i++) {",
        "        if ((b >> i) & 1) res ^= ((uint32_t)a << i);",
        "    }",
        "    for (int i = 24; i >= 13; i--) {",
        "        if ((res >> i) & 1) res ^= (0x201Bu << (i - 13));",
        "    }",
        "    return (uint16_t)res;",
        "}",
        "",
        "static inline uint64_t rdtscp_now(void) {",
        "    unsigned int aux;",
        "    return __rdtscp(&aux);",
        "}",
        "",
    ]

    parsed = []
    for cid, relpath, label, tot, na, nx, depth in CIRCUITS:
        if relpath is None:
            gates, in_map, out_wires = build_schoolbook()
        else:
            gates, in_map, out_wires = parse_slp(os.path.join(BENCH_DIR, relpath))
        assert len(gates) == tot, f"{cid}: expected {tot}, got {len(gates)}"
        c_parts.append(emit_c_func(cid, gates, in_map, out_wires, isa))
        c_parts.append("")
        parsed.append((cid, label, tot, na, nx, depth))

    c_parts.append(f"typedef void (*mul_fn)(const {vtype}*, const {vtype}*, {vtype}*);")
    c_parts.append("struct entry { const char *id; mul_fn fn; };")
    c_parts.append("static struct entry ENTRIES[] = {")
    for cid, *_ in parsed:
        c_parts.append(f'    {{"{cid}", mul_{cid}}},')
    c_parts.append("};")

    c_parts.append(f"""
static int cmp_double(const void *a, const void *b) {{
    double da = *(const double*)a, db = *(const double*)b;
    return (da > db) - (da < db);
}}

static int verify_fn(mul_fn fn) {{
    {vtype} A[13], B[13], C[13];
    uint64_t a_words[13][{nlanes//64}], b_words[13][{nlanes//64}], c_words[13][{nlanes//64}];
    uint64_t st = 0x123456789abcdef0ULL;
    for (int batch = 0; batch < 16; batch++) {{
        memset(a_words, 0, sizeof(a_words));
        memset(b_words, 0, sizeof(b_words));
        uint16_t av[{nlanes}], bv[{nlanes}];
        for (int k = 0; k < {nlanes}; k++) {{
            st ^= st << 13; st ^= st >> 7; st ^= st << 17;
            av[k] = (uint16_t)(st & 0x1FFF);
            st ^= st << 13; st ^= st >> 7; st ^= st << 17;
            bv[k] = (uint16_t)(st & 0x1FFF);
            int w = k / 64, bit = k % 64;
            for (int i = 0; i < 13; i++) {{
                if ((av[k] >> i) & 1) a_words[i][w] |= (1ULL << bit);
                if ((bv[k] >> i) & 1) b_words[i][w] |= (1ULL << bit);
            }}
        }}
        for (int i = 0; i < 13; i++) {{
            memcpy(&A[i], a_words[i], sizeof({vtype}));
            memcpy(&B[i], b_words[i], sizeof({vtype}));
        }}
        fn(A, B, C);
        for (int i = 0; i < 13; i++) memcpy(c_words[i], &C[i], sizeof({vtype}));
        for (int k = 0; k < {nlanes}; k++) {{
            int w = k / 64, bit = k % 64;
            uint16_t got = 0;
            for (int i = 0; i < 13; i++) {{
                if ((c_words[i][w] >> bit) & 1) got |= (1u << i);
            }}
            uint16_t exp = gf_mul_ref(av[k], bv[k]);
            if (got != exp) return 0;
        }}
    }}
    return 1;
}}

int main(void) {{
    const int N_RUNS = 15;
    const int ITERS = 40000;
    {vtype} A[16][13], B[16][13], C[16][13];
    memset(A, 0x5A, sizeof(A));
    memset(B, 0x3C, sizeof(B));
    memset(C, 0, sizeof(C));

    int n = (int)(sizeof(ENTRIES)/sizeof(ENTRIES[0]));
    for (int idx = 0; idx < n; idx++) {{
        if (!verify_fn(ENTRIES[idx].fn)) {{
            fprintf(stderr, "VERIFY FAILED: %s\\n", ENTRIES[idx].id);
            return 1;
        }}
        // Warmup
        for (int i = 0; i < 5000; i++) ENTRIES[idx].fn(A[i & 15], B[i & 15], C[i & 15]);

        double tp[N_RUNS], lat[N_RUNS];
        for (int r = 0; r < N_RUNS; r++) {{
            uint64_t t0 = rdtscp_now();
            for (int i = 0; i < ITERS; i++) {{
                ENTRIES[idx].fn(A[i & 15], B[i & 15], C[i & 15]);
            }}
            uint64_t t1 = rdtscp_now();
            tp[r] = (double)(t1 - t0) / (double)ITERS;

            uint64_t l0 = rdtscp_now();
            for (int i = 0; i < ITERS; i++) {{
                ENTRIES[idx].fn(C[0], B[0], C[0]);
            }}
            uint64_t l1 = rdtscp_now();
            lat[r] = (double)(l1 - l0) / (double)ITERS;
        }}
        qsort(tp, N_RUNS, sizeof(double), cmp_double);
        qsort(lat, N_RUNS, sizeof(double), cmp_double);
        volatile uint64_t sink = 0;
        memcpy((void*)&sink, &C[0][0], 8);
        printf("%s %.2f %.2f\\n", ENTRIES[idx].id, tp[N_RUNS/2], lat[N_RUNS/2]);
    }}
    return 0;
}}
""")

    c_path = os.path.join(BENCH_DIR, f"bench_{isa}.c")
    bin_path = os.path.join(BENCH_DIR, f"bench_{isa}")
    with open(c_path, "w") as f:
        f.write("\n".join(c_parts))

    flags = ["-O3", "-mavx2", "-mno-avx512f"] if isa == "avx2" else ["-O3", "-mavx512f", "-mavx512bw", "-mavx512vl"]
    subprocess.check_call(["gcc", *flags, c_path, "-o", bin_path])
    out = subprocess.check_output([bin_path], text=True)
    obj_stats = parse_objdump_stats(bin_path, {c[0] for c in CIRCUITS})

    results = {}
    for line in out.strip().splitlines():
        cid, tp, lat = line.split()
        results[cid] = {
            "tp_cycles": float(tp),
            "lat_cycles": float(lat),
            **obj_stats[cid],
        }
    return results


if __name__ == "__main__":
    all_res = {}
    for isa in ("avx2", "avx512"):
        print(f"=== Running {isa.upper()} ===")
        all_res[isa] = run_for_isa(isa)
        for cid, _rel, label, tot, na, nx, depth in CIRCUITS:
            r = all_res[isa][cid]
            print(
                f"{cid:16s} | {tot:3d}g ({na:3d}A+{nx:3d}X, d={depth:2d}) | "
                f"TP={r['tp_cycles']:6.1f} cyc | LAT={r['lat_cycles']:6.1f} cyc | "
                f"insns={r['total_insns']:3d} (logic={r['logic_insns']:3d}, tern={r['vpternlog']:3d}, stack={r['stack_mem_insns']:3d})"
            )
    with open(os.path.join(BENCH_DIR, "bench_results.json"), "w") as f:
        json.dump(all_res, f, indent=2)
