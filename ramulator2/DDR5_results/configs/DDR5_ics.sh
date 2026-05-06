#!/usr/bin/env python3
"""
DDR5 Timing Configuration Sweep
Runs all traces with Base, DUO, and Brace timing presets
"""

import os
import subprocess
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse

# Configuration
TRACE_DIR = Path("/home/ruizhi/Desktop/MEM_INTENSIVE_SPEC_GAP")
OUTPUT_BASE_DIR = Path("./ddr5_timing_results")
RAMULATOR_BIN = "./ramulator2"  # Adjust to your ramulator2 binary path

TIMING_PRESETS = ["DDR5_Base", "DDR5_DUO", "DDR5_Brace"]

TRACES = [
    "bc_road_sampled.txt",
    "bc_twitter_sampled.txt",
    "bfs_road_sampled.txt",
    "bfs_twitter_sampled.txt",
    "bwaves.txt",
    "cc_road_sampled.txt",
    "cc_twitter_sampled.txt",
    "cactuBSSN.txt",
    "fotonik3d.txt",
    "gcc.txt",
    "lbm.txt",
    "mcf.txt",
    "omnetpp.txt",
    "parest.txt",
    "pr_road_sampled.txt",
    "pr_twitter_sampled.txt",
    "roms.txt",
    "tc_road_sampled.txt",
    "tc_twitter_sampled.txt",
    "wrf.txt",
]

CONFIG_TEMPLATE = """Frontend:
  impl: ReadWriteTrace
  path: {trace_path}
  clock_ratio: 4

MemorySystem:
  impl: GenericDRAM
  clock_ratio: 1
  
  AddrMapper:
    impl: RoBaRaCoCh
  
  DRAM:
    impl: DDR5
    org:
      preset: DDR5_16Gb_x4
    timing:
      preset: {timing_preset}
      nRRDL: 8
      nFAW: 32
    RFM:
      BRC: 2
  
  Controller:
    impl: Generic
    Scheduler:
      impl: FRFCFS
      cap: 128
    RefreshManager:
      impl: AllBank
    RowPolicy:
      impl: OpenRowPolicy
"""


def create_config(timing_preset, trace_path, config_file):
    """Create YAML configuration file"""
    config_content = CONFIG_TEMPLATE.format(
        trace_path=trace_path,
        timing_preset=timing_preset
    )
    
    with open(config_file, 'w') as f:
        f.write(config_content)


def run_simulation(args):
    """Run a single simulation"""
    timing, trace, trace_path, timing_output_dir, run_num, total_runs = args
    
    trace_name = trace.replace('.txt', '')
    
    # Check if trace exists
    if not trace_path.exists():
        return {
            'timing': timing,
            'trace': trace_name,
            'status': 'missing',
            'message': f"Trace file not found: {trace_path}"
        }
    
    # Create config file
    config_file = timing_output_dir / f"{trace_name}_config.yaml"
    create_config(timing, str(trace_path), config_file)
    
    # Output files
    output_file = timing_output_dir / f"{trace_name}_output.txt"
    
    print(f"[{run_num}/{total_runs}] Running: {trace_name} with {timing}")
    
    start_time = time.time()
    
    try:
        with open(output_file, 'w') as out:
            result = subprocess.run(
                [RAMULATOR_BIN, str(config_file)],
                stdout=out,
                stderr=subprocess.STDOUT,
                timeout=3600  # 1 hour timeout
            )
        
        elapsed = time.time() - start_time
        
        if result.returncode == 0:
            return {
                'timing': timing,
                'trace': trace_name,
                'status': 'success',
                'elapsed': elapsed,
                'output_file': str(output_file)
            }
        else:
            return {
                'timing': timing,
                'trace': trace_name,
                'status': 'failed',
                'elapsed': elapsed,
                'exit_code': result.returncode
            }
    
    except subprocess.TimeoutExpired:
        return {
            'timing': timing,
            'trace': trace_name,
            'status': 'timeout',
            'elapsed': 3600
        }
    except Exception as e:
        return {
            'timing': timing,
            'trace': trace_name,
            'status': 'error',
            'message': str(e)
        }


def extract_stats(output_file):
    """Extract statistics from output file"""
    stats = {}
    
    if not output_file.exists():
        return stats
    
    with open(output_file, 'r') as f:
        content = f.read()
    
    # Extract common metrics (adjust based on actual Ramulator2 output)
    patterns = {
        'cycles': r'total_cycles:\s*(\d+)',
        'instructions': r'total_instructions:\s*(\d+)',
        'memory_cycles': r'memory_system_cycles:\s*(\d+)',
        'read_requests': r'num_read_requests:\s*(\d+)',
        'write_requests': r'num_write_requests:\s*(\d+)',
        'row_hits': r'num_row_hits:\s*(\d+)',
        'row_misses': r'num_row_misses:\s*(\d+)',
        'row_conflicts': r'num_row_conflicts:\s*(\d+)',
    }
    
    import re
    for key, pattern in patterns.items():
        match = re.search(pattern, content)
        if match:
            stats[key] = match.group(1)
    
    return stats


def generate_summary(output_base_dir):
    """Generate summary CSV from all results"""
    import csv
    
    summary_file = output_base_dir / "summary.csv"
    
    with open(summary_file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            'Timing', 'Trace', 'Status', 
            'Cycles', 'Instructions', 'IPC',
            'Read_Requests', 'Write_Requests',
            'Row_Hits', 'Row_Misses', 'Row_Conflicts',
            'Hit_Rate'
        ])
        
        for timing in TIMING_PRESETS:
            timing_dir = output_base_dir / timing
            if not timing_dir.exists():
                continue
            
            for output_file in sorted(timing_dir.glob("*_output.txt")):
                trace_name = output_file.stem.replace('_output', '')
                stats = extract_stats(output_file)
                
                # Calculate derived metrics
                ipc = 'N/A'
                hit_rate = 'N/A'
                
                if 'cycles' in stats and 'instructions' in stats:
                    try:
                        ipc = float(stats['instructions']) / float(stats['cycles'])
                        ipc = f"{ipc:.4f}"
                    except:
                        pass
                
                if 'row_hits' in stats and 'row_misses' in stats:
                    try:
                        total = float(stats['row_hits']) + float(stats['row_misses'])
                        if total > 0:
                            hit_rate = float(stats['row_hits']) / total
                            hit_rate = f"{hit_rate:.4f}"
                    except:
                        pass
                
                writer.writerow([
                    timing,
                    trace_name,
                    'Success' if stats else 'No data',
                    stats.get('cycles', 'N/A'),
                    stats.get('instructions', 'N/A'),
                    ipc,
                    stats.get('read_requests', 'N/A'),
                    stats.get('write_requests', 'N/A'),
                    stats.get('row_hits', 'N/A'),
                    stats.get('row_misses', 'N/A'),
                    stats.get('row_conflicts', 'N/A'),
                    hit_rate
                ])
    
    print(f"\nSummary saved to: {summary_file}")


def main():
    parser = argparse.ArgumentParser(description='DDR5 Timing Configuration Sweep')
    parser.add_argument('--parallel', type=int, default=1, 
                       help='Number of parallel jobs (default: 1)')
    parser.add_argument('--timing', choices=TIMING_PRESETS + ['all'], default='all',
                       help='Specific timing preset to run (default: all)')
    parser.add_argument('--trace', type=str, default=None,
                       help='Specific trace to run (default: all)')
    
    args = parser.parse_args()
    
    # Create output directory
    OUTPUT_BASE_DIR.mkdir(exist_ok=True)
    
    # Determine which timings and traces to run
    timings_to_run = TIMING_PRESETS if args.timing == 'all' else [args.timing]
    traces_to_run = TRACES if args.trace is None else [args.trace]
    
    # Prepare all jobs
    jobs = []
    run_num = 0
    total_runs = len(timings_to_run) * len(traces_to_run)
    
    for timing in timings_to_run:
        timing_output_dir = OUTPUT_BASE_DIR / timing
        timing_output_dir.mkdir(exist_ok=True)
        
        for trace in traces_to_run:
            run_num += 1
            trace_path = TRACE_DIR / trace
            jobs.append((timing, trace, trace_path, timing_output_dir, run_num, total_runs))
    
    print(f"Starting DDR5 timing configuration sweep...")
    print(f"Output directory: {OUTPUT_BASE_DIR}")
    print(f"Total runs: {total_runs}")
    print(f"Parallel jobs: {args.parallel}")
    print()
    
    # Run simulations
    results = []
    start_time = time.time()
    
    if args.parallel > 1:
        with ProcessPoolExecutor(max_workers=args.parallel) as executor:
            futures = {executor.submit(run_simulation, job): job for job in jobs}
            
            for future in as_completed(futures):
                result = future.result()
                results.append(result)
                
                if result['status'] == 'success':
                    print(f"  ✓ {result['trace']} ({result['timing']}): {result['elapsed']:.1f}s")
                elif result['status'] == 'timeout':
                    print(f"  ⏱ {result['trace']} ({result['timing']}): TIMEOUT")
                else:
                    print(f"  ✗ {result['trace']} ({result['timing']}): {result['status']}")
    else:
        for job in jobs:
            result = run_simulation(job)
            results.append(result)
            
            if result['status'] == 'success':
                print(f"  ✓ Completed in {result['elapsed']:.1f}s")
            else:
                print(f"  ✗ Status: {result['status']}")
    
    total_time = time.time() - start_time
    
    # Print summary
    print("\n" + "="*50)
    print("Simulation Summary")
    print("="*50)
    
    success_count = sum(1 for r in results if r['status'] == 'success')
    failed_count = sum(1 for r in results if r['status'] in ['failed', 'error'])
    timeout_count = sum(1 for r in results if r['status'] == 'timeout')
    
    print(f"Total runs: {total_runs}")
    print(f"Successful: {success_count}")
    print(f"Failed: {failed_count}")
    print(f"Timeout: {timeout_count}")
    print(f"Total time: {total_time/60:.1f} minutes")
    print(f"Results saved in: {OUTPUT_BASE_DIR}")
    
    # Generate summary CSV
    generate_summary(OUTPUT_BASE_DIR)


if __name__ == '__main__':
    main()
