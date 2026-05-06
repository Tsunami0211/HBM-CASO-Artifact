#!/usr/bin/env python3
"""
Figure 8(b): Error Rate Sweep - Real Ramulator2 Simulation

Error correction model per read error:
  COMET / G-mode / DUO  : +1 extra read
  Domain-ECC             : +8 extra reads (512B RS codeword = 8×64B)
  R-mode / Config-ECC   : +50 memory-cycle bubble (100 CPU-cycle instr_delta)

p_error = 1 - (1 - BER)^512   (64B cacheline = 512 data bits)
Deterministic insertion: every floor(1/p_error) reads
"""
import os, sys, subprocess, glob, math, csv
from concurrent.futures import ThreadPoolExecutor, as_completed

# === Paths ===
SCRIPT_DIR    = os.path.dirname(os.path.abspath(__file__))
ARTIFACT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
RAMULATOR     = os.path.join(ARTIFACT_ROOT, "ramulator2", "build", "ramulator2")

ORIG_DIR   = os.path.join(ARTIFACT_ROOT, "GPU_Traces", "ramulator2_traces")
L2_DIR     = os.path.join(ARTIFACT_ROOT, "GPU_Traces", "gmode_l2filtered_traces")
DOMAIN_DIR = os.path.join(ARTIFACT_ROOT, "GPU_Traces", "domain_coalesced_traces")

OUTPUT_DIR = os.path.join(ARTIFACT_ROOT, "results", "performance", "fig8b")
EC_DIR     = os.path.join(OUTPUT_DIR, "ec_traces")   # error-correction traces
LOG_DIR    = os.path.join(OUTPUT_DIR, "logs")

# === Config ===
WORKLOADS = [
    ("HPC_Traces_PENNANT",   "PNT"),
    ("HPC_Traces_LAMMPS_LJ", "LJ"),
    ("GNN_Traces_GCN_Cora",  "GCN"),
    ("GNN_Traces_GAT_Cora",  "GAT"),
]

# (label, trace_src, timing, extra_reads_per_error, bubble_cpu_cycles)
# 4G presets: beat-level granularity, clock_ratio=2 so 50 CPU = 25 mem cycles
SCHEMES = [
    ("baseline",   "orig",   "HBM3_4G_Base",  0, 0),
    ("COMET",      "orig",   "HBM3_4G_Base",  0, 0),      # no EC penalty
    ("R-mode",     "orig",   "HBM3_4G_RMode", 0, 50),     # 25 mem-cycle bubble
    ("G-mode",     "l2",     "HBM3_4G_GMode", 1, 50),     # 1 read + 25 mem-cycle bubble
    ("Config-ECC", "l2",     "HBM3_4G_Base",  1, 50),     # 1 read + 25 mem-cycle bubble
    ("Domain-ECC", "domain", "HBM3_4G_Base",  8, 0),      # 8 extra reads
    ("DUO",        "orig",   "HBM3_4G_DUO",   1, 50),     # 1 read + 25 mem-cycle bubble
]

ERROR_RATES  = [1e-8, 1e-7, 1e-6, 1e-5, 1e-4]
DATA_BITS    = 512          # 64B cacheline
NUM_CHANNELS = 16
MAX_WORKERS  = 16


# ===== Error Correction Trace Generation =====

def p_error_read(ber):
    """Probability of at least 1 bit error in a 64B read."""
    return 1.0 - (1.0 - ber) ** DATA_BITS

def error_interval(ber):
    p = p_error_read(ber)
    return max(1, int(math.floor(1.0 / p))) if p > 0 else int(1e18)


def gen_ec_trace(src_file, dst_file, ber, extra_reads, bubble_delta):
    """
    Generate error-correction trace.
    extra_reads: number of extra reads to insert per error (0, 1, or 8)
    bubble_delta: CPU-cycle delay to add to NEXT request per error (0 or 100)
    """
    interval = error_interval(ber)

    with open(src_file) as f:
        lines = f.readlines()

    out = []
    read_count = 0
    pending_bubble = 0          # bubble to apply to next request

    for line in lines:
        s = line.rstrip('\n')
        if not s:
            out.append(line)
            continue
        parts = s.split()
        if len(parts) < 3:
            out.append(line)
            continue

        # Apply pending bubble to this request's instr_delta
        if pending_bubble > 0:
            orig_delta = int(parts[0])
            parts[0] = str(orig_delta + pending_bubble)
            pending_bubble = 0

        if parts[1].upper() == 'R':
            read_count += 1
            out.append(f"{parts[0]} {parts[1]} {parts[2]}\n")

            if read_count % interval == 0:
                addr = parts[2]
                if extra_reads > 0:
                    if extra_reads == 8:
                        # Domain-ECC: read 8 consecutive 64B blocks in 512B codeword
                        addr_int = int(addr, 16) if addr.startswith('0x') else int(addr)
                        base_512 = addr_int & ~0x1FF
                        for i in range(8):
                            ea = base_512 + i * 64
                            out.append(f"0 R 0x{ea:x}\n")
                    else:
                        for _ in range(extra_reads):
                            out.append(f"0 R {addr}\n")
                if bubble_delta > 0:
                    pending_bubble = bubble_delta
        else:
            out.append(f"{parts[0]} {parts[1]} {parts[2]}\n")

    os.makedirs(os.path.dirname(dst_file), exist_ok=True)
    with open(dst_file, 'w') as f:
        f.writelines(out)


def get_src_dir(tsrc):
    return {"orig": ORIG_DIR, "l2": L2_DIR, "domain": DOMAIN_DIR}[tsrc]


def p_tag(p):
    return f"1e{int(round(math.log10(p)))}"


def generate_all_ec_traces():
    """Pre-generate error-correction traces for every (scheme, workload, BER)."""
    tasks = []
    for label, tsrc, timing, extra_reads, bubble in SCHEMES:
        if extra_reads == 0 and bubble == 0:
            continue                       # baseline: no modification needed
        for wl, _ in WORKLOADS:
            for ber in ERROR_RATES:
                tasks.append((label, tsrc, wl, ber, extra_reads, bubble))

    print(f"Generating EC traces: {len(tasks)} trace sets × {NUM_CHANNELS} ch ...")
    for idx, (label, tsrc, wl, ber, extra_reads, bubble) in enumerate(tasks, 1):
        tag = f"{wl}_{label}_p{p_tag(ber)}"
        dst_dir = os.path.join(EC_DIR, tag)

        # skip if already cached
        if os.path.isdir(dst_dir) and len(glob.glob(os.path.join(dst_dir, "*.trace"))) >= NUM_CHANNELS:
            print(f"  [{idx}/{len(tasks)}] {tag} ... cached")
            continue

        src_dir = os.path.join(get_src_dir(tsrc), wl)
        if not os.path.isdir(src_dir):
            print(f"  [{idx}/{len(tasks)}] {tag} ... SKIP (no src)")
            continue

        src_files = sorted(glob.glob(os.path.join(src_dir, "*_ch*.trace")))
        os.makedirs(dst_dir, exist_ok=True)
        for sf in src_files:
            df = os.path.join(dst_dir, os.path.basename(sf))
            gen_ec_trace(sf, df, ber, extra_reads, bubble)
        print(f"  [{idx}/{len(tasks)}] {tag} ... done ({len(src_files)} ch)")


# ===== Ramulator2 Simulation =====

YAML_TEMPLATE = """Frontend:
  impl: ReadWriteTrace
  path: {trace_file}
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
      preset: {timing}
  Controller:
    impl: Generic
    Scheduler:
      impl: FRFCFS
    RefreshManager:
      impl: AllBank
    RowPolicy:
      impl: OpenRowPolicy
"""


def run_single_sim(trace_file, timing, log_file):
    yaml_path = log_file + ".yaml"
    with open(yaml_path, 'w') as f:
        f.write(YAML_TEMPLATE.format(trace_file=trace_file, timing=timing))
    try:
        r = subprocess.run([RAMULATOR, "-f", yaml_path],
                           capture_output=True, text=True, timeout=120)
        output = r.stdout + r.stderr
        with open(log_file, 'w') as f:
            f.write(output)
    except Exception as e:
        with open(log_file, 'w') as f:
            f.write(f"ERROR: {e}\n")
        return None
    finally:
        if os.path.exists(yaml_path):
            os.remove(yaml_path)

    for line in output.split('\n'):
        if 'memory_system_cycles:' in line:
            try:
                return int(''.join(c for c in line.split(':')[-1].strip() if c.isdigit()))
            except:
                pass
    return None


def run_all_simulations():
    # Build job list: (wl, sname, label, ber, timing, trace_dir)
    jobs = []
    for label, tsrc, timing, extra_reads, bubble in SCHEMES:
        has_ec = (extra_reads > 0 or bubble > 0)
        for wl, sname in WORKLOADS:
            if not has_ec:
                # baseline: one run, no BER dependence
                jobs.append((wl, sname, label, 0, timing,
                             os.path.join(get_src_dir(tsrc), wl)))
            else:
                for ber in ERROR_RATES:
                    tag = f"{wl}_{label}_p{p_tag(ber)}"
                    jobs.append((wl, sname, label, ber, timing,
                                 os.path.join(EC_DIR, tag)))

    total = len(jobs)
    print(f"\nRunning {total} configs × {NUM_CHANNELS} ch = {total * NUM_CHANNELS} sims ...")

    results = {}   # results[wl][label][ber] = avg_cycles

    def run_config(job):
        wl, sname, label, ber, timing, trace_dir = job
        if not os.path.isdir(trace_dir):
            return (wl, label, ber, None)
        total_cy, cnt = 0, 0
        for ch in range(NUM_CHANNELS):
            tfs = glob.glob(os.path.join(trace_dir, f"*_ch{ch}.trace"))
            if not tfs:
                continue
            p_str = f"p{p_tag(ber)}" if ber > 0 else "base"
            log = os.path.join(LOG_DIR, f"{wl}_{label}_{p_str}_ch{ch}.log")
            cy = run_single_sim(tfs[0], timing, log)
            if cy:
                total_cy += cy
                cnt += 1
        return (wl, label, ber, total_cy // cnt if cnt else None)

    done = 0
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(run_config, j): j for j in jobs}
        for fut in as_completed(futs):
            done += 1
            wl, label, ber, avg = fut.result()
            if avg is not None:
                results.setdefault(wl, {}).setdefault(label, {})[ber] = avg
            if done % 20 == 0 or done == total:
                print(f"  Progress: {done}/{total}")

    return results


def print_results(results):
    print("\n" + "=" * 70)
    print("  Normalized Execution Time (vs baseline)")
    print("=" * 70)

    for wl, sname in WORKLOADS:
        base = results.get(wl, {}).get("baseline", {}).get(0)
        if not base:
            continue
        print(f"\n--- {sname} (baseline={base}) ---")
        hdr = f"  {'Scheme':<12}" + "".join(f"{'p='+p_tag(p):>10}" for p in ERROR_RATES)
        print(hdr)
        for label, *_ in SCHEMES:
            if label == "baseline":
                continue
            row = f"  {label:<12}"
            for p in ERROR_RATES:
                has_ec = any(s[0] == label and (s[3] > 0 or s[4] > 0) for s in SCHEMES)
                if has_ec and p in results.get(wl, {}).get(label, {}):
                    row += f"{results[wl][label][p] / base:10.6f}"
                else:
                    row += f"{'1.000000':>10}"
            print(row)

    # Group averages
    groups = {
        "High BW (PNT+LJ)": ["HPC_Traces_PENNANT", "HPC_Traces_LAMMPS_LJ"],
        "Low BW (GCN+GAT)": ["GNN_Traces_GCN_Cora", "GNN_Traces_GAT_Cora"],
    }
    print("\n" + "=" * 70)
    print("  Group Averages")
    print("=" * 70)
    for gname, wl_list in groups.items():
        print(f"\n--- {gname} ---")
        hdr = f"  {'Scheme':<12}" + "".join(f"{'p='+p_tag(p):>10}" for p in ERROR_RATES)
        print(hdr)
        for label, *_ in SCHEMES:
            row = f"  {label:<12}"
            for p in ERROR_RATES:
                vals = []
                for wl in wl_list:
                    base = results.get(wl, {}).get("baseline", {}).get(0)
                    if not base:
                        continue
                    has_ec = any(s[0] == label and (s[3] > 0 or s[4] > 0) for s in SCHEMES)
                    if label == "baseline":
                        vals.append(1.0)
                    elif has_ec and p in results.get(wl, {}).get(label, {}):
                        vals.append(results[wl][label][p] / base)
                    else:
                        vals.append(1.0)
                row += f"{sum(vals)/len(vals):10.6f}" if vals else f"{'N/A':>10}"
            print(row)

    # Save CSV
    norm_csv = os.path.join(OUTPUT_DIR, "normalized.csv")
    with open(norm_csv, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(["workload", "short_name", "scheme", "error_rate", "normalized_time"])
        for wl, sname in WORKLOADS:
            base = results.get(wl, {}).get("baseline", {}).get(0)
            if not base:
                continue
            for label, _, _, er, bub in SCHEMES:
                has_ec = (er > 0 or bub > 0)
                for p in ERROR_RATES:
                    if label == "baseline":
                        w.writerow([wl, sname, label, f"{p:.0e}", "1.000000"])
                    elif has_ec and p in results.get(wl, {}).get(label, {}):
                        norm = results[wl][label][p] / base
                        w.writerow([wl, sname, label, f"{p:.0e}", f"{norm:.6f}"])
    print(f"\nNormalized CSV: {norm_csv}")


# ===== Main =====
def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(EC_DIR, exist_ok=True)
    os.makedirs(LOG_DIR, exist_ok=True)

    print("=" * 70)
    print("  Figure 8(b): Error Rate Sweep")
    print(f"  Workloads : {', '.join(s for _, s in WORKLOADS)}")
    print(f"  BER       : {', '.join(p_tag(p) for p in ERROR_RATES)}")
    print(f"  Data bits : {DATA_BITS} (64B)")
    print("  Error correction model:")
    for label, tsrc, timing, er, bub in SCHEMES:
        if er == 0 and bub == 0:
            print(f"    {label:<12}: no EC overhead")
        elif er > 0:
            print(f"    {label:<12}: +{er} extra reads per error")
        else:
            print(f"    {label:<12}: +{bub//2} mem-cycle bubble per error")
    print("=" * 70)

    # Print error intervals
    print("\nError intervals (reads between errors):")
    for ber in ERROR_RATES:
        print(f"  BER={p_tag(ber)}: p_error={p_error_read(ber):.2e}, "
              f"every {error_interval(ber):,} reads")

    generate_all_ec_traces()
    results = run_all_simulations()
    print_results(results)
    print("\nDone!")


if __name__ == "__main__":
    main()
