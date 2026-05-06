#!/bin/bash
# G-mode with coalescing buffer: compare baseline vs G-mode(orig) vs G-mode(coalesced)
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RAMULATOR="$ARTIFACT_ROOT/ramulator2/build/ramulator2"
ORIG_TRACES="$ARTIFACT_ROOT/GPU_Traces/ramulator2_traces"
COAL_TRACES="$ARTIFACT_ROOT/GPU_Traces/gmode_coalesced_traces"
OUTPUT_DIR="$ARTIFACT_ROOT/results/performance/gmode_coalesced"
LOG_DIR="$OUTPUT_DIR/logs"
RESULT_CSV="$OUTPUT_DIR/results.csv"

mkdir -p "$OUTPUT_DIR" "$LOG_DIR"

WORKLOADS=(
    "GEMM_Traces_GEMM_Softmax"
    "GEMM_Traces_GEMM_Base"
    "DLRM_Traces_DLRM_1024_32"
    "DLRM_Traces_DLRM_256_128"
    "GNN_Traces_GAT_Cora"
    "GNN_Traces_GCN_Cora"
    "HPC_Traces_PENNANT"
    "HPC_Traces_LAMMPS_LJ"
    "Rodinia_Traces_NW"
    "Rodinia_Traces_StreamCluster"
)

declare -A SHORT_NAMES=(
    ["GEMM_Traces_GEMM_Softmax"]="GEMM-S"
    ["GEMM_Traces_GEMM_Base"]="GEMM-B"
    ["DLRM_Traces_DLRM_1024_32"]="DLRM-HD"
    ["DLRM_Traces_DLRM_256_128"]="DLRM-HB"
    ["GNN_Traces_GAT_Cora"]="GAT"
    ["GNN_Traces_GCN_Cora"]="GCN"
    ["HPC_Traces_PENNANT"]="PNT"
    ["HPC_Traces_LAMMPS_LJ"]="LJ"
    ["Rodinia_Traces_NW"]="NW"
    ["Rodinia_Traces_StreamCluster"]="SC"
)

# baseline: orig traces + Base timing
# G-mode:   orig traces + GMode timing (no RMW, ideal 64B)
# G-mode-coal: coalesced traces + GMode timing (selective RMW)
SCHEMES=(
    "baseline:orig:HBM3_Base"
    "G-mode:orig:HBM3_GMode"
    "G-mode-coal:coal:HBM3_GMode"
)

NUM_CHANNELS=16

run_single_channel() {
    local trace_file=$1
    local timing=$2
    local log_file=$3

    "$RAMULATOR" -f <(cat <<YAML
Frontend:
  impl: ReadWriteTrace
  path: ${trace_file}
  clock_ratio: 2
MemorySystem:
  impl: GenericDRAM
  clock_ratio: 1
  AddrMapper:
    impl: RoBaRaCoCh
  DRAM:
    impl: HBM3
    org:
      preset: HBM3_8Gb
    timing:
      preset: ${timing}
  Controller:
    impl: Generic
    Scheduler:
      impl: FRFCFS
    RefreshManager:
      impl: AllBank
    RowPolicy:
      impl: OpenRowPolicy
YAML
) > "$log_file" 2>&1
}

extract_cycles() {
    grep "memory_system_cycles:" "$1" | grep -oP '\d+' | tail -1
}

echo "workload,short_name,scheme,avg_cycles" > "$RESULT_CSV"

for wl in "${WORKLOADS[@]}"; do
    sname="${SHORT_NAMES[$wl]}"
    echo "=== $sname ==="

    for scheme_spec in "${SCHEMES[@]}"; do
        IFS=':' read -r label trace_type timing <<< "$scheme_spec"

        if [ "$trace_type" = "orig" ]; then
            trace_dir="$ORIG_TRACES/$wl"
        else
            trace_dir="$COAL_TRACES/$wl"
        fi

        if [ ! -d "$trace_dir" ]; then
            echo "  [WARN] $trace_dir not found"
            continue
        fi

        total_cycles=0
        count=0

        for ch in $(seq 0 $((NUM_CHANNELS - 1))); do
            trace_file=$(ls "${trace_dir}"/*_ch${ch}.trace 2>/dev/null | head -1)
            if [ -z "$trace_file" ]; then continue; fi

            log="$LOG_DIR/${wl}_${label}_ch${ch}.log"
            run_single_channel "$trace_file" "$timing" "$log"

            cycles=$(extract_cycles "$log")
            if [ -n "$cycles" ]; then
                total_cycles=$((total_cycles + cycles))
                count=$((count + 1))
            fi
        done

        if [ $count -gt 0 ]; then
            avg_cycles=$((total_cycles / count))
            echo "$wl,$sname,$label,$avg_cycles" >> "$RESULT_CSV"
            echo "  $label: $avg_cycles"
        fi
    done
done

# Summary
python3 - "$RESULT_CSV" << 'PYEOF'
import csv, sys

data = {}
with open(sys.argv[1]) as f:
    for row in csv.DictReader(f):
        sname = row['short_name']
        if sname not in data: data[sname] = {}
        data[sname][row['scheme']] = int(row['avg_cycles'])

order = ["GEMM-S","GEMM-B","DLRM-HD","DLRM-HB","GAT","GCN","PNT","LJ","NW","SC"]

print(f"\n  {'WL':<8} {'Base':>10} {'G-mode':>10} {'G-coal':>10} {'G/B':>7} {'Gc/B':>7} {'RMW OH':>7}")
print("  " + "-" * 65)

sum_g, sum_gc, n = 0, 0, 0
for s in order:
    if s not in data: continue
    b  = data[s]['baseline']
    g  = data[s].get('G-mode', b)
    gc = data[s].get('G-mode-coal', b)
    rg = g/b; rgc = gc/b
    oh = (gc-g)/g*100 if g else 0
    print(f"  {s:<8} {b:>10,} {g:>10,} {gc:>10,} {rg:>6.4f}x {rgc:>6.4f}x {oh:>6.2f}%")
    sum_g += rg; sum_gc += rgc; n += 1

print("  " + "-" * 65)
print(f"  {'Avg':<8} {'':>10} {'':>10} {'':>10} {sum_g/n:>6.4f}x {sum_gc/n:>6.4f}x")
PYEOF
