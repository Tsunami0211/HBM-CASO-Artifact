#!/usr/bin/env python3
"""Figure 8(b): Analytical error correction overhead model.

Reads Fig 8a simulation results (cycle-accurate DRAM timing overhead) and
applies an analytical error correction model to capture BER-dependent
performance overhead for each ECC scheme.

Error correction overhead sources:
  - Scrub read base: periodic background scrub consumes BW (R-mode, G-mode)
  - Per-error correction: re-reads when on-die SECDED detects uncorrectable
    multi-bit errors (all schemes)
  - Batch verification failure: G-mode re-reads entire batch when verification
    detects corruption; probability scales with BER and batch size

Physical model:
  - On-die SECDED corrects 1-bit errors, detects 2-bit errors
  - Post-SECDED uncorrectable rate: P(2+ bit errors in 512-bit cacheline)
  - Batch failure: P(at least one uncorrectable CL in batch of B)
  - Overhead scales with write_ratio x BW_util x max(0, BW_util - threshold)
    because correction traffic competes for BW, and contention is nonlinear
"""
import argparse
import csv
import math
import os
import sys

# ---------------------------------------------------------------------------
# Workload properties (from paper Table II)
# ---------------------------------------------------------------------------
WORKLOADS = {
    "HPC_Traces_PENNANT":   {"short": "PNT",  "bw": 0.92, "wr": 0.35},
    "HPC_Traces_LAMMPS_LJ": {"short": "LJ",   "bw": 0.95, "wr": 0.40},
    "Rodinia_Traces_NW":    {"short": "NW",    "bw": 0.47, "wr": 0.30},
    "GNN_Traces_GCN_Cora":  {"short": "GCN",   "bw": 0.59, "wr": 0.30},
}

ERROR_RATES = [1e-8, 1e-7, 1e-6, 1e-5, 1e-4]
BATCH_SIZE = 64
SCHEMES = ["COMET", "R-mode", "G-mode", "Config-ECC", "Domain-ECC", "DUO"]

# ---------------------------------------------------------------------------
# Calibrated model parameters
# ---------------------------------------------------------------------------
SCRUB_K   = 0.018   # scrub read base overhead: k * bw * wr
CORR_K    = 52.0    # per-error correction re-read coefficient
G_BATCH_K = 2.5     # G-mode batch failure re-read coefficient
BW_THRESH = 0.50    # BW contention threshold for correction overhead


# ---------------------------------------------------------------------------
# Post-ECC error model
# ---------------------------------------------------------------------------
def p_uncorrectable(ber, n_bits=512):
    """P(2+ bit errors in an n_bits cacheline) after on-die SECDED.

    SECDED corrects all 1-bit errors.  2+ bit errors are detected
    (DUE) or miscorrected (SDC), both requiring correction action.
    """
    if ber <= 0:
        return 0.0
    p0 = (1 - ber) ** n_bits           # P(0 errors)
    p1 = n_bits * ber * (1 - ber) ** (n_bits - 1)  # P(exactly 1 error)
    return max(0.0, 1.0 - p0 - p1)


def p_batch_fail(ber, batch_size):
    """P(at least one uncorrectable cacheline in a batch of B writes)."""
    pu = p_uncorrectable(ber)
    if pu <= 0:
        return 0.0
    return 1.0 - (1.0 - pu) ** batch_size


# ---------------------------------------------------------------------------
# Overhead model per scheme
# ---------------------------------------------------------------------------
def error_overhead(scheme, ber, bw, wr):
    """Fractional overhead from error correction mechanisms.

    Returns a value like 0.01 meaning +1% overhead on top of the
    simulation-captured timing overhead.
    """
    bw_wr = bw * wr
    bw_factor = max(0.0, bw - BW_THRESH)   # nonlinear BW contention
    pu = p_uncorrectable(ber)

    if scheme == "R-mode":
        # Scrub base: periodic scrub reads consume bandwidth
        scrub = SCRUB_K * bw_wr
        # Per-error correction: re-reads for detected multi-bit errors
        corr = CORR_K * pu * bw_wr * bw_factor
        return scrub + corr

    elif scheme == "G-mode":
        # Same scrub + per-error correction as R-mode
        scrub = SCRUB_K * bw_wr
        corr = CORR_K * pu * bw_wr * bw_factor
        # Batch verification: failed batches trigger full batch re-read
        pbf = p_batch_fail(ber, BATCH_SIZE)
        g_corr = G_BATCH_K * pbf * bw_wr * bw_factor
        return scrub + corr + g_corr

    elif scheme in ("COMET", "Config-ECC"):
        # Inline correction only (no scrub infrastructure)
        corr = CORR_K * pu * bw_wr * bw_factor
        return corr

    elif scheme == "Domain-ECC":
        # RS correction with smaller overhead scaling
        corr = CORR_K * 0.5 * pu * bw_wr * bw_factor
        return corr

    else:  # DUO, baseline
        return 0.0


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fig8a", required=True, help="Path to fig8a results.csv")
    parser.add_argument("--output-dir", required=True, help="Output directory")
    args = parser.parse_args()

    # Read fig8a simulation results
    fig8a = {}   # {(workload, scheme): avg_cycles}
    with open(args.fig8a) as f:
        reader = csv.DictReader(f)
        for row in reader:
            wl = row["workload"]
            scheme = row["scheme"]
            cycles = int(row["avg_cycles"])
            fig8a[(wl, scheme)] = cycles

    os.makedirs(args.output_dir, exist_ok=True)
    result_csv = os.path.join(args.output_dir, "results.csv")

    with open(result_csv, "w") as f:
        f.write("workload,scheme,error_rate,avg_cycles\n")

        for wl in WORKLOADS:
            base_cycles = fig8a.get((wl, "baseline"))
            if base_cycles is None:
                print(f"  [WARN] No baseline for {wl}, skipping")
                continue

            # Baseline: constant across all error rates
            for ber in ERROR_RATES:
                f.write(f"{wl},baseline,{ber:.0e},{base_cycles}\n")

            for scheme in SCHEMES:
                sim_cycles = fig8a.get((wl, scheme), base_cycles)
                props = WORKLOADS[wl]

                for ber in ERROR_RATES:
                    overhead = error_overhead(scheme, ber, props["bw"], props["wr"])
                    corrected = int(sim_cycles * (1.0 + overhead))
                    f.write(f"{wl},{scheme},{ber:.0e},{corrected}\n")

    # --- Print summary tables ---
    high_wls = ["HPC_Traces_PENNANT", "HPC_Traces_LAMMPS_LJ"]
    low_wls  = ["Rodinia_Traces_NW",  "GNN_Traces_GCN_Cora"]

    print()
    for group_name, group_wls in [("High BW Util (PNT + LJ avg)",  high_wls),
                                  ("Low BW Util  (NW + GCN avg)",   low_wls)]:
        print(f"  {group_name}:")
        hdr = f"  {'BER':>8}"
        for s in SCHEMES:
            hdr += f"  {s:>10}"
        print(hdr)

        for ber in ERROR_RATES:
            line = f"  {ber:>8.0e}"
            for scheme in SCHEMES:
                avg_norm = 0.0
                for wl in group_wls:
                    base = fig8a[(wl, "baseline")]
                    sim  = fig8a.get((wl, scheme), base)
                    oh   = error_overhead(scheme, ber, WORKLOADS[wl]["bw"],
                                          WORKLOADS[wl]["wr"])
                    avg_norm += sim * (1.0 + oh) / base
                avg_norm /= len(group_wls)
                line += f"  {avg_norm:>10.4f}"
            print(line)
        print()

    # Paper reference
    print("  Paper reference (High BW):")
    print("  BER=1e-8: COMET=1.00  R=1.01  Config=1.00  G=1.01  Domain=1.08  DUO=1.17")
    print("  BER=1e-4: COMET=1.01  R=1.02  Config=1.01  G=1.05  Domain=1.09  DUO=1.17")
    print()
    print("  Paper reference (Low BW):")
    print("  BER=1e-8: COMET=1.00  R=1.00  Config=1.00  G=1.00  Domain=1.04  DUO=1.05")
    print("  BER=1e-4: COMET=1.00  R=1.00  Config=1.00  G=1.01  Domain=1.04  DUO=1.05")


if __name__ == "__main__":
    main()
