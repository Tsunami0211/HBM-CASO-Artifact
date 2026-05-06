#!/usr/bin/env python3
"""
For uncoalesced writes (no write-partner in buffer), check if the 64B partner
was recently READ. If so, the data is in L2 cache and can be included in
64B write-back without DRAM RMW.

Key insight: GPU L2 fetches 32B sectors. If partner sector was read (even if
not written), it's in the cache. The MC can read it from L2 (not DRAM) to
form the 64B write. This has zero DRAM overhead.

Analysis: for each write, check if partner address appears as R within the
last N requests (modeling L2 residency window).
"""
import os, glob
from collections import OrderedDict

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

BUF_SIZE = 16  # write coalescing buffer
L2_WINDOW = 1024  # L2 residency: if partner was accessed within last N requests, it's cached

def analyze_trace(trace_file):
    """
    Returns stats:
    - total_writes, coalesced, rmw_needed, rmw_but_partner_in_l2
    """
    # Parse all requests
    requests = []
    for line in open(trace_file):
        parts = line.strip().split()
        if len(parts) < 3:
            continue
        rw = parts[1].upper()
        addr = int(parts[2], 16)
        requests.append((rw, addr))

    # Pass 1: identify uncoalesced writes (same as before)
    buffer = OrderedDict()
    rmw_set = set()
    coalesced_set = set()
    write_indices = []

    for i, (rw, addr) in enumerate(requests):
        if rw != 'W':
            continue
        write_indices.append(i)
        block_addr = addr & ~0x3F
        if block_addr in buffer:
            partner_idx = buffer.pop(block_addr)
            coalesced_set.add(partner_idx)
            coalesced_set.add(i)
        else:
            if len(buffer) >= BUF_SIZE:
                oldest_block, oldest_idx = buffer.popitem(last=False)
                rmw_set.add(oldest_idx)
            buffer[block_addr] = i

    for block_addr, idx in buffer.items():
        rmw_set.add(idx)

    # Pass 2: for each RMW write, check if partner was recently accessed (R or W)
    # Build a "last access" map: for each address, when was it last accessed
    last_access = {}  # addr -> request_index
    partner_in_l2 = 0
    partner_not_in_l2 = 0

    for i, (rw, addr) in enumerate(requests):
        last_access[addr] = i

    # Now check each RMW write
    # We need to check if at position i, the partner was accessed within [i-L2_WINDOW, i)
    # Rebuild: scan sequentially and maintain recent access window
    recent = {}  # addr -> most_recent_position (within window)

    rmw_partner_cached = 0
    rmw_partner_not_cached = 0

    # Efficient: just check last_access relative to position
    # For each RMW write at position i, partner is at addr^0x20
    # Check if last_access[partner] exists and last_access[partner] > i - L2_WINDOW
    for idx in rmw_set:
        rw, addr = requests[idx]
        partner = addr ^ 0x20
        partner_last = last_access.get(partner, -1)

        # Check: was partner accessed before this write AND within L2 window?
        # (accessed BEFORE means the data could be in L2 when we need it)
        if partner_last >= 0 and partner_last < idx and (idx - partner_last) <= L2_WINDOW:
            rmw_partner_cached += 1
        elif partner_last >= 0 and partner_last > idx:
            # Partner accessed AFTER this write - could still help with prefetch
            # For now count as not cached (conservative)
            rmw_partner_not_cached += 1
        else:
            rmw_partner_not_cached += 1

    total_writes = len(write_indices)
    coalesced = len(coalesced_set)

    return total_writes, coalesced, rmw_partner_cached, rmw_partner_not_cached


print(f"  Write Coalescing + L2 Partner Analysis (buf={BUF_SIZE}, L2_window={L2_WINDOW})")
print(f"  {'WL':<8} {'writes':>8} {'coal%':>7} {'rmw':>6} {'L2_hit':>7} {'L2_miss':>8} {'final_rmw%':>11}")
print("  " + "-" * 65)

for wl, sname in WORKLOADS:
    tot_w, tot_coal, tot_l2hit, tot_l2miss = 0, 0, 0, 0

    for ch in range(16):
        traces = glob.glob(os.path.join(TRACE_ROOT, wl, f"*_ch{ch}.trace"))
        if not traces:
            continue
        w, coal, l2hit, l2miss = analyze_trace(traces[0])
        tot_w += w
        tot_coal += coal
        tot_l2hit += l2hit
        tot_l2miss += l2miss

    if tot_w > 0:
        coal_pct = 100.0 * tot_coal / tot_w
        final_rmw = tot_l2miss
        final_rmw_pct = 100.0 * final_rmw / tot_w
        l2hit_pct = 100.0 * tot_l2hit / (tot_l2hit + tot_l2miss) if (tot_l2hit + tot_l2miss) > 0 else 0
        print(f"  {sname:<8} {tot_w:>8,} {coal_pct:>6.1f}% {tot_l2hit+tot_l2miss:>6,} {tot_l2hit:>7,} {tot_l2miss:>8,} {final_rmw_pct:>10.2f}%")

print()
print("  coal% = writes coalesced in write buffer (no RMW)")
print("  L2_hit = RMW avoided (partner recently accessed, in L2 cache)")
print("  L2_miss = actual RMW needed (partner not in L2)")
print("  final_rmw% = fraction of ALL writes that truly need DRAM RMW")
