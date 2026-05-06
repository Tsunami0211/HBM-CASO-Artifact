#!/bin/bash
RAMULATOR=~/Desktop/ramulator2/build/ramulator2
BASELINE_ROOT=~/Desktop/GPU_Traces/micro_traces/baseline
RMW_ROOT=~/Desktop/GPU_Traces/micro_traces/rmw_coalesced
OUTPUT_DIR=~/Desktop/GPU_Traces/micro_results
LOG_DIR=$OUTPUT_DIR/logs
RESULT_CSV=$OUTPUT_DIR/results.csv
mkdir -p $OUTPUT_DIR $LOG_DIR

PATTERNS=("stream" "random")
BW_TAGS=("bw30" "bw60" "bw90")
WR_TAGS=("wr10" "wr30" "wr50" "wr70" "wr90")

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

echo "=== Running baseline (baseline trace + HBM3_Base) ==="
for pattern in "${PATTERNS[@]}"; do
    for bw in "${BW_TAGS[@]}"; do
        for wr in "${WR_TAGS[@]}"; do
            tag="${pattern}_${bw}_${wr}"
            echo "  baseline: $tag"
            run_wl "${tag}_baseline" "$BASELINE_ROOT/$tag" "$tag" "baseline" "HBM3_Base"
        done
    done
done

echo "=== Running Rmode (rmw trace + HBM3_RMode) ==="
for pattern in "${PATTERNS[@]}"; do
    for bw in "${BW_TAGS[@]}"; do
        for wr in "${WR_TAGS[@]}"; do
            tag="${pattern}_${bw}_${wr}"
            echo "  Rmode: $tag"
            run_wl "${tag}_Rmode" "$RMW_ROOT/$tag" "$tag" "Rmode" "HBM3_RMode"
        done
    done
done

echo ""
echo "=== Done. Results: $RESULT_CSV ==="
cat $RESULT_CSV
