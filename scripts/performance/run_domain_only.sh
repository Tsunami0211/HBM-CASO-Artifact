#!/bin/bash
# Only re-run Domain-ECC with corrected traces
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RAMULATOR="$ARTIFACT_ROOT/ramulator2/build/ramulator2"
DOMAIN_TRACES="$ARTIFACT_ROOT/GPU_Traces/ramulator2_traces"
OUTPUT_DIR="$ARTIFACT_ROOT/results/performance/all_6schemes"
LOG_DIR="$OUTPUT_DIR/logs"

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

NUM_CHANNELS=16
CLOCK_RATIO=4

run_single_channel() {
    local trace_file=$1
    local timing=$2
    local log_file=$3

    "$RAMULATOR" -f <(cat <<YAML
Frontend:
  impl: ReadWriteTrace
  path: ${trace_file}
  clock_ratio: ${CLOCK_RATIO}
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

for wl in "${WORKLOADS[@]}"; do
    sname="${SHORT_NAMES[$wl]}"
    trace_dir="$DOMAIN_TRACES/$wl"

    if [ ! -d "$trace_dir" ]; then
        echo "[WARN] $trace_dir not found"
        continue
    fi

    total_cycles=0
    count=0

    for ch in $(seq 0 $((NUM_CHANNELS - 1))); do
        trace_file=$(ls "${trace_dir}"/*_ch${ch}.trace 2>/dev/null | head -1)
        if [ -z "$trace_file" ]; then continue; fi

        log="$LOG_DIR/${wl}_DomainECC_ch${ch}.log"
        run_single_channel "$trace_file" "HBM3_4G_DomainECC" "$log"

        cycles=$(extract_cycles "$log")
        if [ -n "$cycles" ]; then
            total_cycles=$((total_cycles + cycles))
            count=$((count + 1))
        fi
    done

    if [ $count -gt 0 ]; then
        avg_cycles=$((total_cycles / count))
        echo "$sname: $avg_cycles"
    fi
done
