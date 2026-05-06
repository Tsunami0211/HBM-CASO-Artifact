#!/bin/bash

# ============= Path Settings =============
RAMULATOR_BIN="/home/ruizhi/Desktop/ramulator2/build/ramulator2"
TRACE_FILE="/home/ruizhi/Desktop/GPU_Traces/ramulator2_traces/HPC_Traces_LAMMPS_dram/HPC_Traces_LAMMPS_dram_ch10.trace"
OUTPUT_DIR="/home/ruizhi/Desktop/ramulator2/DDR5_results"
CONFIG_DIR="$OUTPUT_DIR/configs"

CONFIGS=("DDR5_Base" "DDR5_Brace")

mkdir -p "$OUTPUT_DIR"
mkdir -p "$CONFIG_DIR"

# ============= YAML Generation Function =============
generate_ddr5_config() {
    local timing_name=$1
    local trace_path=$2
    local out_file=$3

cat > "$out_file" << 'EOF'
Frontend:
  impl: ReadWriteTrace
  path: TRACE_PATH_PLACEHOLDER
  clock_ratio: 4

MemorySystem:
  impl: GenericDRAM
  clock_ratio: 1
  
  AddrMapper:
    impl:  RoBaRaCoCh
  
  DRAM:
    impl: DDR5
    org:
      preset: DDR5_16Gb_x4
    timing:
      preset: TIMING_PRESET_PLACEHOLDER
      nRRDL: 8
      nFAW: 32
    RFM:
      BRC: 2
  
  Controller:
    impl: Generic
    Scheduler:
      impl: FRFCFS
      cap:  128
    RefreshManager:
      impl: AllBank
    RowPolicy:
      impl: ClosedRowPolicy
EOF

    sed -i "s|TRACE_PATH_PLACEHOLDER|${trace_path}|g" "$out_file"
    sed -i "s|TIMING_PRESET_PLACEHOLDER|${timing_name}|g" "$out_file"
}

# ============= Stats Extract Function =============
extract_stats() {
    local logf=$1

    mem_cycle=$(grep "memory_system_cycles:" "$logf" | awk '{print $2}')
    rd_lat=$(grep "avg_read_latency_ns:" "$logf" | awk '{print $2}')
    bw=$(grep "bandwidth_GBps:" "$logf" | awk '{print $2}')

    echo "$mem_cycle,$rd_lat,$bw"
}

# ============= Summary File =============
summary="$OUTPUT_DIR/summary_results.csv"
echo "Config,Memory_Cycles,Avg_Read_Latency_ns,Bandwidth_GBps" > "$summary"

echo "====================================="
echo "  DDR5 Simulation"
echo "  Trace: $TRACE_FILE"
echo "====================================="

if [ ! -f "$TRACE_FILE" ]; then
    echo "ERROR: Trace file not found: $TRACE_FILE"
    exit 1
fi

# ============= Main Loop =============
for cfg in "${CONFIGS[@]}"; do
    echo ""
    echo "========== Config: ${cfg} =========="

    result_dir="$OUTPUT_DIR/${cfg}"
    mkdir -p "$result_dir"

    cfg_file="$CONFIG_DIR/${cfg}.yaml"
    log_file="$result_dir/simulation.log"

    generate_ddr5_config "$cfg" "$TRACE_FILE" "$cfg_file"

    echo "  Running..."
    $RAMULATOR_BIN -f "$cfg_file" > "$log_file" 2>&1

    if [ $? -ne 0 ]; then
        echo "  FAILED"
        echo "$cfg,FAILED,FAILED,FAILED" >> "$summary"
        continue
    fi

    stats=$(extract_stats "$log_file")
    IFS=',' read -r mem_cycles rd_lat bw <<< "$stats"

    if [ -z "$mem_cycles" ] || [ -z "$rd_lat" ]; then
        echo "  FAILED - Could not extract stats"
        echo "$cfg,N/A,N/A,N/A" >> "$summary"
        continue
    fi

    echo "  SUCCESS"
    echo "    Memory Cycles: $mem_cycles"
    echo "    Avg Read Latency: $rd_lat ns"
    echo "    Bandwidth: $bw GB/s"

    echo "$cfg,$mem_cycles,$rd_lat,$bw" >> "$summary"
done

echo ""
echo "====================================="
echo " Completed!"
echo "====================================="
echo ""
cat "$summary"
