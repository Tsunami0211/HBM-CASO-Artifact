#!/bin/bash
# ============================================================================
# Figure 10: Read-Modify-Write Overhead under Varying Write Ratios
# ============================================================================
# Evaluates G-mode's RMW overhead using synthetic microbenchmarks with
# controlled write ratios (10%-90%).
#
# Two access patterns: Stream (sequential) and Random
# Three bandwidth utilization levels: BW 30%, 60%, 90%
# Comparison: Baseline vs G-mode (RMW coalesced)
#
# Key finding from paper: within practical write ratios (<40%),
# the overhead remains within 1%.
# ============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RAMULATOR="$ARTIFACT_ROOT/ramulator2/build/ramulator2"
BASELINE_TRACES="$ARTIFACT_ROOT/GPU_Traces/micro_traces/baseline"
RMW_TRACES="$ARTIFACT_ROOT/GPU_Traces/micro_traces/rmw_coalesced"
OUTPUT_DIR="$ARTIFACT_ROOT/results/performance/fig10"
LOG_DIR="$OUTPUT_DIR/logs"
RESULT_CSV="$OUTPUT_DIR/results.csv"

mkdir -p "$OUTPUT_DIR" "$LOG_DIR"

PATTERNS=("stream" "random")
BW_TAGS=("bw30" "bw60" "bw90")
WR_TAGS=("wr10" "wr30" "wr50" "wr70" "wr90")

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
    local trace_dir=$1
    local timing=$2
    local label=$3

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
echo "  Figure 10: RMW Overhead under Varying Write Ratios"
echo "============================================================"

echo "pattern,bw_level,write_ratio,scheme,avg_cycles" > "$RESULT_CSV"

for pattern in "${PATTERNS[@]}"; do
    for bw in "${BW_TAGS[@]}"; do
        echo ""
        echo "=== Pattern: $pattern, BW: $bw ==="

        for wr in "${WR_TAGS[@]}"; do
            tag="${pattern}_${bw}_${wr}"

            # Baseline
            baseline_dir="$BASELINE_TRACES/$tag"
            if [ -d "$baseline_dir" ]; then
                base_cycles=$(run_experiment "$baseline_dir" "HBM3_Base" "${tag}_baseline")
                echo "$pattern,$bw,$wr,baseline,$base_cycles" >> "$RESULT_CSV"
            else
                base_cycles=0
                echo "  [WARN] $tag baseline traces not found"
            fi

            # G-mode (RMW coalesced)
            rmw_dir="$RMW_TRACES/$tag"
            if [ -d "$rmw_dir" ]; then
                gmode_cycles=$(run_experiment "$rmw_dir" "HBM3_GMode" "${tag}_Gmode")
                echo "$pattern,$bw,$wr,G-mode,$gmode_cycles" >> "$RESULT_CSV"
            else
                gmode_cycles=0
                echo "  [WARN] $tag RMW traces not found"
            fi

            # Normalized
            if [ "$base_cycles" -gt 0 ] && [ "$gmode_cycles" -gt 0 ]; then
                norm=$(echo "scale=4; $gmode_cycles / $base_cycles" | bc)
                echo "  $wr: baseline=$base_cycles  G-mode=$gmode_cycles  norm=$norm"
            else
                echo "  $wr: baseline=$base_cycles  G-mode=$gmode_cycles"
            fi
        done
    done
done

echo ""
echo "============================================================"
echo "  Done. Results: $RESULT_CSV"
echo "============================================================"
