#!/bin/bash
# ============================================================================
# Figure 9: Batch-Size Impact on G-mode Performance
# ============================================================================
# Evaluates the delayed write verification overhead under different batch
# sizes (16-256) and error rates (1e-8, 1e-6, 1e-4) for G-mode.
#
# When an error is detected in a write batch, the entire batch must be
# retransmitted. Larger batches increase retransmission cost but reduce
# per-write verification overhead.
#
# Representative workloads:
#   - High BW, Heavy Write: PENNANT + LAMMPS
#   - Low BW, Heavy Write:  NW + GCN
#   - High BW, Heavy Read:  GEMM-S + SC (StreamCluster)
# ============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RAMULATOR="$ARTIFACT_ROOT/ramulator2/build/ramulator2"
ORIG_TRACES="$ARTIFACT_ROOT/GPU_Traces/ramulator2_traces"
DVW_TRACES="$ARTIFACT_ROOT/GPU_Traces/dvw_traces"
OUTPUT_DIR="$ARTIFACT_ROOT/results/performance/fig9"
LOG_DIR="$OUTPUT_DIR/logs"
RESULT_CSV="$OUTPUT_DIR/results.csv"

mkdir -p "$OUTPUT_DIR" "$LOG_DIR"

WORKLOADS=(
    "HPC_Traces_PENNANT"
    "HPC_Traces_LAMMPS_LJ"
    "Rodinia_Traces_NW"
    "GNN_Traces_GCN_Cora"
    "GEMM_Traces_GEMM_Softmax"
    "Rodinia_Traces_StreamCluster"
)

BATCH_SIZES=(16 32 64 128 256)
ERROR_RATES=("1e-8" "1e-6" "1e-4")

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

run_experiment() {
    local wl=$1
    local trace_dir=$2
    local timing=$3
    local label=$4

    local total_cycles=0
    local count=0

    for ch in $(seq 0 $((NUM_CHANNELS - 1))); do
        local trace_file=$(ls "${trace_dir}"/*_ch${ch}.trace 2>/dev/null | head -1)
        if [ -z "$trace_file" ]; then continue; fi

        local log="$LOG_DIR/${label}_ch${ch}.log"
        run_single_channel "$trace_file" "$timing" "$log"

        local cycles=$(extract_cycles "$log")
        if [ -n "$cycles" ]; then
            total_cycles=$((total_cycles + cycles))
            count=$((count + 1))
        fi
    done

    if [ $count -gt 0 ]; then
        echo $((total_cycles / count))
    else
        echo "0"
    fi
}

echo "============================================================"
echo "  Figure 9: Batch-Size Impact on G-mode Performance"
echo "============================================================"

echo "workload,batch_size,error_rate,avg_cycles" > "$RESULT_CSV"

for wl in "${WORKLOADS[@]}"; do
    echo ""
    echo "=== $wl ==="

    # Baseline (no DVW)
    baseline_cycles=$(run_experiment "$wl" "$ORIG_TRACES/$wl" "HBM3_Base" "${wl}_baseline")
    echo "  baseline: cycles=$baseline_cycles"

    for B in "${BATCH_SIZES[@]}"; do
        for er in "${ERROR_RATES[@]}"; do
            label="${wl}_B${B}_p${er}"
            dvw_dir="$DVW_TRACES/$label"

            if [ ! -d "$dvw_dir" ]; then
                echo "  [WARN] $label: trace dir not found"
                continue
            fi

            cycles=$(run_experiment "$wl" "$dvw_dir" "HBM3_GMode" "$label")

            # Normalize to baseline
            if [ "$baseline_cycles" -gt 0 ] && [ "$cycles" -gt 0 ]; then
                norm=$(echo "scale=4; $cycles / $baseline_cycles" | bc)
            else
                norm="N/A"
            fi

            echo "$wl,$B,$er,$cycles" >> "$RESULT_CSV"
            echo "  B=$B er=$er: cycles=$cycles (norm=$norm)"
        done
    done
done

echo ""
echo "============================================================"
echo "  Done. Results: $RESULT_CSV"
echo "============================================================"
