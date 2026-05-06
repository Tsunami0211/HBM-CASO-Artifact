#!/bin/bash

# ============= Path Settings =============
RAMULATOR_BIN="/home/ruizhi/Desktop/ramulator2/build/ramulator2"
TRACE_BASE_DIR="/home/ruizhi/Desktop/GPU_Traces/ramulator2_traces"
OUTPUT_DIR="/home/ruizhi/Desktop/ramulator2/GPU_results"
CONFIG_DIR="$OUTPUT_DIR/configs"

CONFIGS=("HBM3_Base" "HBM3_RMode" "HBM3_GMode")

WORKLOADS=(
    "DLRM_Traces_DLRM_256_128"
    "DLRM_Traces_DLRM_1024_32"

    "GEMM_Traces_GEMM_Softmax"
    "GEMM_Traces_GEMM_Base"

    "GNN_Traces_GCN_Cora"
    "GNN_Traces_GAT_Cora"

    "HPC_Traces_PENNANT"
    "HPC_Traces_LAMMPS_LJ"

    "Rodinia_Traces_StreamCluster"
    "Rodinia_Traces_NW"
)


# ============= 限制channel数量 =============
MAX_CHANNELS=16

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

# ============= Stats Extract Function =============
extract_stats() {
    local logf=$1

    mem_cycle=$(grep "memory_system_cycles:" "$logf" | awk '{print $2}')
    rd_lat=$(grep "avg_read_latency_ns:" "$logf" | awk '{print $2}')
    bw=$(grep "bandwidth_GBps:" "$logf" | awk '{print $2}')
    
    # 提取平均队列长度 - 使用精确匹配避免匹配到其他类似字段
    queue_len_avg=$(grep "^\s*queue_len_avg:" "$logf" | awk '{print $2}')
    
    # 提取row hits和total requests计算row hit比例
    row_hits=$(grep "^\s*row_hits:" "$logf" | awk '{print $2}')
    requests_served=$(grep "^\s*requests_served:" "$logf" | awk '{print $2}')
    if [[ -n "$row_hits" && -n "$requests_served" && "$requests_served" != "0" ]]; then
        row_hit_ratio=$(echo "scale=2; $row_hits / $requests_served * 100" | bc)
    else
        row_hit_ratio="N/A"
    fi
    
    # 提取读写请求数计算占比
    num_read=$(grep "^\s*num_read_reqs:" "$logf" | awk '{print $2}')
    num_write=$(grep "^\s*num_write_reqs:" "$logf" | awk '{print $2}')
    if [[ -n "$num_read" && -n "$num_write" ]]; then
        total_rw=$(echo "$num_read + $num_write" | bc)
        if [[ "$total_rw" != "0" ]]; then
            read_ratio=$(echo "scale=2; $num_read / $total_rw * 100" | bc)
            write_ratio=$(echo "scale=2; $num_write / $total_rw * 100" | bc)
        else
            read_ratio="N/A"
            write_ratio="N/A"
        fi
    else
        read_ratio="N/A"
        write_ratio="N/A"
    fi

    echo "$mem_cycle,$rd_lat,$bw,$queue_len_avg,$row_hit_ratio,$read_ratio,$write_ratio"
}

# ============= Summary File =============
summary="$OUTPUT_DIR/summary_results.csv"
echo "Workload,Config,Avg_Memory_Cycles,Avg_Read_Latency_ns,Total_Bandwidth_GBps,Avg_Queue_Len,Avg_Row_Hit_Ratio_%,Avg_Read_Ratio_%,Avg_Write_Ratio_%" > "$summary"

echo "====================================="
echo "  Start Ramulator2 Single-Channel Simulation"
echo "  Max Channels: $MAX_CHANNELS"
echo "====================================="

# ============= Main Loop =============
for workload in "${WORKLOADS[@]}"; do
    echo ""
    echo "========== Workload: $workload =========="

    wdir="$TRACE_BASE_DIR/$workload"
    if [ ! -d "$wdir" ]; then
        echo "WARNING: No such directory: $wdir"
        continue
    fi

    # ============= 按channel编号数值排序 =============
    trace_files=($(ls "$wdir"/*.trace 2>/dev/null | sort -V))
    if [ ${#trace_files[@]} -eq 0 ]; then
        echo "WARNING: No trace files found!"
        continue
    fi

    # ============= 限制channel数量 =============
    total_channels=${#trace_files[@]}
    if [ $total_channels -gt $MAX_CHANNELS ]; then
        echo "Found $total_channels channels, limiting to first $MAX_CHANNELS channels."
        trace_files=("${trace_files[@]:0:$MAX_CHANNELS}")
    else
        echo "Found ${#trace_files[@]} channels."
    fi

    # ---- Run for each timing config ----
    for cfg in "${CONFIGS[@]}"; do
        echo ""
        echo "--- Config: ${cfg} ---"

        result_dir="$OUTPUT_DIR/${workload}_${cfg}"
        mkdir -p "$result_dir"

        declare -A memory_cycles_map
        declare -A read_latency_map
        declare -A bandwidth_map
        declare -A queue_len_map
        declare -A row_hit_ratio_map
        declare -A read_ratio_map
        declare -A write_ratio_map

        # ---- Loop over channels ----
        for trace in "${trace_files[@]}"; do
            cname=$(basename "$trace")
            
            # 从trace文件名中提取channel编号
            ch_num=$(echo "$cname" | grep -oP 'ch\K[0-9]+')
            
            if [ -z "$ch_num" ]; then
                echo "  WARNING: Cannot extract channel number from $cname, skipping..."
                continue
            fi

            echo "  [CH $ch_num] Running $cname ..."

            cfg_file="$CONFIG_DIR/${workload}_${cfg}_ch${ch_num}.yaml"
            log_file="$result_dir/ch${ch_num}.log"

            generate_config "$cfg" "$trace" "$cfg_file"
            
            # 验证配置文件中的trace路径
            actual_trace=$(grep "path:" "$cfg_file" | awk '{print $2}')
            echo "    Config -> Trace: $actual_trace"

            $RAMULATOR_BIN -f "$cfg_file" > "$log_file" 2>&1
            if [ $? -ne 0 ]; then
                echo "    FAILED"
                memory_cycles_map[$ch_num]="N/A"
                read_latency_map[$ch_num]="N/A"
                bandwidth_map[$ch_num]="N/A"
                queue_len_map[$ch_num]="N/A"
                row_hit_ratio_map[$ch_num]="N/A"
                read_ratio_map[$ch_num]="N/A"
                write_ratio_map[$ch_num]="N/A"
                continue
            fi

            stats=$(extract_stats "$log_file")
            IFS=',' read -r m r b q rh rr wr <<< "$stats"

            memory_cycles_map[$ch_num]="$m"
            read_latency_map[$ch_num]="$r"
            bandwidth_map[$ch_num]="$b"
            queue_len_map[$ch_num]="$q"
            row_hit_ratio_map[$ch_num]="$rh"
            read_ratio_map[$ch_num]="$rr"
            write_ratio_map[$ch_num]="$wr"

            echo "    SUCCESS: MemCycles=$m  RdLat=$r ns  BW=$b GB/s  QueueLen=$q  RowHit=$rh%  Read=$rr%  Write=$wr%"
        done

        # ---- Aggregate results ----
        # avg memory cycles
        total=0; count=0
        for ch_num in "${!memory_cycles_map[@]}"; do
            v="${memory_cycles_map[$ch_num]}"
            if [[ "$v" != "N/A" && -n "$v" ]]; then
                total=$(echo "$total + $v" | bc)
                ((count++))
            fi
        done
        avg_mem=$( [[ $count -gt 0 ]] && echo "scale=2; $total / $count" | bc || echo "N/A" )

        # avg read latency
        total=0; count=0
        for ch_num in "${!read_latency_map[@]}"; do
            v="${read_latency_map[$ch_num]}"
            if [[ "$v" != "N/A" && -n "$v" ]]; then
                total=$(echo "$total + $v" | bc)
                ((count++))
            fi
        done
        avg_lat=$( [[ $count -gt 0 ]] && echo "scale=2; $total / $count" | bc || echo "N/A" )

        # total bandwidth
        total_bw=0; count=0
        for ch_num in "${!bandwidth_map[@]}"; do
            v="${bandwidth_map[$ch_num]}"
            if [[ "$v" != "N/A" && -n "$v" ]]; then
                total_bw=$(echo "$total_bw + $v" | bc)
                ((count++))
            fi
        done
        total_bw=$( [[ $count -gt 0 ]] && echo "scale=2; $total_bw" | bc || echo "N/A" )

        # avg queue length
        total=0; count=0
        for ch_num in "${!queue_len_map[@]}"; do
            v="${queue_len_map[$ch_num]}"
            if [[ "$v" != "N/A" && -n "$v" ]]; then
                total=$(echo "$total + $v" | bc)
                ((count++))
            fi
        done
        avg_queue=$( [[ $count -gt 0 ]] && echo "scale=2; $total / $count" | bc || echo "N/A" )

        # avg row hit ratio
        total=0; count=0
        for ch_num in "${!row_hit_ratio_map[@]}"; do
            v="${row_hit_ratio_map[$ch_num]}"
            if [[ "$v" != "N/A" && -n "$v" ]]; then
                total=$(echo "$total + $v" | bc)
                ((count++))
            fi
        done
        avg_row_hit=$( [[ $count -gt 0 ]] && echo "scale=2; $total / $count" | bc || echo "N/A" )

        # avg read ratio
        total=0; count=0
        for ch_num in "${!read_ratio_map[@]}"; do
            v="${read_ratio_map[$ch_num]}"
            if [[ "$v" != "N/A" && -n "$v" ]]; then
                total=$(echo "$total + $v" | bc)
                ((count++))
            fi
        done
        avg_read=$( [[ $count -gt 0 ]] && echo "scale=2; $total / $count" | bc || echo "N/A" )

        # avg write ratio
        total=0; count=0
        for ch_num in "${!write_ratio_map[@]}"; do
            v="${write_ratio_map[$ch_num]}"
            if [[ "$v" != "N/A" && -n "$v" ]]; then
                total=$(echo "$total + $v" | bc)
                ((count++))
            fi
        done
        avg_write=$( [[ $count -gt 0 ]] && echo "scale=2; $total / $count" | bc || echo "N/A" )

        # ---- Print summary ----
        echo ""
        echo "  >> Summary for $cfg:"
        echo "     Avg Memory Cycles   : $avg_mem"
        echo "     Avg Read Latency    : $avg_lat ns"
        echo "     Total Bandwidth     : $total_bw GB/s"
        echo "     Avg Queue Length    : $avg_queue"
        echo "     Avg Row Hit Ratio   : $avg_row_hit %"
        echo "     Avg Read Ratio      : $avg_read %"
        echo "     Avg Write Ratio     : $avg_write %"

        echo "$workload,$cfg,$avg_mem,$avg_lat,$total_bw,$avg_queue,$avg_row_hit,$avg_read,$avg_write" >> "$summary"

        # ---- Save per-channel results (按channel编号排序) ----
        detail="$result_dir/channel_details.csv"
        echo "Channel,Memory_Cycles,Read_Latency_ns,Bandwidth_GBps,Queue_Len_Avg,Row_Hit_Ratio_%,Read_Ratio_%,Write_Ratio_%" > "$detail"
        
        # 按channel编号数值排序输出
        for ch_num in $(printf '%s\n' "${!memory_cycles_map[@]}" | sort -n); do
            echo "$ch_num,${memory_cycles_map[$ch_num]},${read_latency_map[$ch_num]},${bandwidth_map[$ch_num]},${queue_len_map[$ch_num]},${row_hit_ratio_map[$ch_num]},${read_ratio_map[$ch_num]},${write_ratio_map[$ch_num]}" >> "$detail"
        done

    done
done

echo ""
echo "====================================="
echo " All simulations completed!"
echo " Summary: $summary"
echo "====================================="
