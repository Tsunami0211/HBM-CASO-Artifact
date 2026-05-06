#!/usr/bin/env python3
"""
Analyze why writes are uncoalesced in G-mode 64B coalescing.
For problematic workloads, check:
1. Do uncoalesced writes have a partner at ALL in the trace? (just too far apart)
2. What's the distance to the nearest partner?
3. Effect of larger buffer sizes (32, 64, 128)
"""
import os, glob
from collections import OrderedDict, defaultdict

TRACE_ROOT = "/home/ruizhi/Desktop/HBM-CASO Artifact/GPU_Traces/ramulator2_traces"

WORKLOADS = [
    "GEMM_Traces_GEMM_Softmax",
    "GEMM_Traces_GEMM_Base",
    "DLRM_Traces_DLRM_1024_32",
    "DLRM_Traces_DLRM_256_128",
    "GNN_Traces_GAT_Cora",
    "GNN_Traces_GCN_Cora",
    "HPC_Traces_PENNANT",
    "HPC_Traces_LAMMPS_LJ",
    "Rodinia_Traces_NW",
    "Rodinia_Traces_StreamCluster",
]

SHORT = {
    "GEMM_Traces_GEMM_Softmax": "GEMM-S",
    "GEMM_Traces_GEMM_Base": "GEMM-B",
    "DLRM_Traces_DLRM_1024_32": "DLRM-HD",
    "DLRM_Traces_DLRM_256_128": "DLRM-HB",
    "GNN_Traces_GAT_Cora": "GAT",
    "GNN_Traces_GCN_Cora": "GCN",
    "HPC_Traces_PENNANT": "PNT",
    "HPC_Traces_LAMMPS_LJ": "LJ",
    "Rodinia_Traces_NW": "NW",
    "Rodinia_Traces_StreamCluster": "SC",
}

def simulate_buffer(writes, buf_size):
    """Simulate FIFO coalescing buffer with given size. Returns (coalesced, rmw) counts."""
    buffer = OrderedDict()  # block_addr -> write_index
    coalesced = 0
    rmw = 0

    for i, (_, addr) in enumerate(writes):
        block_addr = addr & ~0x3F
        if block_addr in buffer:
            buffer.pop(block_addr)
            coalesced += 2
        else:
            if len(buffer) >= buf_size:
                buffer.popitem(last=False)
                rmw += 1
            buffer[block_addr] = i

    # Flush remaining
    rmw += len(buffer)
    return coalesced, rmw

def analyze_partner_existence(writes):
    """Check if each write has a partner somewhere in the trace."""
    # Group writes by 64B block
    block_writes = defaultdict(list)
    for i, (pos, addr) in enumerate(writes):
        block = addr & ~0x3F
        sub = (addr >> 5) & 1
        block_writes[block].append((i, sub))

    has_partner = 0
    no_partner = 0

    for block, wlist in block_writes.items():
        subs = set(s for _, s in wlist)
        if len(subs) == 2:
            has_partner += len(wlist)
        else:
            no_partner += len(wlist)

    return has_partner, no_partner

def analyze_trace(trace_file):
    """Parse trace and extract writes with their positions."""
    writes = []  # (position_in_write_stream, addr)
    pos = 0
    total_reqs = 0
    for line in open(trace_file):
        parts = line.strip().split()
        if len(parts) < 3:
            continue
        total_reqs += 1
        if parts[1] == 'W':
            writes.append((pos, int(parts[2], 16)))
            pos += 1
    return writes, total_reqs

# Main analysis
print("=" * 90)
print("  G-mode 64B Write Coalescing Analysis")
print("=" * 90)

# Part 1: Buffer size sweep
print(f"\n  Part 1: Coalescing rate vs buffer size")
print(f"  {'WL':<8}", end="")
for bs in [8, 16, 32, 64, 128]:
    print(f" {'buf='+str(bs):>8}", end="")
print(f" {'no_part%':>9}")
print("  " + "-" * 62)

for wl in WORKLOADS:
    sname = SHORT[wl]
    all_writes = []

    for ch in range(16):
        traces = glob.glob(os.path.join(TRACE_ROOT, wl, f"*_ch{ch}.trace"))
        if not traces:
            continue
        writes, _ = analyze_trace(traces[0])
        all_writes.extend(writes)

    if not all_writes:
        continue

    # Partner existence
    has_p, no_p = analyze_partner_existence(all_writes)
    no_p_pct = 100.0 * no_p / len(all_writes) if all_writes else 0

    print(f"  {sname:<8}", end="")
    for bs in [8, 16, 32, 64, 128]:
        coal, rmw = simulate_buffer(all_writes, bs)
        coal_pct = 100.0 * coal / len(all_writes)
        print(f" {coal_pct:>7.1f}%", end="")
    print(f" {no_p_pct:>8.1f}%")

# Part 2: Detailed analysis for problematic workloads
print(f"\n  Part 2: Write-back pattern analysis (consecutive writes to same 128B line)")
print(f"  {'WL':<8} {'writes':>8} {'in_128B_burst%':>15} {'avg_burst_len':>14} {'64B_pair_in_burst%':>19}")
print("  " + "-" * 70)

for wl in ["HPC_Traces_PENNANT", "HPC_Traces_LAMMPS_LJ", "Rodinia_Traces_NW"]:
    sname = SHORT[wl]
    total_writes = 0
    burst_writes = 0
    burst_count = 0
    burst_pairs = 0

    for ch in range(16):
        traces = glob.glob(os.path.join(TRACE_ROOT, wl, f"*_ch{ch}.trace"))
        if not traces:
            continue

        writes, _ = analyze_trace(traces[0])
        total_writes += len(writes)

        # Find bursts: consecutive writes to same 128B cache line
        i = 0
        while i < len(writes):
            line_addr = writes[i][1] & ~0x7F  # 128B aligned
            burst = [writes[i][1]]
            j = i + 1
            while j < len(writes) and (writes[j][1] & ~0x7F) == line_addr:
                burst.append(writes[j][1])
                j += 1

            if len(burst) > 1:
                burst_count += 1
                burst_writes += len(burst)
                # Check for 64B pairs within burst
                blocks_in_burst = set(a & ~0x3F for a in burst)
                for block in blocks_in_burst:
                    subs = set((a >> 5) & 1 for a in burst if (a & ~0x3F) == block)
                    if len(subs) == 2:
                        burst_pairs += 1
            i = j

    burst_pct = 100.0 * burst_writes / total_writes if total_writes else 0
    avg_len = burst_writes / burst_count if burst_count else 0
    pair_pct = 100.0 * burst_pairs * 2 / burst_writes if burst_writes else 0

    print(f"  {sname:<8} {total_writes:>8,} {burst_pct:>14.1f}% {avg_len:>13.1f} {pair_pct:>18.1f}%")

print()
print("  Insight: 'no_part%' = writes whose 64B partner NEVER appears in the trace")
print("  (even infinite buffer can't coalesce these)")
