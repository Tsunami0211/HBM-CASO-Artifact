#!/bin/bash
# Compare HBM3_Base (nWR=4) vs HBM3_Base_2xWR (nWR=8) across all workloads
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RAMULATOR="$ARTIFACT_ROOT/ramulator2/build/ramulator2"
ORIG_TRACES="$ARTIFACT_ROOT/GPU_Traces/ramulator2_traces"
OUTPUT_DIR="$ARTIFACT_ROOT/results/performance/base_vs_2xWR"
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

SCHEMES=(
    "baseline:HBM3_Base"
    "base_2xWR:HBM3_Base_2xWR"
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

echo "============================================================"
echo "  Base (nWR=4) vs 2xWR (nWR=8) Performance Comparison"
echo "  Channels: $NUM_CHANNELS per workload"
echo "============================================================"

echo "workload,short_name,scheme,avg_cycles" > "$RESULT_CSV"

for wl in "${WORKLOADS[@]}"; do
    sname="${SHORT_NAMES[$wl]}"
    echo ""
    echo "=== Workload: $sname ==="

    for scheme_spec in "${SCHEMES[@]}"; do
        IFS=':' read -r label timing <<< "$scheme_spec"
        trace_dir="$ORIG_TRACES/$wl"

        if [ ! -d "$trace_dir" ]; then
            echo "  [WARN] Trace dir not found: $trace_dir"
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
            echo "  $label: avg_cycles=$avg_cycles"
        else
            echo "  [ERROR] $label: no valid channels"
        fi
    done
done

echo ""
echo "============================================================"

# Generate comparison
python3 - "$RESULT_CSV" << 'PYEOF'
import csv, sys

results_file = sys.argv[1]

data = {}
with open(results_file) as f:
    reader = csv.DictReader(f)
    for row in reader:
        sname = row['short_name']
        scheme = row['scheme']
        cycles = int(row['avg_cycles'])
        if sname not in data:
            data[sname] = {}
        data[sname][scheme] = cycles

print("\n  Performance Comparison: Base vs 2xWR (nWR=4 vs nWR=8)")
print("  " + "-"*60)
print(f"  {'Workload':<10} {'Base':>12} {'2xWR':>12} {'Slowdown':>10}")
print("  " + "-"*60)

order = ["GEMM-S","GEMM-B","DLRM-HD","DLRM-HB","GAT","GCN","PNT","LJ","NW","SC"]
for sname in order:
    if sname not in data:
        continue
    base = data[sname].get('baseline', 0)
    wr2x = data[sname].get('base_2xWR', 0)
    if base > 0:
        ratio = wr2x / base
        print(f"  {sname:<10} {base:>12,} {wr2x:>12,} {ratio:>9.4f}x")

avg_ratio = sum(data[s].get('base_2xWR',0)/data[s].get('baseline',1) for s in data if data[s].get('baseline',0)>0) / len(data)
print("  " + "-"*60)
print(f"  {'Average':<10} {'':>12} {'':>12} {avg_ratio:>9.4f}x")
PYEOF
