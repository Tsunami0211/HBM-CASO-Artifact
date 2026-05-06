#!/usr/bin/env python3
"""
Analyze the overhead of 64B sector fetch in GPU L2.

Model: GPU L2 uses 64B sectors. On each L2 miss (= entry in our trace),
if it's the FIRST access to that 64B block in the trace, it fetches 64B
(one extra 32B read from DRAM for the partner).

We count:
- "paired" accesses: the 64B partner also appears in the trace (eventually)
  → with 64B fetch, the partner fetch is "free" (would have been fetched anyway)
- "unpaired" accesses: only one half of 64B block ever accessed
  → 64B fetch costs one extra 32B DRAM read (wasted bandwidth)

Net effect on traffic:
- Saved: second access to same 64B block eliminated (L2 hit instead of DRAM access)
- Cost: extra 32B fetch for unpaired first-accesses

For WRITES with 64B sector: write-back is always 64B, NO RMW needed.
"""
import os, glob
from collections import defaultdict

TRACE_ROOT = "/home/ruizhi/Desktop/HBM-CASO Artifact/GPU_Traces/ramulator2_traces"

WORKLOADS = [
    ("GEMM_Traces_GEMM_Softmax", "GEMM-S"),
    ("GEMM_Traces_GEMM_Base", "GEMM-B"),
    ("DLRM_Traces_DLRM_1024_32", "DLRM-HD"),
    ("DLRM_Traces_DLRM_256_128", "DLRM-HB"),
    ("GNN_Traces_GAT_Cora", "GAT"),
    ("GNN_Traces_GCN_Cora", "GCN"),
    ("HPC_Traces_PENNANT", "PNT"),
    ("HPC_Traces_LAMMPS_LJ", "LJ"),
    ("Rodinia_Traces_NW", "NW"),
    ("Rodinia_Traces_StreamCluster", "SC"),
]


def analyze_trace(trace_file):
    """
    Count 64B block access patterns in the trace.
    """
    # Track all accessed addresses grouped by 64B block
    block_accesses = defaultdict(set)  # block -> set of sub-offsets (0 or 1)
    total_requests = 0
    first_accesses = 0  # first time seeing a 64B block

    seen_blocks = set()

    reqs = []
    for line in open(trace_file):
        parts = line.strip().split()
        if len(parts) < 3:
            continue
        rw = parts[1].upper()
        addr = int(parts[2], 16)
        block = addr & ~0x3F
        sub = (addr >> 5) & 1
        reqs.append((rw, addr, block, sub))
        block_accesses[block].add(sub)
        total_requests += 1

    # Count blocks with both halves vs single half
    both_halves = sum(1 for subs in block_accesses.values() if len(subs) == 2)
    single_half = sum(1 for subs in block_accesses.values() if len(subs) == 1)
    total_blocks = both_halves + single_half

    # With 64B sector fetch:
    # - For "both_halves" blocks: first access fetches 64B, second 32B becomes L2 hit
    #   → saves one DRAM access, costs 0 (partner would have been fetched anyway)
    # - For "single_half" blocks: first access fetches 64B, extra 32B never used
    #   → costs one extra 32B DRAM read (wasted fetch)

    # Count actual saved accesses (second access to same block that would be eliminated)
    seen = set()
    saved = 0
    extra_fetches = 0
    for rw, addr, block, sub in reqs:
        if block not in seen:
            seen.add(block)
            # First access to this block - fetch 64B
            if block_accesses[block] == {sub}:
                # Only this half ever accessed - extra fetch is wasted
                extra_fetches += 1
        else:
            # Block already fetched (64B in L2) - this is now an L2 hit!
            saved += 1

    return total_requests, total_blocks, both_halves, single_half, saved, extra_fetches


print(f"  64B Sector Fetch Analysis: Traffic Impact")
print(f"  {'WL':<8} {'total':>8} {'blocks':>7} {'both%':>6} {'saved':>8} {'extra':>7} {'net_change':>11}")
print("  " + "-" * 62)

for wl, sname in WORKLOADS:
    tot_req, tot_blk, tot_both, tot_single, tot_saved, tot_extra = 0, 0, 0, 0, 0, 0

    for ch in range(16):
        traces = glob.glob(os.path.join(TRACE_ROOT, wl, f"*_ch{ch}.trace"))
        if not traces:
            continue
        req, blk, both, single, saved, extra = analyze_trace(traces[0])
        tot_req += req
        tot_blk += blk
        tot_both += both
        tot_single += single
        tot_saved += saved
        tot_extra += extra

    both_pct = 100.0 * tot_both / tot_blk if tot_blk > 0 else 0
    # Net traffic change: -saved (eliminated) + extra (wasted fetches)
    net = tot_extra - tot_saved
    net_pct = 100.0 * net / tot_req if tot_req > 0 else 0

    print(f"  {sname:<8} {tot_req:>8,} {tot_blk:>7,} {both_pct:>5.1f}% {tot_saved:>8,} {tot_extra:>7,} {net_pct:>+10.2f}%")

print()
print("  saved = DRAM accesses eliminated (2nd access to 64B block → L2 hit)")
print("  extra = wasted 32B fetches (partner never used)")
print("  net_change = (extra - saved) / total, negative = LESS traffic")
print()
print("  With 64B sectors: G-mode ZERO RMW overhead.")
print("  Performance = just nCL+1 (same as R-mode, ~0.1% avg overhead)")
