#!/bin/bash
RAMULATOR=~/Desktop/ramulator2/build/ramulator2
ORIG_ROOT=~/Desktop/GPU_Traces/ramulator2_traces
RMW_ROOT=~/Desktop/GPU_Traces/rmw_coalesced_traces
OUTPUT_DIR=~/Desktop/GPU_Traces/ecc_results
LOG_DIR=$OUTPUT_DIR/logs
RESULT_CSV=$OUTPUT_DIR/results.csv
mkdir -p $OUTPUT_DIR $LOG_DIR

WORKLOADS=(
    "HPC_Traces_LAMMPS_LJ"
    "Rodinia_Traces_StreamCluster"
    "Rodinia_Traces_NW"
    "DLRM_Traces_DLRM_256_128"
    "DLRM_Traces_DLRM_1024_32"
    "HPC_Traces_PENNANT"
    "GNN_Traces_GCN_Cora"
    "GNN_Traces_GAT_Cora"
    "GEMM_Traces_GEMM_Base"
    "GEMM_Traces_GEMM_Softmax"
)

echo "workload,type,avg_cycles,total_bw_GBps,avg_read_ratio,avg_write_ratio" > $RESULT_CSV

run_wl() {
    local label=$1
    local trace_dir=$2
    local wl=$3
    local type=$4
    local hbm_timing=$5
    local total_cycles=0
    local total_bw=0
    local total_read_ratio=0
    local total_write_ratio=0
    local count=0

    for ch in $(seq 0 15); do
        local trace_file=$(ls ${trace_dir}/*_ch${ch}.trace 2>/dev/null | head -1)
        if [ -z "$trace_file" ]; then
            echo "[WARN] $label ch${ch}: not found" >&2
            continue
        fi
        local log=$LOG_DIR/${label}_ch${ch}.log
        $RAMULATOR -f <(cat <<YAML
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
      preset: ${hbm_timing}
  Controller:
    impl: Generic
    Scheduler:
      impl: FRFCFS
    RefreshManager:
      impl: AllBank
    RowPolicy:
      impl: OpenRowPolicy
YAML
) > $log 2>&1

        local cycles=$(grep "memory_system_cycles:" $log | grep -oP '\d+' | tail -1)
        local bw=$(grep "bandwidth_GBps:" $log | grep -oP '[\d.]+' | tail -1)
        local rr_line=$(grep "Read ratio:" $log)
        local read_ratio=$(echo "$rr_line" | grep -oP 'Read ratio: \K[\d.]+')
        local write_ratio=$(echo "$rr_line" | grep -oP 'Write ratio: \K[\d.]+')

        if [ -z "$cycles" ]; then
            echo "[WARN] $label ch${ch}: no cycles" >&2; continue
        fi

        total_cycles=$((total_cycles + cycles))
        total_bw=$(echo "$total_bw + ${bw:-0}" | bc)
        total_read_ratio=$(echo "$total_read_ratio + ${read_ratio:-0}" | bc)
        total_write_ratio=$(echo "$total_write_ratio + ${write_ratio:-0}" | bc)
        count=$((count + 1))
    done

    if [ $count -gt 0 ]; then
        local avg_cycles=$((total_cycles / count))
        local total_bw_out=$(echo "scale=4; $total_bw" | bc)
        local avg_rr=$(echo "scale=4; $total_read_ratio / $count" | bc)
        local avg_wr=$(echo "scale=4; $total_write_ratio / $count" | bc)
        echo "$wl,$type,$avg_cycles,$total_bw_out,$avg_rr,$avg_wr" >> $RESULT_CSV
        echo "  ✓ $label: cycles=$avg_cycles bw=${total_bw_out}GBps R=${avg_rr} W=${avg_wr}"
    else
        echo "[ERROR] $label: no valid channels" >&2
    fi
}

echo "=== Running baseline (orig trace + HBM3_Base) ==="
for wl in "${WORKLOADS[@]}"; do
    echo "  baseline: $wl"
    run_wl "${wl}_baseline" "$ORIG_ROOT/$wl" "$wl" "baseline" "HBM3_Base"
done

echo "=== Running Rmode (orig trace + HBM3_RMode) ==="
for wl in "${WORKLOADS[@]}"; do
    echo "  Rmode: $wl"
    run_wl "${wl}_Rmode" "$ORIG_ROOT/$wl" "$wl" "Rmode" "HBM3_RMode"
done

echo "=== Running Gmode (rmw trace + HBM3_GMode) ==="
for wl in "${WORKLOADS[@]}"; do
    echo "  Gmode: $wl"
    run_wl "${wl}_Gmode" "$RMW_ROOT/$wl" "$wl" "Gmode" "HBM3_GMode"
done

echo "=== Running Config-ECC (rmw trace + HBM3_Base) ==="
for wl in "${WORKLOADS[@]}"; do
    echo "  Config-ECC: $wl"
    run_wl "${wl}_ConfigECC" "$RMW_ROOT/$wl" "$wl" "Config-ECC" "HBM3_Base"
done

echo "=== Running DUO (rmw trace + HBM3_DUO) ==="
for wl in "${WORKLOADS[@]}"; do
    echo "  DUO: $wl"
    run_wl "${wl}_DUO" "$RMW_ROOT/$wl" "$wl" "DUO" "HBM3_DUO"
done

echo ""
echo "=== Done. Results: $RESULT_CSV ==="
cat $RESULT_CSV
