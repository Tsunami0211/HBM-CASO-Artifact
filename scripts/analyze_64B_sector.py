#!/usr/bin/env python3
"""
Analyze feasibility of 64B L2 sector for G-mode ECC.

Key idea: If GPU L2 uses 64B sectors instead of 32B, both halves of a 64B
ECC block are always co-resident. Write-back is always 64B. No DRAM RMW.

Cost: each L2 miss fetches 64B instead of 32B → extra read traffic.
Benefit: no RMW writes.

We model this by checking: for each 32B access that's the FIRST to its 64B
block, it would trigger a 64B fetch (one extra 32B read). We count these
"extra fetches" as the overhead of 64B sectors.

The trace represents L2-miss traffic. With 64B sectors:
- First access to a 64B block: fetch 64B (2 DRAM reads). 2nd 32B is "free" prefetch.
- Subsequent access to same 64B block: L2 hit (NOT in trace).

But wait - in the original trace, both halves might already appear (as separate misses).
With 64B sectors, the second access to the same 64B block would be an L2 HIT.
So the 64B sector trace has FEWER requests (some reads eliminated) + no RMW reads.

Let's quantify: net traffic change = eliminated_accesses - 0 (no extra, since 64B fetch
replaces 2 separate 32B fetches that were already in the trace).

Actually simpler: with 64B sectors, consecutive accesses to same 64B block are merged.
The first one fetches 64B, subsequent ones hit in L2.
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

# Model an L2 cache with 64B sectors
# Trace = L2 miss stream. With 64B sectors, some consecutive 32B misses become hits.
# Use a simple fully-associative cache model with LRU eviction.
L2_SETS = 32768  # ~2MB L2 in 64B sectors = 32K entries

def simulate_64B_sector_cache(trace_file):
    """
    Simulate trace with 64B sector L2 cache.

    Original trace: each entry is an L2 miss (32B sector cache).
    With 64B sectors:
      - First access to 64B block → L2 miss → fetch 64B from DRAM (1 access at 64B)
      - Second access to same block → L2 hit → NOT sent to DRAM

    We model DRAM traffic as:
      - Each 64B block first-access = 1 DRAM access (covers 64B, writes back 64B)
      - For writes: if block is in cache (dirty), write-back is 64B (no RMW)

    Returns: (orig_reads, orig_writes, new_reads, new_writes_no_rmw)
    """
    # Simple LRU cache for 64B blocks
    cache = OrderedDict()  # block_addr -> dirty_flag

    orig_reads = 0
    orig_writes = 0
    dram_reads = 0   # actual DRAM read requests with 64B sectors
    dram_writes = 0  # actual DRAM write requests (write-back)
    evictions = 0

    for line in open(trace_file):
        parts = line.strip().split()
        if len(parts) < 3:
            continue
        rw = parts[1].upper()
        addr = int(parts[2], 16)
        block = addr & ~0x3F  # 64B block

        if rw == 'R':
            orig_reads += 1
        else:
            orig_writes += 1

        if block in cache:
            # L2 hit - no DRAM access needed
            cache.move_to_end(block)
            if rw == 'W':
                cache[block] = True  # mark dirty
        else:
            # L2 miss - fetch from DRAM
            dram_reads += 1  # fetch the 64B block

            # Evict if full
            if len(cache) >= L2_SETS:
                evicted_block, was_dirty = cache.popitem(last=False)
                if was_dirty:
                    dram_writes += 1  # write-back 64B (no RMW needed, full block in cache)
                evictions += 1

            cache[block] = (rw == 'W')  # set dirty if write

    # Flush remaining dirty blocks
    for block, dirty in cache.items():
        if dirty:
            dram_writes += 1

    return orig_reads, orig_writes, dram_reads, dram_writes


print(f"  64B Sector L2 Cache Model (capacity={L2_SETS} blocks = {L2_SETS*64//1024}KB)")
print(f"  Compares DRAM traffic: original 32B-sector vs 64B-sector L2")
print()
print(f"  {'WL':<8} {'orig_R':>8} {'orig_W':>8} {'orig_tot':>9} {'64s_R':>8} {'64s_W':>8} {'64s_tot':>9} {'traffic_ratio':>14}")
print("  " + "-" * 80)

for wl, sname in WORKLOADS:
    tot_oR, tot_oW, tot_nR, tot_nW = 0, 0, 0, 0

    for ch in range(16):
        traces = glob.glob(os.path.join(TRACE_ROOT, wl, f"*_ch{ch}.trace"))
        if not traces:
            continue
        oR, oW, nR, nW = simulate_64B_sector_cache(traces[0])
        tot_oR += oR
        tot_oW += oW
        tot_nR += nR
        tot_nW += nW

    orig_total = tot_oR + tot_oW
    new_total = tot_nR + tot_nW
    ratio = new_total / orig_total if orig_total > 0 else 0

    print(f"  {sname:<8} {tot_oR:>8,} {tot_oW:>8,} {orig_total:>9,} {tot_nR:>8,} {tot_nW:>8,} {new_total:>9,} {ratio:>13.4f}x")

print()
print("  traffic_ratio < 1.0 means 64B sectors REDUCE total DRAM traffic")
print("  (because L2 hit rate increases with larger sectors)")
print()
print("  Key insight: with 64B sectors, writes are ALWAYS 64B write-back")
print("  (both halves always in L2) → ZERO RMW at DRAM level")
print("  Only cost: slightly more/fewer DRAM accesses depending on spatial locality")
