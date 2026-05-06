#!/usr/bin/env python3
"""
Analyze 32B write coalescing potential for 64B G-mode ECC.
For each 32B write, check if its 64B partner (adjacent 32B) also appears
within a small window, meaning they can be coalesced into a single 64B write.
"""
import os, sys, glob
from collections import defaultdict

TRACE_ROOT = os.path.join(os.path.dirname(__file__), "..", "GPU_Traces", "ramulator2_traces")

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

WINDOW = 16  # coalescing window (number of requests)

def analyze_trace(trace_file):
    """Analyze a single trace file for write coalescing potential."""
    total_reads = 0
    total_writes = 0

    # Collect all writes with their positions
    writes = []  # (position_in_trace, addr)
    pos = 0

    with open(trace_file) as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 3:
                continue
            rw = parts[1]
            addr = int(parts[2], 16)
            if rw == 'W':
                writes.append((pos, addr))
                total_writes += 1
            else:
                total_reads += 1
            pos += 1

    if total_writes == 0:
        return total_reads, total_writes, 0, 0, 0

    # For each write, check if its 64B partner exists within ±WINDOW
    # 64B partner: flip bit 5 (0x20)
    coalesced = 0
    isolated = 0

    # Build a dict: 64B_block_addr -> list of (write_index, sub_offset)
    # sub_offset is 0 or 1 (lower or upper 32B of the 64B block)
    block_writes = defaultdict(list)  # block_addr -> [(write_idx, sub_offset)]
    for i, (pos, addr) in enumerate(writes):
        block_addr = addr & ~0x3F  # 64B aligned
        sub = (addr >> 5) & 1      # 0=lower 32B, 1=upper 32B
        block_writes[block_addr].append((i, sub, pos))

    # For each 64B block, count how many writes have both halves
    paired_writes = 0
    unpaired_writes = 0

    for block_addr, wlist in block_writes.items():
        subs = set(sub for _, sub, _ in wlist)
        if len(subs) == 2:
            # Both halves written at some point - check temporal proximity
            lower = [(i, p) for i, s, p in wlist if s == 0]
            upper = [(i, p) for i, s, p in wlist if s == 1]

            # Greedy matching: for each lower, find closest upper within window
            used_upper = set()
            matched = 0
            for li, lp in lower:
                best = None
                best_dist = float('inf')
                for ui, up in upper:
                    if ui in used_upper:
                        continue
                    dist = abs(lp - up)
                    if dist <= WINDOW and dist < best_dist:
                        best = ui
                        best_dist = dist
                if best is not None:
                    used_upper.add(best)
                    matched += 1

            paired_writes += matched * 2  # each match covers 2 writes
            unpaired_writes += len(wlist) - matched * 2
        else:
            unpaired_writes += len(wlist)

    return total_reads, total_writes, paired_writes, unpaired_writes, len(block_writes)

print(f"{'Workload':<10} {'Reads':>10} {'Writes':>10} {'WR%':>6} {'Paired':>10} {'Isolated':>10} {'Coal%':>7} {'RMW writes':>11}")
print("-" * 85)

for wl in WORKLOADS:
    sname = SHORT[wl]
    trace_dir = os.path.join(TRACE_ROOT, wl)

    tot_r, tot_w, tot_paired, tot_unpaired = 0, 0, 0, 0

    for ch in range(16):
        traces = glob.glob(os.path.join(trace_dir, f"*_ch{ch}.trace"))
        if not traces:
            continue
        r, w, paired, unpaired, _ = analyze_trace(traces[0])
        tot_r += r
        tot_w += w
        tot_paired += paired
        tot_unpaired += unpaired

    if tot_w > 0:
        wr_pct = 100.0 * tot_w / (tot_r + tot_w)
        coal_pct = 100.0 * tot_paired / tot_w
        rmw_writes = tot_unpaired  # these need RMW
        print(f"{sname:<10} {tot_r:>10,} {tot_w:>10,} {wr_pct:>5.1f}% {tot_paired:>10,} {tot_unpaired:>10,} {coal_pct:>6.1f}% {rmw_writes:>11,}")
    else:
        print(f"{sname:<10} {tot_r:>10,} {tot_w:>10,}  0.0%          0          0   N/A           0")

print()
print(f"Window size: {WINDOW} requests")
print("Paired: writes whose 64B partner appears within window (no RMW needed)")
print("Isolated: writes that need RMW (read other 32B half, then write 64B)")
