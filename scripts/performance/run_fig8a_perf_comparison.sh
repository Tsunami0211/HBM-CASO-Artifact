#!/bin/bash
# ============================================================================
# Figure 8(a): Basic Performance Comparison of ECC Schemes
# ============================================================================
# Compares normalized execution time across 10 GPU workloads for:
#   Baseline, R-mode, G-mode, COMET, Config-ECC, Domain-Specific ECC, DUO
#
# Simulator: Ramulator2 (HBM3 timing model)
# Traces:    16-channel GPU memory traces
# Metrics:   memory_system_cycles (normalized to baseline)
# ============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RAMULATOR="$ARTIFACT_ROOT/ramulator2/build/ramulator2"
ORIG_TRACES="$ARTIFACT_ROOT/GPU_Traces/ramulator2_traces"
L2_TRACES="$ARTIFACT_ROOT/GPU_Traces/gmode_l2filtered_traces"
DOMAIN_TRACES="$ARTIFACT_ROOT/GPU_Traces/domain_coalesced_traces"
OUTPUT_DIR="$ARTIFACT_ROOT/results/performance/fig8a"
LOG_DIR="$OUTPUT_DIR/logs"
RESULT_CSV="$OUTPUT_DIR/results.csv"

mkdir -p "$OUTPUT_DIR" "$LOG_DIR"

# --- Workloads (Table II) ---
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

# Short names for display (matching paper Figure 8a x-axis)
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

# --- ECC Schemes (4G presets: beat-level granularity, DUO nBL 8->9 = 12.5%) ---
# Each scheme: "label:trace_source:timing_preset"
SCHEMES=(
    "baseline:orig:HBM3_4G_Base"
    "COMET:orig:HBM3_4G_Base"
    "R-mode:orig:HBM3_4G_RMode"
    "G-mode:l2:HBM3_4G_GMode"
    "Config-ECC:l2:HBM3_4G_Base"
    "Domain-ECC:domain:HBM3_4G_Base"
    "DUO:orig:HBM3_4G_DUO"
)

NUM_CHANNELS=16

# --- Helper: Run single-channel simulation ---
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

# --- Helper: Extract cycles from log ---
extract_cycles() {
    grep "memory_system_cycles:" "$1" | grep -oP '\d+' | tail -1
}

extract_bw() {
    grep "bandwidth_GBps:" "$1" | grep -oP '[\d.]+' | tail -1
}

# --- Main ---
echo "============================================================"
echo "  Figure 8(a): Basic Performance Comparison of ECC Schemes"
echo "  Channels: $NUM_CHANNELS per workload"
echo "============================================================"

echo "workload,short_name,scheme,avg_cycles,total_bw_GBps" > "$RESULT_CSV"

for wl in "${WORKLOADS[@]}"; do
    sname="${SHORT_NAMES[$wl]}"
    echo ""
    echo "=== Workload: $wl ($sname) ==="

    for scheme_spec in "${SCHEMES[@]}"; do
        IFS=':' read -r label trace_type timing <<< "$scheme_spec"

        # Select trace directory
        if [ "$trace_type" = "orig" ]; then
            trace_dir="$ORIG_TRACES/$wl"
        elif [ "$trace_type" = "l2" ]; then
            trace_dir="$L2_TRACES/$wl"
        elif [ "$trace_type" = "domain" ]; then
            trace_dir="$DOMAIN_TRACES/$wl"
        else
            trace_dir="$ORIG_TRACES/$wl"
        fi

        if [ ! -d "$trace_dir" ]; then
            echo "  [WARN] Trace dir not found: $trace_dir"
            continue
        fi

        total_cycles=0
        total_bw=0
        count=0

        for ch in $(seq 0 $((NUM_CHANNELS - 1))); do
            trace_file=$(ls "${trace_dir}"/*_ch${ch}.trace 2>/dev/null | head -1)
            if [ -z "$trace_file" ]; then continue; fi

            log="$LOG_DIR/${wl}_${label}_ch${ch}.log"
            run_single_channel "$trace_file" "$timing" "$log"

            cycles=$(extract_cycles "$log")
            bw=$(extract_bw "$log")
            if [ -n "$cycles" ]; then
                total_cycles=$((total_cycles + cycles))
                total_bw=$(echo "$total_bw + ${bw:-0}" | bc)
                count=$((count + 1))
            fi
        done

        if [ $count -gt 0 ]; then
            avg_cycles=$((total_cycles / count))
            total_bw_out=$(printf "%.4f" "$(echo "$total_bw" | bc)")
            echo "$wl,$sname,$label,$avg_cycles,$total_bw_out" >> "$RESULT_CSV"
            echo "  $label: avg_cycles=$avg_cycles  total_bw=${total_bw_out} GB/s"
        else
            echo "  [ERROR] $label: no valid channels"
        fi
    done
done

echo ""
echo "============================================================"
echo "  Done. Results: $RESULT_CSV"
echo "============================================================"

# --- Generate normalized results ---
python3 - "$RESULT_CSV" "$OUTPUT_DIR/normalized.csv" << 'PYEOF'
import csv, sys

SHORT_NAMES = {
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

results_file = sys.argv[1]
output_file = sys.argv[2]

# Read results
data = {}
with open(results_file) as f:
    reader = csv.DictReader(f)
    for row in reader:
        wl = row['workload']
        scheme = row['scheme']
        cycles = int(row['avg_cycles'])
        if wl not in data:
            data[wl] = {}
        data[wl][scheme] = cycles

# Normalize to baseline
with open(output_file, 'w') as f:
    f.write("workload,short_name,scheme,normalized_time\n")
    for wl, schemes in data.items():
        baseline = schemes.get('baseline', 1)
        sname = SHORT_NAMES.get(wl, wl.split('_')[-1])
        for scheme, cycles in schemes.items():
            norm = cycles / baseline if baseline > 0 else 0
            f.write(f"{wl},{sname},{scheme},{norm:.4f}\n")

print(f"Normalized results written to {output_file}")
PYEOF
