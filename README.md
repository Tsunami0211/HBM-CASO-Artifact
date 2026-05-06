# HBM-CASO Artifact

**HBM-CASO: A Coordinated Approach to HBM System-Level and On-Die ECC**

ISCA 2026 Artifact Evaluation

---

## Directory Structure

```
Artifact/
├── README.md
├── run_all.sh                     # One-command reproduction
├── scripts/                       # All experiment scripts
│   ├── run_all.sh                 # Master script (runs everything)
│   ├── performance/               # Performance experiments (Ramulator2)
│   │   ├── run_fig8a_perf_comparison.sh    # Fig 8(a): ECC scheme comparison
│   │   ├── run_fig8b_error_rate_sweep.sh   # Fig 8(b): Error rate impact
│   │   ├── run_fig9_batch_size_sweep.sh    # Fig 9: Batch size impact
│   │   └── run_fig10_write_ratio_sweep.sh  # Fig 10: RMW write ratio
│   ├── power/                     # Power experiments (DRAMSim3)
│   │   └── run_fig11_power.sh             # Fig 11: Power overhead
│   └── reliability/               # Reliability experiments (Python MC)
│       ├── galois_field.py        # GF(2^8) arithmetic library
│       ├── rs_codec.py            # Reed-Solomon encoder/decoder
│       ├── run_table3_coverage.py         # Table III: Error coverage
│       ├── run_table4_transmission.py     # Table IV: Transmission errors
│       └── run_fig7_lifetime.py           # Fig 7: Lifetime reliability
├── results/                       # Output results (CSV files)
│   ├── performance/               # fig8a/, fig8b/, fig9/, fig10/
│   ├── power/                     # fig11/
│   └── reliability/               # table3, table4, fig7 CSVs
├── plots/                         # Plot generation
│   ├── plot_all.py                # Generates all figures from CSVs
│   └── output/                    # Generated PDF/PNG plots
├── ramulator2/                    # Modified Ramulator2 (HBM3 timing)
├── DRAMsim3/                      # Modified DRAMSim3 (ECC power model)
└── GPU_Traces/                    # Memory traces
    └── Dram_Traces/               # 10 GPU workload traces (.trace)
```

## Prerequisites

| Requirement | Version |
|---|---|
| GCC/G++ | C++17 support |
| CMake | >= 3.10 |
| Python | >= 3.8 |
| Python packages | `numpy`, `matplotlib` |
| bc | (for shell arithmetic) |

Install Python dependencies:
```bash
pip install numpy matplotlib
```

## One-Command Reproduction

```bash
git clone https://github.com/Tsunami0211/HBM-CASO-Artifact
cd HBM-CASO-Artifact
./run_all.sh              # build, simulate, and plot
```

The master script automatically builds both simulators, runs all experiments, and generates plots.

### Run by Category
```bash
./run_all.sh perf    # Performance only (Fig 8a, 8b, 9, 10)
./run_all.sh power   # Power only (Fig 11)
./run_all.sh rel     # Reliability only (Table III, IV, Fig 7)
```

### Run Individual Experiments
```bash
# Performance (shell scripts, use Ramulator2)
bash scripts/performance/run_fig8a_perf_comparison.sh
bash scripts/performance/run_fig8b_error_rate_sweep.sh
bash scripts/performance/run_fig9_batch_size_sweep.sh
bash scripts/performance/run_fig10_write_ratio_sweep.sh

# Power (shell script, uses DRAMSim3)
bash scripts/power/run_fig11_power.sh

# Reliability (Python scripts, no simulator needed)
python3 scripts/reliability/run_table3_coverage.py --trials 1000000
python3 scripts/reliability/run_table4_transmission.py --trials 1000000
python3 scripts/reliability/run_fig7_lifetime.py --cachelines 100000
```

### Reliability Experiment Scaling

The reliability experiments support configurable trial counts for time/accuracy tradeoff:

| Setting | Table III/IV Trials | Fig 7 Cachelines | Time | Accuracy |
|---|---|---|---|---|
| Quick | `--trials 10000` | `--cachelines 10000` | ~5 min | Approximate |
| Default | `--trials 1000000` | `--cachelines 100000` | ~1 hour | Good |
| Full | `--trials 1000000000` | `--cachelines 1000000` | ~days | Paper-quality |

### Generate Plots
```bash
python3 plots/plot_all.py
# Output: plots/output/
```

## Experiment-to-Figure/Table Mapping

| Paper Reference | Script | Simulator | Description |
|---|---|---|---|
| **Table III** | `scripts/reliability/run_table3_coverage.py` | Python | Monte Carlo error coverage |
| **Table IV** | `scripts/reliability/run_table4_transmission.py` | Python | Transmission error detection |
| **Fig 7** | `scripts/reliability/run_fig7_lifetime.py` | Python | Lifetime DUE/SDC rates (6-year) |
| **Fig 8(a)** | `scripts/performance/run_fig8a_perf_comparison.sh` | Ramulator2 | Normalized exec time across workloads |
| **Fig 8(b)** | `scripts/performance/run_fig8b_error_rate_sweep.sh` | Ramulator2 | Error rate impact on performance |
| **Fig 9** | `scripts/performance/run_fig9_batch_size_sweep.sh` | Ramulator2 | Batch size impact on G-mode |
| **Fig 10** | `scripts/performance/run_fig10_write_ratio_sweep.sh` | Ramulator2 | RMW overhead vs write ratio |
| **Fig 11** | `scripts/power/run_fig11_power.sh` | DRAMSim3 | Normalized power overhead |

## GPU Workloads

10 representative GPU workloads from 5 application domains:

| Domain | Workload | Trace File |
|---|---|---|
| Rodinia | StreamCluster (SC) | `Rodinia_Traces_StreamCluster.trace` |
| Rodinia | NW | `Rodinia_Traces_NW.trace` |
| GNN | GAT_Cora (GAT) | `GNN_Traces_GAT_Cora.trace` |
| GNN | GCN_Cora (GCN) | `GNN_Traces_GCN_Cora.trace` |
| HPC | LAMMPS_LJ (LJ) | `HPC_Traces_LAMMPS_LJ.trace` |
| HPC | PENNANT (PNT) | `HPC_Traces_PENNANT.trace` |
| GEMM | GEMM_Softmax (GEMM-S) | `GEMM_Traces_GEMM_Softmax.trace` |
| GEMM | GEMM_Base (GEMM-B) | `GEMM_Traces_GEMM_Base.trace` |
| DLRM | High_Batch (DLRM-HB) | `DLRM_Traces_DLRM_256_128.trace` |
| DLRM | High_Dimension (DLRM-HD) | `DLRM_Traces_DLRM_1024_32.trace` |

## ECC Schemes

| Scheme | On-die ECC | MC ECC | Source |
|---|---|---|---|
| Baseline(8b) | CRC-8 + RS(19,17) | CRC-8 | Default HBM3 |
| Baseline(16b) | CRC-16 + RS(19,17) | CRC-16 | 16-bit symbol variant |
| R-mode (ours) | Base On-Die + DVM(32) | Merged cw. (32B) | This paper |
| G-mode (ours) | Base On-Die + DVM(64) | Merged cw. (64B) | This paper |
| DUO | --- | RS(72, 64) | [17] |
| Config-ECC | CRC-24 | RS(72, 70) | [9] |
| COMET | SECDED(72, 64) | SECDED(104, 96) | [3] |
| Domain-ECC | CRC-16 | RS(544, 512) | [79] |

## Expected Results

Results are written to `results/` as CSV files and can be plotted with `plots/plot_all.py`.

Key expected outcomes (Section VI of the paper):
- **Reliability (Tables III-IV, Fig 7)**: G-mode achieves 100% DCE for most fault scenarios; DUE rate ~1.6e-3 at Year 6, >100x lower than Baseline (~3e-1); eliminates all undetected transmission errors.
- **Performance (Fig 8-10)**: R-mode and G-mode maintain <0.5% overhead across typical workloads; DUO up to 12%, Domain-ECC up to 25%.
- **Power (Fig 11)**: R-mode adds <0.1% and G-mode adds ~0.2% power overhead on average.
