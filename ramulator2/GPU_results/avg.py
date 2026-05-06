#!/usr/bin/env python3
"""
GPU Channel Results Averaging Script
Processes log files from 32 channels for each workload/config combination
and generates averaged results.
"""

import os
import re
from pathlib import Path
from collections import defaultdict
import statistics

# Base directory
BASE_DIR = "/home/ruizhi/Desktop/ramulator2/GPU_results"
OUTPUT_DIR = os.path.join(BASE_DIR, "AVG")

# Metrics to extract and average
METRICS = {
    # Trace Statistics
    'total_instructions': r'Total instructions:\s*(\d+)',
    'expected_trace_ipc': r'Expected trace IPC:\s*([\d.]+)',
    'read_ratio': r'Read ratio:\s*([\d.]+)',
    'write_ratio': r'Write ratio:\s*([\d.]+)',
    'mpki': r'MPKI.*?:\s*([\d.]+)',
    
    # Performance Metrics
    'expected_cpu_cycles': r'Expected CPU cycles.*?:\s*(\d+)',
    'actual_cpu_cycles': r'Actual CPU cycles.*?:\s*(\d+)',
    'memory_cycles': r'Memory cycles:\s*(\d+)',
    'clock_ratio': r'Clock ratio:\s*(\d+)',
    'actual_ipc': r'Actual IPC.*?:\s*([\d.]+)',
    'actual_cpi': r'Actual CPI.*?:\s*([\d.]+)',
    'slowdown_factor': r'Slowdown factor:\s*([\d.]+)x',
    
    # Throughput
    'throughput_read': r'Throughput:\s*read=([\d.]+)',
    'throughput_write': r'write=([\d.]+)',
    'throughput_total': r'total=([\d.]+)',
    'max_requests_single_cycle': r'Max requests in a single cycle:\s*(\d+)',
    'total_channel_requests': r'Total channel requests:\s*(\d+)',
    
    # Memory System
    'total_num_read_requests': r'total_num_read_requests:\s*(\d+)',
    'total_num_write_requests': r'total_num_write_requests:\s*(\d+)',
    'memory_system_cycles': r'memory_system_cycles:\s*(\d+)',
    
    # Controller Metrics
    'bandwidth_GBps': r'bandwidth_GBps:\s*([\d.]+)',
    'requests_served': r'requests_served:\s*(\d+)',
    'queue_len_avg': r'^\s*queue_len_avg:\s*([\d.]+)',
    'read_queue_len_avg': r'read_queue_len_avg:\s*([\d.]+)',
    'write_queue_len_avg': r'write_queue_len_avg:\s*([\d.]+)',
    'priority_queue_len_avg': r'priority_queue_len_avg:\s*([\d.]+)',
    
    # Row Operations
    'row_hits': r'row_hits:\s*(\d+)',
    'row_misses': r'^\s*row_misses:\s*(\d+)',
    'row_conflicts': r'^\s*row_conflicts:\s*(\d+)',
    'read_row_hits': r'read_row_hits:\s*(\d+)',
    'read_row_misses': r'^\s*read_row_misses:\s*(\d+)',
    'read_row_conflicts': r'read_row_conflicts:\s*(\d+)',
    'write_row_hits': r'write_row_hits:\s*(\d+)',
    'write_row_misses': r'write_row_misses:\s*(\d+)',
    'write_row_conflicts': r'write_row_conflicts:\s*(\d+)',
    
    # Latency
    'avg_read_latency_ns': r'avg_read_latency_ns:\s*([\d.]+)',
    'read_latency': r'^\s*read_latency:\s*(\d+)',
    'read_reqs_completed': r'read_reqs_completed:\s*(\d+)',
}


def parse_log_file(log_path):
    """Parse a single log file and extract metrics."""
    metrics = {}
    
    try:
        with open(log_path, 'r') as f:
            content = f.read()
            
            for metric_name, pattern in METRICS.items():
                match = re.search(pattern, content, re.MULTILINE)
                if match:
                    try:
                        value = float(match.group(1))
                        metrics[metric_name] = value
                    except (ValueError, IndexError):
                        pass
    except FileNotFoundError:
        print(f"Warning: File not found: {log_path}")
    except Exception as e:
        print(f"Error parsing {log_path}: {e}")
    
    return metrics


def get_workload_configs(base_dir):
    """Identify all workload configurations in the directory."""
    workload_configs = defaultdict(list)
    
    for item in os.listdir(base_dir):
        item_path = os.path.join(base_dir, item)
        if os.path.isdir(item_path) and item != "configs" and item != "AVG":
            # Extract workload name and config
            # Format: WorkloadName_ConfigType
            if "_Base" in item:
                workload = item.replace("_Base", "")
                config = "Base"
            elif "_RMode" in item:
                workload = item.replace("_RMode", "")
                config = "RMode"
            elif "_GMode" in item:
                workload = item.replace("_GMode", "")
                config = "GMode"
            else:
                continue
            
            workload_configs[workload].append((config, item_path))
    
    return workload_configs


def average_metrics(metrics_list):
    """Calculate average of metrics across channels."""
    if not metrics_list:
        return {}
    
    # Collect all metric values
    all_metrics = defaultdict(list)
    for metrics in metrics_list:
        for key, value in metrics.items():
            all_metrics[key].append(value)
    
    # Calculate averages
    avg_metrics = {}
    for key, values in all_metrics.items():
        if values:
            avg_metrics[key] = statistics.mean(values)
            avg_metrics[f"{key}_std"] = statistics.stdev(values) if len(values) > 1 else 0.0
            avg_metrics[f"{key}_min"] = min(values)
            avg_metrics[f"{key}_max"] = max(values)
    
    return avg_metrics


def format_output_file(workload, config, avg_metrics, num_channels):
    """Format the averaged results into a readable output."""
    output = []
    output.append("=" * 80)
    output.append(f"AVERAGED RESULTS: {workload} - {config}")
    output.append(f"Number of channels: {num_channels}")
    output.append("=" * 80)
    output.append("")
    
    # Group metrics by category
    categories = {
        'Trace Statistics': [
            'total_instructions', 'expected_trace_ipc', 'read_ratio', 
            'write_ratio', 'mpki'
        ],
        'Performance Metrics': [
            'expected_cpu_cycles', 'actual_cpu_cycles', 'memory_cycles',
            'clock_ratio', 'actual_ipc', 'actual_cpi', 'slowdown_factor'
        ],
        'Throughput': [
            'throughput_read', 'throughput_write', 'throughput_total',
            'max_requests_single_cycle', 'total_channel_requests'
        ],
        'Memory System': [
            'total_num_read_requests', 'total_num_write_requests',
            'memory_system_cycles'
        ],
        'Controller Metrics': [
            'bandwidth_GBps', 'requests_served', 'queue_len_avg',
            'read_queue_len_avg', 'write_queue_len_avg', 'priority_queue_len_avg'
        ],
        'Row Operations': [
            'row_hits', 'row_misses', 'row_conflicts',
            'read_row_hits', 'read_row_misses', 'read_row_conflicts',
            'write_row_hits', 'write_row_misses', 'write_row_conflicts'
        ],
        'Latency': [
            'avg_read_latency_ns', 'read_latency', 'read_reqs_completed'
        ]
    }
    
    for category, metrics in categories.items():
        output.append(f"[{category}]")
        for metric in metrics:
            if metric in avg_metrics:
                avg_val = avg_metrics[metric]
                std_val = avg_metrics.get(f"{metric}_std", 0)
                min_val = avg_metrics.get(f"{metric}_min", 0)
                max_val = avg_metrics.get(f"{metric}_max", 0)
                
                output.append(f"  {metric}:")
                output.append(f"    avg: {avg_val:.6f}")
                output.append(f"    std: {std_val:.6f}")
                output.append(f"    min: {min_val:.6f}")
                output.append(f"    max: {max_val:.6f}")
        output.append("")
    
    return "\n".join(output)


def process_workload_config(workload, config, dir_path, output_dir):
    """Process all channels for a workload/config combination."""
    print(f"Processing {workload} - {config}...")
    
    # Collect metrics from all channels
    all_metrics = []
    channels_found = 0
    
    for ch in range(32):
        log_file = os.path.join(dir_path, f"ch{ch}.log")
        if os.path.exists(log_file):
            metrics = parse_log_file(log_file)
            if metrics:
                all_metrics.append(metrics)
                channels_found += 1
        else:
            print(f"  Warning: Missing {log_file}")
    
    if channels_found == 0:
        print(f"  Error: No valid channel logs found for {workload} - {config}")
        return None
    
    print(f"  Found {channels_found}/32 channels")
    
    # Calculate averages
    avg_metrics = average_metrics(all_metrics)
    
    # Create output directory for this workload
    workload_output_dir = os.path.join(output_dir, workload)
    os.makedirs(workload_output_dir, exist_ok=True)
    
    # Write averaged results
    output_file = os.path.join(workload_output_dir, f"{config}_averaged.txt")
    output_content = format_output_file(workload, config, avg_metrics, channels_found)
    
    with open(output_file, 'w') as f:
        f.write(output_content)
    
    print(f"  Wrote results to {output_file}")
    
    return avg_metrics


def create_summary_csv(all_results, output_dir):
    """Create a CSV summary of all averaged results."""
    csv_file = os.path.join(output_dir, "summary_averaged.csv")
    
    # Collect all unique metrics
    all_metric_names = set()
    for results in all_results.values():
        for config_results in results.values():
            if config_results:
                all_metric_names.update([k for k in config_results.keys() if not k.endswith(('_std', '_min', '_max'))])
    
    all_metric_names = sorted(all_metric_names)
    
    # Write CSV
    with open(csv_file, 'w') as f:
        # Header
        f.write("Workload,Config," + ",".join(all_metric_names) + "\n")
        
        # Data rows
        for workload in sorted(all_results.keys()):
            for config in sorted(all_results[workload].keys()):
                metrics = all_results[workload][config]
                if metrics:
                    f.write(f"{workload},{config}")
                    for metric in all_metric_names:
                        value = metrics.get(metric, "")
                        f.write(f",{value}")
                    f.write("\n")
    
    print(f"\nCreated summary CSV: {csv_file}")


def main():
    """Main execution function."""
    print(f"GPU Channel Results Averaging Tool")
    print(f"Base directory: {BASE_DIR}")
    print("=" * 80)
    
    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"Output directory: {OUTPUT_DIR}\n")
    
    # Get all workload configurations
    workload_configs = get_workload_configs(BASE_DIR)
    print(f"Found {len(workload_configs)} workloads\n")
    
    # Process each workload/config
    all_results = defaultdict(dict)
    
    for workload in sorted(workload_configs.keys()):
        print(f"\n{'=' * 80}")
        print(f"Workload: {workload}")
        print('=' * 80)
        
        for config, dir_path in sorted(workload_configs[workload]):
            avg_metrics = process_workload_config(workload, config, dir_path, OUTPUT_DIR)
            all_results[workload][config] = avg_metrics
    
    # Create summary CSV
    print(f"\n{'=' * 80}")
    create_summary_csv(all_results, OUTPUT_DIR)
    
    print("\n" + "=" * 80)
    print("Processing complete!")
    print(f"Results saved to: {OUTPUT_DIR}")
    print("=" * 80)


if __name__ == "__main__":
    main()
