#!/bin/bash
# 32B granularity: Base vs R-mode vs G-mode vs Domain-ECC vs DUO
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RAMULATOR="$ARTIFACT_ROOT/ramulator2/build/ramulator2"
ORIG_TRACES="$ARTIFACT_ROOT/GPU_Traces/ramulator2_traces"
GMODE_TRACES="$ARTIFACT_ROOT/GPU_Traces/gmode_coalesced_traces"
DOMAIN_TRACES="$ARTIFACT_ROOT/GPU_Traces/domain_coalesced_traces"
OUTPUT_DIR="$ARTIFACT_ROOT/results/performance/32B_comparison"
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

# scheme: "label:trace_type:timing_preset"
#   trace_type: orig / gmode64 / domain512
SCHEMES=(
    "baseline:orig:HBM3_Base"
    "R-mode:orig:HBM3_RMode"
    "G-mode:gmode64:HBM3_GMode"
    "Domain-ECC:domain512:HBM3_Base"
    "DUO:gmode64:HBM3_DUO_32B"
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

        case "$trace_type" in
            orig)      trace_dir="$ORIG_TRACES/$wl" ;;
            gmode64)   trace_dir="$GMODE_TRACES/$wl" ;;
            domain512) trace_dir="$DOMAIN_TRACES/$wl" ;;
        esac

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

echo ""
echo "============================================================"

# Summary table
python3 - "$RESULT_CSV" << 'PYEOF'
import csv, sys

data = {}
with open(sys.argv[1]) as f:
    for row in csv.DictReader(f):
        sname = row['short_name']
        if sname not in data: data[sname] = {}
        data[sname][row['scheme']] = int(row['avg_cycles'])

order = ["GEMM-S","GEMM-B","DLRM-HD","DLRM-HB","GAT","GCN","PNT","LJ","NW","SC"]
schemes = ["baseline","R-mode","G-mode","Domain-ECC","DUO"]

# Header
hdr = f"  {'WL':<8}"
for s in schemes:
    if s == "baseline":
        hdr += f" {'Base':>10}"
    else:
        hdr += f" {s:>10}"
print(hdr)
print("  " + "-" * (8 + 11*len(schemes)))

sums = {s: 0 for s in schemes}
n = 0
for wl in order:
    if wl not in data: continue
    b = data[wl].get('baseline', 1)
    row = f"  {wl:<8}"
    for s in schemes:
        v = data[wl].get(s, 0)
        r = v / b
        sums[s] += r
        if s == "baseline":
            row += f" {v:>10,}"
        else:
            row += f" {r:>9.4f}x"
    n += 1
    print(row)

print("  " + "-" * (8 + 11*len(schemes)))
row = f"  {'Avg':<8}"
for s in schemes:
    if s == "baseline":
        row += f" {'':>10}"
    else:
        row += f" {sums[s]/n:>9.4f}x"
print(row)
PYEOF
