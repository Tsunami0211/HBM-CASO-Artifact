#!/bin/bash

# ============= Path Settings =============
RAMULATOR_BIN="/home/ruizhi/Desktop/ramulator2/build/ramulator2"
TRACE_FILE="/home/ruizhi/Desktop/stream.trace"
OUTPUT_DIR="/home/ruizhi/Desktop/ramulator2/GPU_results"
CONFIG_DIR="$OUTPUT_DIR/configs"

mkdir -p "$OUTPUT_DIR"
mkdir -p "$CONFIG_DIR"

# ============= YAML Generation Function =============
generate_config() {
    local timing_name=$1
    local trace_path=$2
    local out_file=$3

cat > "$out_file" << 'EOF'
Frontend:
  impl: ReadWriteTrace
  path: TRACE_PATH_PLACEHOLDER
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
      preset: TIMING_PRESET_PLACEHOLDER
  
  Controller:
    impl: Generic
    Scheduler:
      impl: FRFCFS
    RefreshManager:
      impl: AllBank
    RowPolicy:
      impl: OpenRowPolicy
EOF

    sed -i "s|TRACE_PATH_PLACEHOLDER|${trace_path}|g" "$out_file"
    sed -i "s|TIMING_PRESET_PLACEHOLDER|${timing_name}|g" "$out_file"
}

echo "====================================="
echo "  Ramulator2 Single Trace Simulation"
echo "  Trace: $TRACE_FILE"
echo "  Config: HBM3_Base"
echo "====================================="

if [ ! -f "$TRACE_FILE" ]; then
    echo "ERROR: Trace file not found: $TRACE_FILE"
    exit 1
fi

result_dir="$OUTPUT_DIR/random_HBM3_Base"
mkdir -p "$result_dir"

cfg_file="$CONFIG_DIR/random_HBM3_Base.yaml"
log_file="$result_dir/random.log"

generate_config "HBM3_Base" "$TRACE_FILE" "$cfg_file"

echo ""
echo "Running simulation..."
$RAMULATOR_BIN -f "$cfg_file" > "$log_file" 2>&1

if [ $? -ne 0 ]; then
    echo "SIMULATION FAILED!"
    echo "Check log: $log_file"
    cat "$log_file"
    exit 1
fi

echo ""
echo "========== RESULTS =========="

# Extract and display each stat individually
tck=$(grep "tCK_ps:" "$log_file" | awk '{print $2}')
if [ -n "$tck" ]; then
    echo "  tCK:              $tck ps"
else
    echo "  tCK:              NOT FOUND"
    echo ""
    echo "Searching for tCK in log file:"
    grep -i "tck\|clock" "$log_file" | head -5
fi

mem_cycles=$(grep "memory_system_cycles:" "$log_file" | awk '{print $2}')
if [ -n "$mem_cycles" ]; then
    echo "  Memory Cycles:    $mem_cycles"
else
    echo "  Memory Cycles:    NOT FOUND"
fi

total_requests=$(grep "total_num_read_reqs:" "$log_file" | awk '{print $2}')
if [ -n "$total_requests" ]; then
    echo "  Total Requests:   $total_requests"
else
    echo "  Total Requests:   NOT FOUND"
fi

rd_lat=$(grep "avg_read_latency_ns:" "$log_file" | awk '{print $2}')
if [ -n "$rd_lat" ]; then
    echo "  Avg Read Latency: $rd_lat ns"
else
    echo "  Avg Read Latency: NOT FOUND"
fi

bw=$(grep "bandwidth_GBps:" "$log_file" | awk '{print $2}')
if [ -n "$bw" ]; then
    echo "  Bandwidth:        $bw GB/s"
else
    echo "  Bandwidth:        NOT FOUND"
fi

echo "============================="
echo ""
echo "Log saved to: $log_file"
echo ""
echo "All stats in log file:"
grep -E "tCK|cycles|requests|latency|bandwidth" "$log_file"
echo ""
