#!/usr/bin/env python3
"""
Generate all performance and power figures for HBM-CASO artifact.
Reads from results/ directory, generates PDF plots.

Usage: python3 plots/plot_all.py [--use-existing]
  --use-existing: use pre-existing result CSVs instead of re-running experiments
"""

import csv
import os
import sys
import numpy as np

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import rcParams
    rcParams['font.family'] = 'serif'
    rcParams['font.size'] = 10
    HAS_MPL = True
except ImportError:
    HAS_MPL = False
    print("WARNING: matplotlib not available. Generating text summaries only.")

ARTIFACT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(ARTIFACT_ROOT, "results")
PLOT_DIR = os.path.join(ARTIFACT_ROOT, "plots", "output")
os.makedirs(PLOT_DIR, exist_ok=True)

# Paper short names mapping
SHORT_NAME_MAP = {
    "GEMM_Traces_GEMM_Softmax": "GEMM-S",
    "GEMM_Traces_GEMM_Base": "GEMM-B",
    "DLRM_Traces_DLRM_1024_32": "DLRM-HD",
    "DLRM_Traces_DLRM_256_128": "DLRM-HB",
    "GNN_Traces_GAT_Cora": "GAT",
    "GNN_Traces_GCN_Cora": "GCN",
    "HPC_Traces_PENNANT": "PNT",
    "HPC_Traces_LAMMPS_LJ": "LJ",
    "Rodinia_Traces_NW": "NW",
    "Rodinia_Traces_StreamCluster": "SC",
}

# Display order matching paper Figure 8(a)
WORKLOAD_ORDER = ["SC", "GEMM-S", "GEMM-B", "DLRM-HD", "DLRM-HB",
                   "GAT", "GCN", "NW", "PNT", "LJ"]

SCHEME_COLORS = {
    "baseline": "#808080",
    "R-mode": "#4472C4",
    "G-mode": "#ED7D31",
    "Config-ECC": "#A5A5A5",
    "Domain-ECC": "#FFC000",
    "DUO": "#5B9BD5",
    "COMET": "#70AD47",
}

TAG_COLORS = {
    "NaiveTAD": "#808080",
    "Compound": "#4472C4",
    "Compound+MissMap": "#ED7D31",
    "InBand": "#70AD47",
    "InBand+MissMap": "#FFC000",
}


def read_csv(filepath):
    """Read CSV file and return list of dicts."""
    if not os.path.exists(filepath):
        print(f"  [SKIP] {filepath} not found")
        return []
    with open(filepath) as f:
        return list(csv.DictReader(f))


def plot_fig8a():
    """Figure 8(a): Basic performance comparison."""
    csv_path = os.path.join(RESULTS_DIR, "performance", "fig8a", "results.csv")
    rows = read_csv(csv_path)
    if not rows:
        return

    # Organize data
    data = {}
    for row in rows:
        wl = SHORT_NAME_MAP.get(row['workload'], row.get('short_name', row['workload']))
        scheme = row['scheme']
        if scheme == 'DS-ECC':
            scheme = 'Domain-ECC'
        cycles = int(row['avg_cycles'])
        if wl not in data:
            data[wl] = {}
        data[wl][scheme] = cycles

    # Normalize
    schemes = ['COMET', 'R-mode', 'Config-ECC', 'G-mode', 'Domain-ECC', 'DUO']
    workloads = [w for w in WORKLOAD_ORDER if w in data]

    print("\n=== Figure 8(a): Normalized Execution Time ===")
    print(f"{'Workload':<10}", end="")
    for s in schemes:
        print(f"{s:>12}", end="")
    print()

    for wl in workloads:
        baseline = data[wl].get('baseline', 1)
        print(f"{wl:<10}", end="")
        for s in schemes:
            v = data[wl].get(s, baseline)
            norm = v / baseline if baseline > 0 else 0
            print(f"{norm:>12.4f}", end="")
        print()

    if not HAS_MPL:
        return

    fig, ax = plt.subplots(figsize=(12, 3.5))
    x = np.arange(len(workloads))
    width = 0.12
    offsets = np.arange(len(schemes)) - len(schemes) / 2 + 0.5

    for i, s in enumerate(schemes):
        vals = []
        for wl in workloads:
            baseline = data[wl].get('baseline', 1)
            v = data[wl].get(s, baseline)
            vals.append(v / baseline if baseline > 0 else 1)
        ax.bar(x + offsets[i] * width, vals, width, label=s,
               color=SCHEME_COLORS.get(s, '#999999'), edgecolor='black', linewidth=0.5)

    ax.set_ylabel('Normalized Execution Time')
    ax.set_xticks(x)
    ax.set_xticklabels(workloads, rotation=45, ha='right')
    ax.axhline(y=1.0, color='gray', linestyle='--', linewidth=0.5)
    ax.set_ylim(0.95, max(1.3, ax.get_ylim()[1]))
    ax.legend(loc='upper right', ncol=len(schemes), fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(PLOT_DIR, "fig8a_perf_comparison.pdf"), dpi=300)
    print(f"  Saved: {PLOT_DIR}/fig8a_perf_comparison.pdf")
    plt.close()


def plot_fig9():
    """Figure 9: Batch-size impact on G-mode."""
    csv_path = os.path.join(RESULTS_DIR, "performance", "fig9", "results.csv")
    rows = read_csv(csv_path)
    if not rows:
        return

    print("\n=== Figure 9: Batch-Size Impact (G-mode) ===")
    # Group by workload
    data = {}
    for row in rows:
        wl = SHORT_NAME_MAP.get(row['workload'], row['workload'])
        bs = row.get('batch_size', 'N/A')
        er = row.get('error_rate', 'N/A')
        if bs == 'N/A' or er == 'N/A':
            continue
        key = (int(bs), er)
        cycles = int(row['avg_cycles'])
        if wl not in data:
            data[wl] = {}
        data[wl][key] = cycles

    for wl in data:
        print(f"\n  {wl}:")
        for (bs, er), cycles in sorted(data[wl].items()):
            print(f"    B={bs}, er={er}: {cycles}")


def plot_fig12():
    """Figure 12: Power overhead."""
    csv_path = os.path.join(RESULTS_DIR, "power", "fig12", "results.csv")
    rows = read_csv(csv_path)
    if not rows:
        return

    data = {}
    for row in rows:
        wl = SHORT_NAME_MAP.get(row['workload'], row.get('short_name', row['workload']))
        scheme = row['scheme']
        power = float(row['average_power'])
        if wl not in data:
            data[wl] = {}
        data[wl][scheme] = power

    schemes = ['COMET', 'R-mode', 'Config-ECC', 'G-mode', 'Domain-ECC', 'DUO']
    workloads = [w for w in WORKLOAD_ORDER if w in data]

    print("\n=== Figure 12: Normalized Power ===")
    print(f"{'Workload':<10}", end="")
    for s in schemes:
        print(f"{s:>12}", end="")
    print()

    for wl in workloads:
        baseline = data[wl].get('baseline', 1)
        print(f"{wl:<10}", end="")
        for s in schemes:
            v = data[wl].get(s, baseline)
            norm = v / baseline if baseline > 0 else 0
            print(f"{norm:>12.4f}", end="")
        print()

    if not HAS_MPL:
        return

    fig, ax = plt.subplots(figsize=(12, 3.5))
    x = np.arange(len(workloads))
    width = 0.12
    offsets = np.arange(len(schemes)) - len(schemes) / 2 + 0.5

    for i, s in enumerate(schemes):
        vals = []
        for wl in workloads:
            baseline = data[wl].get('baseline', 1)
            v = data[wl].get(s, baseline)
            vals.append(v / baseline if baseline > 0 else 1)
        ax.bar(x + offsets[i] * width, vals, width, label=s,
               color=SCHEME_COLORS.get(s, '#999999'), edgecolor='black', linewidth=0.5)

    ax.set_ylabel('Normalized Power')
    ax.set_xticks(x)
    ax.set_xticklabels(workloads, rotation=45, ha='right')
    ax.axhline(y=1.0, color='gray', linestyle='--', linewidth=0.5)
    ax.legend(loc='upper right', ncol=3, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(PLOT_DIR, "fig12_power.pdf"), dpi=300)
    print(f"  Saved: {PLOT_DIR}/fig12_power.pdf")
    plt.close()


def plot_fig10():
    """Figure 10: Tag-in-DRAM performance."""
    csv_path = os.path.join(RESULTS_DIR, "tag_in_dram", "fig10", "results.csv")
    rows = read_csv(csv_path)
    if not rows:
        return

    data = {}
    for row in rows:
        wl = SHORT_NAME_MAP.get(row['workload'], row.get('short_name', row['workload']))
        scheme = row['scheme']
        try:
            cycles = int(row['memory_cycles'])
        except (ValueError, TypeError):
            continue
        if wl not in data:
            data[wl] = {}
        data[wl][scheme] = cycles

    tag_schemes = ['NaiveTAD', 'Compound', 'Compound+MissMap', 'InBand', 'InBand+MissMap']
    workloads = [w for w in WORKLOAD_ORDER if w in data]

    print("\n=== Figure 10: Tag-in-DRAM (Normalized to NaiveTAD) ===")
    print(f"{'Workload':<10}", end="")
    for s in tag_schemes:
        print(f"{s:>18}", end="")
    print()

    for wl in workloads:
        naive = data[wl].get('NaiveTAD', 1)
        print(f"{wl:<10}", end="")
        for s in tag_schemes:
            v = data[wl].get(s, naive)
            norm = v / naive if naive > 0 else 0
            print(f"{norm:>18.4f}", end="")
        print()

    if not HAS_MPL:
        return

    fig, ax = plt.subplots(figsize=(10, 3.5))
    x = np.arange(len(workloads))
    width = 0.15
    offsets = np.arange(len(tag_schemes)) - len(tag_schemes) / 2 + 0.5

    for i, s in enumerate(tag_schemes):
        vals = []
        for wl in workloads:
            naive = data[wl].get('NaiveTAD', 1)
            v = data[wl].get(s, naive)
            vals.append(v / naive if naive > 0 else 1)
        ax.bar(x + offsets[i] * width, vals, width, label=s,
               color=TAG_COLORS.get(s, '#999999'), edgecolor='black', linewidth=0.5)

    ax.set_ylabel('Normalized Execution Time')
    ax.set_xticks(x)
    ax.set_xticklabels(workloads, rotation=45, ha='right')
    ax.axhline(y=1.0, color='gray', linestyle='--', linewidth=0.5)
    ax.legend(loc='upper right', ncol=3, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(PLOT_DIR, "fig10_tag_in_dram.pdf"), dpi=300)
    print(f"  Saved: {PLOT_DIR}/fig10_tag_in_dram.pdf")
    plt.close()


if __name__ == "__main__":
    print("=" * 60)
    print("  HBM-CASO Artifact: Plot Generation")
    print("=" * 60)

    plot_fig8a()
    plot_fig9()
    plot_fig10()
    plot_fig12()

    print("\n" + "=" * 60)
    print("  Done. Plots saved to:", PLOT_DIR)
    print("=" * 60)
