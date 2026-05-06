# HBM-CASO Paper Reference Values
# Source: ISCA 2026 Submission #1366 (Rebuttal Version)
# All values extracted from paper tables (exact) and figures (approximate)

## =============================================================================
## TABLE III: Error Coverage Comparison (DCE% / DUE%)
## Source: Error Coverage Table.tex (EXACT values)
## SDC(%) = 100% - DCE(%) - DUE(%)
## =============================================================================

### Simple Fault Scenarios
| Scenario | Base(8b) DCE/DUE | Base(16b) DCE/DUE | R-mode DCE/DUE | G-mode DCE/DUE | DUO DCE/DUE | Config-ECC DCE/DUE | COMET DCE/DUE | Domain-ECC DCE/DUE |
|----------|------------------|-------------------|-----------------|-----------------|-------------|---------------------|----------------|---------------------|
| 1SBF     | 100.0 / 0.000    | 100.0 / 0.000     | 100.0 / 0.000   | 100.0 / 0.000   | 100.0/0.000 | 100.0 / 0.000       | 100.0 / 0.000  | 100.0 / 0.000       |
| 1BBF     | 100.0 / 0.000    | 100.0 / 0.000     | 100.0 / 0.000   | 100.0 / 0.000   | 100.0/0.000 | 100.0 / 0.000       | 3.839 / 80.66  | 100.0 / 0.000       |
| 1WBF     | 100.0 / 0.000    | 100.0 / 0.000     | 100.0 / 0.000   | 100.0 / 0.000   | 100.0/0.000 | 0.850 / 99.15       | 4e-02 / 78.89  | 99.99 / 0.000       |
| 2SBF     | 76.27 / 23.73    | 57.54 / 42.46     | 100.0 / 0.000   | 100.0 / 0.000   | 100.0/0.000 | 1.326 / 98.67       | 100.0 / 0.000  | 100.0 / 0.000       |
| 2BBF     | 75.99 / 24.00    | 56.78 / 43.22     | 100.0 / 0.000   | 100.0 / 0.000   | 100.0/0.000 | 0.000 / 100.0       | 0.119 / 72.49  | 99.99 / 0.000       |

### Complicated Fault Scenarios
| Scenario   | Base(8b) DCE/DUE | Base(16b) DCE/DUE | R-mode DCE/DUE | G-mode DCE/DUE | DUO DCE/DUE  | Config-ECC DCE/DUE | COMET DCE/DUE  | Domain-ECC DCE/DUE |
|------------|------------------|-------------------|-----------------|-----------------|--------------|---------------------|----------------|---------------------|
| 2WBF       | 0.000 / 100.0    | 50.40 / 49.60     | 50.54 / 49.46   | 100.0 / 0.000   | 100.0/0.000  | 0.000 / 100.0       | 0.000 / 64.73  | 99.99 / 0.000       |
| 3SBF       | 40.28 / 59.71    | 11.45 / 88.55     | 76.79 / 23.21   | 100.0 / 0.000   | 100.0/0.000  | 1e-02 / 99.99       | 100.0 / 0.000  | 100.0 / 0.000       |
| 1SBF+2BBF  | 39.01 / 60.97    | 8.495 / 91.50     | 75.98 / 24.02   | 100.0 / 0.000   | 100.0/0.000  | 0.000 / 100.0       | 9e-02 / 71.67  | 99.99 / 0.000       |
| 4SBF       | 12.18 / 87.82    | 1.617 / 98.38     | 41.01 / 58.99   | 98.88 / 1.120   | 100.0/0.000  | 0.000 / 100.0       | 28.08 / 71.74  | 99.99 / 0.000       |
| 3SBF+1WBF  | 0.477 / 99.51    | 0.214 / 99.78     | 0.920 / 99.08   | 3.545 / 96.46   | 5.013/94.99  | 0.000 / 100.0       | 9e-03 / 78.60  | 99.99 / 0.000       |
| 1SAF       | 0.000 / 100.0    | 0.000 / 100.0     | 0.000 / 100.0   | 0.000 / 100.0   | 0.000/100.0  | 0.000 / 100.0       | 0.000 / 25.05  | 0.000 / 99.99       |

### Key COMET observations (bit-level SECDED per 8B word):
- 1BBF: DCE=3.839%, DUE=80.66%, SDC=15.50%  (BBF can cause miscorrection)
- 1WBF: DCE=0.04%, DUE=78.89%, SDC=21.07%   (WBF causes multi-bit errors in words)
- 2WBF: DCE=0.000%, DUE=64.73%, SDC=35.27%
- 1SAF: DCE=0.000%, DUE=25.05%, SDC=74.95%  (SAF causes massive SDC)
- 2SBF: DCE=100%, DUE=0% (two SBFs in different words → both correctable)
- 3SBF: DCE=100%, DUE=0% (three SBFs in different words → all correctable)

### Key Domain-ECC observations (RS(544,512) t=16 + CRC-8):
- All scenarios except 1SAF: DCE=99.99-100%, DUE=0%
- SDC comes from CRC-8 miss rate (≈0.01% when errors present)
- 1SAF: DCE=0%, DUE=99.99% (SAF exceeds correction capability → detected by code)

### Key Config-ECC observations (RS(72,70) t=1 + CRC-24):
- 1WBF: DCE=0.850%, DUE=99.15% (WBF can sometimes affect only 1 symbol → correctable)
- 2BBF: DCE=0.000%, DUE=100.0% (always detected)
- 2SBF: DCE=1.326%, DUE=98.67% (small chance both in same symbol)


## =============================================================================
## TABLE IV: Transmission Error Rates UE(%)
## Source: Paper Table IV (EXACT values)
## =============================================================================

| Scenario   | Base(8b) | Base(16b) | R-mode | G-mode |
|------------|----------|-----------|--------|--------|
| 1SBF       | 0.000    | 0.000     | 0.000  | 0.000  |
| 1BBF       | 0.000    | 0.000     | 0.000  | 0.000  |
| 1WBF       | 0.000    | 0.000     | 0.000  | 0.000  |
| 2SBF       | 0.000    | 0.000     | 0.000  | 0.000  |
| 3SBF       | 0.027    | 0.000     | 0.000  | 0.000  |
| 4SBF       | 0.008    | 0.000     | 0.003  | 0.000  |
| 1SBF+1BBF  | 0.095    | 0.001     | 0.000  | 0.000  |
| 2BBF       | 0.105    | 0.003     | 0.000  | 0.000  |
| 3BBF       | 0.021    | 0.011     | 0.000  | 0.000  |
| 1SAF       | 0.002    | 0.003     | 0.001  | 0.000  |


## =============================================================================
## FIGURE 7: Lifetime DUE/SDC over 6 years
## Source: Paper Fig 7 (approximate from log-scale plot + text)
## Paper text: "G-mode reduces DUE to 1.6e-3, SDC to 1e-10 at Year 6"
## Paper text: "Domain-ECC achieves the lowest DUE"
## Paper text: "G-mode clearly outperforms Domain-ECC in long-term SDC"
## =============================================================================

### perm_only (p=10^-4, t=0) - DUE Rate
| Scheme       | Year 1   | Year 2   | Year 3   | Year 4   | Year 5   | Year 6   |
|-------------|----------|----------|----------|----------|----------|----------|
| Baseline(8b) | ~4e-2   | ~9e-2   | ~1.4e-1  | ~1.9e-1  | ~2.5e-1  | ~3.0e-1  |
| Baseline(16b)| ~3e-2   | ~6e-2   | ~1.0e-1  | ~1.4e-1  | ~1.7e-1  | ~2.1e-1  |
| Config-ECC   | ~4e-2   | ~9e-2   | ~1.5e-1  | ~2.1e-1  | ~2.6e-1  | ~3.2e-1  |
| COMET        | ~4.4e-2 | ~9.3e-2 | ~1.4e-1  | ~1.9e-1  | ~2.5e-1  | ~3.0e-1  |
| R-mode       | ~1.4e-3 | ~3.1e-3 | ~4.9e-3  | ~6.8e-3  | ~8.8e-3  | ~1.1e-2  |
| G-mode       | ~7e-5   | ~2e-4   | ~4e-4    | ~7e-4    | ~1.1e-3  | ~1.6e-3  |
| DUO          | ~1e-6   | ~4e-6   | ~1e-5    | ~2e-5    | ~3.5e-5  | ~5.5e-5  |
| Domain-ECC   | <1e-6   | <1e-6   | <1e-6    | <1e-6    | <1e-6    | <1e-6    |

NOTE: Domain-ECC DUE is essentially zero (RS t=16 too strong for these error rates).
The paper says "Domain-ECC achieves the lowest DUE" which is consistent with near-zero.

### perm_only (p=10^-4, t=0) - SDC Rate
| Scheme       | Year 1   | Year 6   |
|-------------|----------|----------|
| COMET        | ~3e-2   | ~1e-1    |  (HIGHEST SDC - SECDED miscorrection)
| Domain-ECC   | ~1e-5   | ~1e-3    |  (HIGH - CRC-8 miss rate)
| Baseline(8b) | ~1e-6   | ~5e-6    |
| Baseline(16b)| ~5e-7   | ~3e-6    |
| Config-ECC   | ~1e-6   | ~5e-6    |
| R-mode       | ~2e-8   | ~2e-7    |
| G-mode       | ~4e-12  | ~1e-10   |  (paper confirms: SDC → 1e-10 at Y6)
| DUO          | ~2e-16  | ~1e-14   |  (LOWEST SDC)

### mixed (p=10^-5, t=10^-5) - DUE Rate
| Scheme       | Year 1   | Year 6   |
|-------------|----------|----------|
| Baseline(8b) | ~4e-3   | ~2.6e-2  |
| Baseline(16b)| ~2.5e-3 | ~1.7e-2  |
| Config-ECC   | ~3.4e-3 | ~2.2e-2  |
| COMET        | ~4e-3   | ~2.6e-2  |
| R-mode       | ~1.2e-4 | ~8e-4    |
| G-mode       | ~5e-6   | ~4e-5    |
| DUO          | ~6e-9   | ~3e-7    |
| Domain-ECC   | ~0      | ~0       |


## =============================================================================
## FIGURE 8(a): Basic Performance Comparison (Normalized Execution Time)
## Source: Paper Fig 8a (approximate from bar chart)
## Schemes: COMET, R-Mode, Config-ECC, G-Mode, Domain-Specific ECC, DUO
## All normalized to Baseline
## Paper text: "R-mode, G-mode, COMET, Config-ECC: <0.5% overhead"
## Paper text: "DUO: up to 20%"
## Paper text: "Domain-ECC: up to 10%"
## =============================================================================

| Workload | BW_Util | WR%  | Comet | R-Mode | Config | G-Mode | Domain | DUO  |
|----------|---------|------|-------|--------|--------|--------|--------|------|
| SC       | 100%    | ~5%  | 1.00  | 1.00   | 1.00   | 1.00   | 1.00   | 1.25 |
| GEMM-S   | 75%     | ~5%  | 1.00  | 1.00   | 1.00   | 1.00   | 1.00   | 1.06 |
| GEMM-B   | 58%     | ~10% | 1.00  | 1.00   | 1.00   | 1.00   | 1.00   | 1.01 |
| DLRM-HD  | 76%     | ~20% | 1.00  | 1.00   | 1.00   | 1.00   | 1.02   | 1.15 |
| DLRM-HB  | 95%     | ~22% | 1.00  | 1.00   | 1.00   | 1.00   | 1.05   | 1.22 |
| GAT      | 32%     | ~10% | 1.00  | 1.00   | 1.00   | 1.00   | 1.00   | 1.00 |
| GCN      | 59%     | ~30% | 1.00  | 1.00   | 1.00   | 1.00   | 1.04   | 1.13 |
| NW       | 47%     | ~30% | 1.00  | 1.00   | 1.00   | 1.00   | 1.08   | 1.06 |
| PNT      | 92%     | ~35% | 1.00  | 1.00   | 1.00   | 1.01   | 1.08   | 1.21 |
| LJ       | 95%     | ~40% | 1.00  | 1.00   | 1.00   | 1.01   | 1.12   | 1.22 |

NOTE: Paper does NOT include "DS-ECC" in Fig 8a. It includes Domain-Specific ECC and COMET.
- Domain-ECC overhead comes from RMW for large codeword (similar to DS-ECC conceptually)
- COMET has same timing as baseline (no extra latency)


## =============================================================================
## FIGURE 8(b): Error Rate Impact on Performance
## Source: Paper Fig 8b (approximate from bar chart)
## Schemes: COMET, R-Mode, Config-ECC, G-Mode, Domain-ECC, DUO
## Two panels: High BW Util (PNT+LAMMPS), Low BW Util (NW+GCN)
## Paper text: "at 10^-4, reaching about 2% and 5% for R-mode and G-mode"
## =============================================================================

### High BW Util (PENNANT + LAMMPS average)
| Error Rate | Comet | R-Mode | Config | G-Mode | Domain | DUO  |
|-----------|-------|--------|--------|--------|--------|------|
| 1e-8      | 1.00  | 1.01   | 1.00   | 1.01   | 1.08   | 1.17 |
| 1e-7      | 1.00  | 1.01   | 1.00   | 1.01   | 1.08   | 1.17 |
| 1e-6      | 1.00  | 1.01   | 1.00   | 1.01   | 1.08   | 1.17 |
| 1e-5      | 1.00  | 1.01   | 1.00   | 1.01   | 1.08   | 1.17 |
| 1e-4      | 1.01  | 1.02   | 1.01   | 1.05   | 1.09   | 1.17 |

### Low BW Util (NW + GCN average)
| Error Rate | Comet | R-Mode | Config | G-Mode | Domain | DUO  |
|-----------|-------|--------|--------|--------|--------|------|
| 1e-8      | 1.00  | 1.00   | 1.00   | 1.00   | 1.04   | 1.05 |
| 1e-4      | 1.00  | 1.00   | 1.00   | 1.01   | 1.04   | 1.05 |


## =============================================================================
## FIGURE 9: Batch Size Sweep (G-mode only)
## Source: Paper Fig 9 (approximate from bar chart)
## Three panels: High BW Heavy Write (PNT+LJ), Low BW Heavy Write (NW+GCN),
##               High BW Heavy Read (GEMM+SC)
## Three error rates: 1e-8, 1e-6, 1e-4
## All normalized to baseline
## Paper text: "worst case ~3% overhead"
## =============================================================================

### High BW, Heavy Write (PENNANT + LAMMPS)
| Batch Size | 1e-8 | 1e-6 | 1e-4 |
|-----------|------|------|------|
| 16        | 1.00 | 1.00 | 1.00 |
| 32        | 1.00 | 1.00 | 1.00 |
| 64        | 1.00 | 1.00 | 1.00 |
| 128       | 1.00 | 1.00 | 1.01 |
| 256       | 1.00 | 1.00 | 1.03 |

### Low BW, Heavy Write (NW + GCN)
| Batch Size | 1e-8 | 1e-6 | 1e-4 |
|-----------|------|------|------|
| 16        | 1.00 | 1.00 | 1.00 |
| 32        | 1.00 | 1.00 | 1.00 |
| 64        | 1.00 | 1.00 | 1.00 |
| 128       | 1.00 | 1.00 | 1.005|
| 256       | 1.00 | 1.00 | 1.01 |

### High BW, Heavy Read (GEMM + SC)
| Batch Size | 1e-8 | 1e-6 | 1e-4 |
|-----------|------|------|------|
| 16-256    | 1.00 | 1.00 | 1.00 |
| 256       | 1.00 | 1.00 | 1.005|


## =============================================================================
## FIGURE 10: Tag-in-DRAM Performance (Normalized to Naive TAD)
## Source: Paper Fig 10 (approximate from bar chart)
## Schemes: Naive TAD, Compound, Compound+MissMap, InBand Metadata, InBand+MissMap
## Also shows Cache Miss Rate (%) on right y-axis
## =============================================================================

| Workload | Miss% | NaiveTAD | Compound | C+MissMap | InBand | IB+MissMap |
|----------|-------|----------|----------|-----------|--------|------------|
| GEMM-S   | ~1%   | 1.00     | 0.87     | 0.78      | 0.85   | 0.77       |
| SC       | ~1%   | 1.00     | 0.87     | 0.79      | 0.85   | 0.78       |
| GEMM-B   | ~2%   | 1.00     | 0.87     | 0.80      | 0.85   | 0.79       |
| LJ       | ~4%   | 1.00     | 0.88     | 0.81      | 0.87   | 0.80       |
| GCN      | ~6%   | 1.00     | 0.90     | 0.82      | 0.89   | 0.81       |
| DLRM-HD  | ~8%   | 1.00     | 0.91     | 0.83      | 0.90   | 0.83       |
| PNT      | ~8%   | 1.00     | 0.91     | 0.83      | 0.90   | 0.83       |
| DLRM-HB  | ~10%  | 1.00     | 0.91     | 0.84      | 0.90   | 0.84       |
| GAT      | ~12%  | 1.00     | 0.94     | 0.86      | 0.93   | 0.85       |
| NW       | ~15%  | 1.00     | 0.95     | 0.87      | 0.93   | 0.86       |

Paper text: "In-Band+MissMap consistently achieves the best performance"
Paper text: "reducing execution time by 1-10% over Compound"
Paper text: "GEMM-S and SC (miss rate <3%) observe ~15-25% improvement over Naive baseline
             and ~8-10% over Compound"


## =============================================================================
## FIGURE 11: Write Ratio Sweep (G-mode RMW overhead)
## Source: Paper Fig 11 (approximate)
## Microbenchmarks: Stream and Random, at BW 30%/60%/90%
## Write ratios: 10% to 90%
## =============================================================================

| Write Ratio | BW 30% | BW 60% | BW 90% | Stream | Random |
|------------|--------|--------|--------|--------|--------|
| 10%        | 1.00   | 1.00   | 1.00   | 1.00   | 1.00   |
| 20%        | 1.00   | 1.00   | 1.00   | 1.00   | 1.00   |
| 30%        | 1.00   | 1.00   | 1.01   | 1.00   | 1.00   |
| 40%        | 1.00   | 1.00   | 1.01   | 1.00   | 1.01   |
| 50%        | 1.00   | 1.00   | 1.01   | 1.00   | 1.01   |
| 60% (unrealistic) | 1.00 | 1.01 | 1.02 | 1.00 | 1.02 |
| 70%        | 1.00   | 1.01   | 1.03   | 1.01   | 1.03   |
| 80%        | 1.01   | 1.02   | 1.06   | 1.02   | 1.06   |
| 90%        | 1.02   | 1.05   | 1.15   | 1.05   | 1.55   |

Paper text: "write ratio rarely exceeds 40% in practice"
Paper text: "within practical range, upper-bound overhead remains within 1%"


## =============================================================================
## FIGURE 12: Power Comparison (Normalized to Baseline)
## Source: Paper Fig 12 (approximate from bar chart)
## Schemes: COMET, R-Mode, Config-ECC, G-Mode, Domain-Specific ECC, DUO
## Paper text: "R-mode <0.1%, G-mode ~0.2%"
## Paper text: "Domain-ECC ~5-8% overhead"
## Paper text: "DUO reaches up to 15%"
## =============================================================================

| Workload | Comet | R-Mode | Config | G-Mode | Domain | DUO  |
|----------|-------|--------|--------|--------|--------|------|
| SC       | 1.00  | 1.00   | 1.00   | 1.00   | 1.00   | 1.16 |
| GEMM-S   | 1.00  | 1.00   | 1.00   | 1.00   | 1.00   | 1.01 |
| GEMM-B   | 1.00  | 1.00   | 1.02   | 1.00   | 1.02   | 1.03 |
| DLRM-HD  | 1.00  | 1.00   | 1.01   | 1.00   | 1.01   | 1.01 |
| DLRM-HB  | 1.00  | 1.00   | 1.05   | 1.00   | 1.05   | 1.07 |
| GAT      | 1.00  | 1.00   | 1.05   | 1.00   | 1.05   | 1.07 |
| GCN      | 1.00  | 1.00   | 1.12   | 1.00   | 1.13   | 1.16 |
| NW       | 1.00  | 1.00   | 1.00   | 1.00   | 1.00   | 1.06 |
| PNT      | 1.00  | 1.00   | 1.02   | 1.00   | 1.02   | 1.05 |
| LJ       | 1.00  | 1.00   | 1.02   | 1.00   | 1.02   | 1.05 |
| AVG      | 1.00  | 1.001  | 1.03   | 1.002  | 1.03   | 1.07 |


## =============================================================================
## TABLE V: Area and Latency (not simulated, for reference)
## =============================================================================

| Scheme   | Loc    | Area(um^2) | Power(mW) | Lat.D(ns) | Lat.C(ns) |
|----------|--------|-----------|-----------|-----------|-----------|
| Baseline | On-die | 1113      | 0.29      | -         | 1.40      |
|          | MC     | 98        | 0.02      | 0.38      | -         |
| R-mode   | On-die | 1182      | 0.30      | -         | +0.02     |
|          | MC     | 2100      | 0.34      | 0.61      | 2.52      |
| G-mode   | On-die | 1245      | 0.30      | -         | +0.04     |
|          | MC     | 5910      | 1.02      | 0.85      | 4.56      |
| Config   | On-die | 105       | 0.03      | -         | 0.42      |
|          | MC     | 3180      | 0.69      | 0.42      | 1.87      |
| DUO      | On-die | -         | -         | -         | -         |
|          | MC     | 9640      | 2.18      | 2.77      | 4.77      |
| Domain   | On-die | 295       | 0.07      | -         | 0.62      |
|          | MC     | 17240     | 4.58      | 0.38      | 19.84     |
| COMET    | On-die | 242       | 0.09      | 0.07      | 0.45      |
|          | MC     | 382       | 0.09      | 0.56      | -         |
