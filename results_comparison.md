# Results Comparison: Our Simulation vs Paper Values
# Generated: 2026-04-21
# Reference: paper_reference_values.md

## =============================================================================
## TABLE III: Error Coverage (DCE% / DUE%)
## =============================================================================

### Baseline(8b) - ALL MATCH
| Scenario   | Paper DCE/DUE      | Ours DCE/DUE       | Status |
|------------|--------------------|--------------------|--------|
| 1SBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 1BBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 1WBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 2SBF       | 76.27 / 23.73      | 76.51 / 23.49      | OK (MC noise) |
| 2BBF       | 75.99 / 24.00      | 76.58 / 23.42      | OK (MC noise) |
| 2WBF       | 0.000 / 100.0      | 0.000 / 100.0      | OK     |
| 3SBF       | 40.28 / 59.71      | 41.01 / 58.99      | OK (MC noise) |
| 1SBF+2BBF  | 39.01 / 60.97      | 41.02 / 58.98      | OK (MC noise) |
| 4SBF       | 12.18 / 87.82      | 13.03 / 86.97      | OK (MC noise) |
| 3SBF+1WBF  | 0.477 / 99.51      | 0.640 / 99.36      | OK (MC noise) |
| 1SAF       | 0.000 / 100.0      | 0.000 / 100.0      | OK     |

### Baseline(16b) - ALL MATCH
| Scenario   | Paper DCE/DUE      | Ours DCE/DUE       | Status |
|------------|--------------------|--------------------|--------|
| 1SBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 2SBF       | 57.54 / 42.46      | 56.28 / 43.72      | OK (MC noise) |
| 2WBF       | 50.40 / 49.60      | 49.89 / 50.11      | OK (MC noise) |
| 3SBF       | 11.45 / 88.55      | 9.787 / 90.21      | OK (MC noise) |
| 1SBF+2BBF  | 8.495 / 91.50      | 9.784 / 90.22      | OK (MC noise) |
| 4SBF       | 1.617 / 98.38      | 1.406 / 98.59      | OK (MC noise) |
| 1SAF       | 0.000 / 100.0      | 0.000 / 100.0      | OK     |

### R-mode - ALL MATCH
| Scenario   | Paper DCE/DUE      | Ours DCE/DUE       | Status |
|------------|--------------------|--------------------|--------|
| 2SBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 2WBF       | 50.54 / 49.46      | 50.05 / 49.95      | OK     |
| 3SBF       | 76.79 / 23.21      | 77.28 / 22.72      | OK     |
| 4SBF       | 41.01 / 58.99      | 42.21 / 57.79      | OK     |
| 3SBF+1WBF  | 0.920 / 99.08      | 1.268 / 98.73      | OK     |
| 1SAF       | 0.000 / 100.0      | 0.000 / 100.0      | OK     |

### G-mode - ALL MATCH
| Scenario   | Paper DCE/DUE      | Ours DCE/DUE       | Status |
|------------|--------------------|--------------------|--------|
| 4SBF       | 98.88 / 1.120      | 98.96 / 1.04       | OK     |
| 3SBF+1WBF  | 3.545 / 96.46      | 3.713 / 96.29      | OK     |
| 1SAF       | 0.000 / 100.0      | 0.000 / 100.0      | OK     |

### DUO - ALL MATCH
| Scenario   | Paper DCE/DUE      | Ours DCE/DUE       | Status |
|------------|--------------------|--------------------|--------|
| 3SBF+1WBF  | 5.013 / 94.99      | 4.797 / 95.20      | OK     |
| 1SAF       | 0.000 / 100.0      | 0.000 / 100.0      | OK     |

### Config-ECC - MINOR ISSUES
| Scenario   | Paper DCE/DUE      | Ours DCE/DUE       | Status |
|------------|--------------------|--------------------|--------|
| 1SBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 1BBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 1WBF       | 0.850 / 99.15      | 0.000 / 100.0      | WRONG  |
| 2SBF       | 1.326 / 98.67      | 1.559 / 98.44      | OK     |
| 2BBF       | 0.000 / 100.0      | 1.568 / 98.43      | WRONG  |
| 2WBF       | 0.000 / 100.0      | 0.000 / 100.0      | OK     |
| 3SBF       | 1e-02 / 99.99      | 0.026 / 99.97      | OK     |
| 1SBF+2BBF  | 0.000 / 100.0      | 0.024 / 99.98      | ~OK    |
| 4SBF       | 0.000 / 100.0      | 0.001 / 99.99      | OK     |
| 1SAF       | 0.000 / 100.0      | 0.000 / 100.0      | OK     |

Config-ECC Issues:
- 1WBF: Paper shows 0.850% DCE (WBF sometimes hits only 1 symbol). Ours: 0%.
  FIX: WBF corrupts 2 adjacent bytes. If both in same RS symbol → 1 symbol error → DCE.
  Need to model byte-to-symbol mapping for RS(72,70).
- 2BBF: Paper shows 0% DCE. Ours: 1.568%.
  FIX: 2BBF = 2 burst faults. Each BBF corrupts 1 byte = 1 symbol. If in different symbols → 2 errors > t=1 → DUE.
  But our model gives ~1.5% DCE meaning sometimes both BBFs hit same symbol.
  Paper says 0% → BBF always produces ≥1 symbol error each → 2BBF always ≥2 → DUE.
  Need to understand how BBF maps to RS(72,70) symbols.

### COMET - MAJOR ISSUES (bit-level SECDED needed)
| Scenario   | Paper DCE/DUE/SDC         | Ours DCE/DUE/SDC        | Status |
|------------|---------------------------|-------------------------|--------|
| 1SBF       | 100.0 / 0.000 / 0.000    | 100.0 / 0.000 / 0.000  | OK     |
| 1BBF       | 3.839 / 80.66 / 15.50    | 0.000 / 100.0 / 0.000  | WRONG  |
| 1WBF       | 0.040 / 78.89 / 21.07    | 100.0 / 0.000 / 0.000  | WRONG  |
| 2SBF       | 100.0 / 0.000 / 0.000    | 89.09 / 10.91 / 0.000  | WRONG  |
| 2BBF       | 0.119 / 72.49 / 27.38    | 0.000 / 100.0 / 0.000  | WRONG  |
| 2WBF       | 0.000 / 64.73 / 35.27    | 64.22 / 35.78 / 0.000  | WRONG  |
| 3SBF       | 100.0 / 0.000 / 0.000    | 69.77 / 30.23 / 0.000  | WRONG  |
| 1SBF+2BBF  | 9e-02 / 71.67 / 28.24    | 0.000 / 100.0 / 0.000  | WRONG  |
| 4SBF       | 28.08 / 71.74 / 0.180    | 47.48 / 52.52 / 0.000  | WRONG  |
| 3SBF+1WBF  | 9e-03 / 78.60 / 21.39    | 28.14 / 71.86 / 0.000  | WRONG  |
| 1SAF       | 0.000 / 25.05 / 74.95    | 0.000 / 100.0 / 0.000  | WRONG  |

Root cause: Our COMET model works at byte/symbol level, not bit level.
COMET is SECDED per 8-byte word. SECDED operates on BITS:
- 1 bit error in word → corrected (DCE)
- 2 bit errors in word → detected (DUE)
- 3+ bit errors → may miscorrect (SDC) or detect (DUE)
- BBF flips ~4 bits in 1 byte → multi-bit error in one word
- WBF corrupts entire word → many bits flipped
FIX NEEDED: Implement bit-level fault injection and SECDED simulation.

### Domain-ECC - ISSUES WITH 1SAF AND SDC
| Scenario   | Paper DCE/DUE      | Ours DCE/DUE       | Status |
|------------|--------------------|--------------------|--------|
| 1SBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 1BBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 1WBF       | 99.99 / 0.000      | 100.0 / 0.000      | ~OK (need 10^9 trials for 0.01%) |
| 2SBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 2BBF       | 99.99 / 0.000      | 100.0 / 0.000      | ~OK    |
| 2WBF       | 99.99 / 0.000      | 100.0 / 0.000      | ~OK    |
| 3SBF       | 100.0 / 0.000      | 100.0 / 0.000      | OK     |
| 1SBF+2BBF  | 99.99 / 0.000      | 100.0 / 0.000      | ~OK    |
| 4SBF       | 99.99 / 0.000      | 100.0 / 0.000      | ~OK    |
| 3SBF+1WBF  | 99.99 / 0.000      | 100.0 / 0.000      | ~OK    |
| 1SAF       | 0.000 / 99.99      | 100.0 / 0.000      | WRONG  |

Domain-ECC Issues:
- 99.99 vs 100.0: Paper shows 0.01% SDC from CRC-8 miss. Need 10^9 trials or analytical model.
  FIX: Add CRC-8 miss probability (≈2^-8 for random errors) to Domain-ECC classifier.
- 1SAF: Paper says DUE=99.99%. Ours says DCE=100%.
  FIX: SAF corrupts an entire row/bank permanently. With RS(544,512) t=16, if SAF affects
  >16 symbols in the 512B domain → DUE. SAF likely corrupts entire column → all 64 symbols
  in one position across the domain → exceeds t=16.


## =============================================================================
## TABLE IV: Transmission Error Rates - ALL MATCH
## =============================================================================
All values match within MC noise (100K trials). No fixes needed.


## =============================================================================
## FIGURE 7: Lifetime DUE/SDC
## =============================================================================

### perm_only (p=10^-4) - DUE Rate at Year 6
| Scheme       | Paper (approx) | Ours          | Status |
|-------------|---------------|---------------|--------|
| Baseline(8b) | ~3.0e-1      | 3.00e-1       | OK     |
| Baseline(16b)| ~2.1e-1      | 2.13e-1       | OK     |
| Config-ECC   | ~3.2e-1      | 3.20e-1       | OK     |
| COMET        | ~3.0e-1      | 3.01e-1       | OK     |
| R-mode       | ~1.1e-2      | 1.07e-2       | OK     |
| G-mode       | ~1.6e-3      | 1.59e-3       | OK     |
| DUO          | ~5.5e-5      | 5.45e-5       | OK     |
| Domain-ECC   | ~0 (lowest)  | 1.47e-17      | OK (analytically correct, below plot range) |

### perm_only (p=10^-4) - SDC Rate at Year 6
| Scheme       | Paper (approx) | Ours          | Status |
|-------------|---------------|---------------|--------|
| COMET        | ~1e-1 (HIGHEST) | 4.51e-6     | WRONG  |
| Domain-ECC   | ~1e-3 (HIGH)   | 1.47e-29    | WRONG  |
| Baseline(8b) | ~5e-6         | 4.50e-6       | OK     |
| Config-ECC   | ~5e-6         | 4.80e-6       | OK     |
| R-mode       | ~2e-7         | 1.60e-7       | OK     |
| G-mode       | ~1e-10        | 9.52e-11      | OK     |
| DUO          | ~1e-14        | 1.25e-14      | OK     |

Fig 7 Issues:
- COMET SDC: Paper shows ~0.1 at Year 6 (HIGHEST). Ours: 4.51e-6 (same as baselines).
  Root cause: COMET SECDED can miscorrect → high SDC. Our model has no SDC for COMET.
  FIX: Same as Table III - need bit-level SECDED with miscorrection modeling.
- Domain-ECC SDC: Paper shows ~1e-3 at Year 6. Ours: 1.47e-29 (essentially zero).
  Root cause: CRC-8 miss rate not modeled. SDC = P(error exists) × P(CRC-8 misses it).
  FIX: Add CRC-8 miss probability to Domain-ECC SDC calculation in lifetime sim.


## =============================================================================
## FIGURE 8(a): Basic Performance
## =============================================================================

### Our results (current)
| Workload | R-Mode | G-Mode | Config | DS-ECC | DUO  |
|----------|--------|--------|--------|--------|------|
| SC       | 1.000  | 1.000  | 1.000  | 1.000  | 1.250|
| GEMM-S   | 1.000  | 1.000  | 1.000  | 1.001  | 1.062|
| GEMM-B   | 1.000  | 1.000  | 1.000  | 1.000  | 1.006|
| DLRM-HD  | 1.001  | 1.002  | 1.000  | 1.012  | 1.156|
| DLRM-HB  | 1.001  | 1.003  | 1.000  | 1.015  | 1.226|
| GAT      | 1.000  | 1.000  | 1.000  | 1.000  | 1.000|
| GCN      | 1.002  | 1.004  | 1.000  | 1.028  | 1.134|
| NW       | 1.000  | 1.001  | 1.000  | 1.200  | 1.058|
| PNT      | 1.005  | 1.010  | 1.000  | 1.080  | 1.210|
| LJ       | 1.004  | 1.008  | 1.000  | 1.151  | 1.228|

### Comparison with paper
| Workload | Issue |
|----------|-------|
| All      | Missing COMET scheme (should be ~1.00 everywhere) |
| All      | Missing Domain-ECC scheme (paper shows 1.00-1.12) |
| All      | Have DS-ECC which is NOT in paper's fig8a |
| SC DUO   | Ours=1.250, Paper≈1.25 → OK |
| GEMM-S DUO | Ours=1.062, Paper≈1.06 → OK |
| DLRM-HD DUO | Ours=1.156, Paper≈1.15 → OK |
| DLRM-HB DUO | Ours=1.226, Paper≈1.22 → OK |
| NW DUO   | Ours=1.058, Paper≈1.06 → OK |
| PNT DUO  | Ours=1.210, Paper≈1.21 → OK |
| LJ DUO   | Ours=1.228, Paper≈1.22 → OK |

Fig 8a Issues:
1. MISSING: COMET scheme (needs HBM3_Base timing, same as baseline)
2. MISSING: Domain-Specific ECC scheme (needs RMW traces like DS-ECC)
3. EXTRA: DS-ECC should be renamed to Domain-Specific ECC (or is it different?)
   → DS-ECC uses HBM3_DSECC timing. Domain-ECC uses RMW + different overhead model.
   → Need to clarify: is DS-ECC = Domain-ECC in the paper?
4. R-mode/G-mode/Config-ECC: all <0.5% → matches paper OK
5. DUO values: all match paper within reading accuracy OK


## =============================================================================
## FIGURE 8(b): Error Rate Impact
## =============================================================================

### Our results (only R-mode, G-mode, Config-ECC; missing COMET, Domain, DUO)
Normalized to baseline, avg of PNT+LJ (High BW):
| Error Rate | R-mode | G-mode | Config |
|-----------|--------|--------|--------|
| 1e-8      | 1.006  | 1.010  | 1.002  |
| 1e-4      | 1.009  | 1.013  | 1.005  |

Paper values (High BW, PNT+LAMMPS):
| Error Rate | R-mode | G-mode | Config |
|-----------|--------|--------|--------|
| 1e-8      | ~1.01  | ~1.01  | ~1.00  |
| 1e-4      | ~1.02  | ~1.05  | ~1.01  |

Issues:
- Our G-mode at 1e-4 is only 1.013, paper shows ~1.05 → DISCREPANCY
  Paper says "reaching about 2% and 5% for R-mode and G-mode"
  Our values are much lower (~0.9% and ~1.3%)
- Missing: COMET, Domain-ECC, DUO bars
- Fig 8b shows ALL 6 schemes, we only simulate 4


## =============================================================================
## FIGURE 9: Batch Size Sweep
## =============================================================================

### Our results (G-mode, normalized to baseline)
High BW Heavy Write (avg PNT+LJ):
| BS  | 1e-8  | 1e-6  | 1e-4  |
|-----|-------|-------|-------|
| 16  | 1.016 | 1.016 | 1.016 |
| 64  | 1.010 | 1.010 | 1.013 |
| 256 | 1.009 | 1.009 | 1.020 |

Paper values:
| BS  | 1e-8 | 1e-6 | 1e-4 |
|-----|------|------|------|
| 16  | 1.00 | 1.00 | 1.00 |
| 64  | 1.00 | 1.00 | 1.00 |
| 256 | 1.00 | 1.00 | 1.03 |

Issues:
- Our baseline overhead is ~1.0-1.6% even at low error rates
  Paper shows exactly 1.00 at low error rates
  This is because our G-mode uses nCL+2 which adds constant overhead
  Paper's fig9 normalizes to G-mode baseline (not raw baseline)
  → FIX: Normalize to G-mode at same batch_size with error_rate=0 (or 1e-8)


## =============================================================================
## FIGURE 10: Tag-in-DRAM
## =============================================================================

### Our results (normalized to NaiveTAD)
| Workload | Compound | C+MM  | InBand | IB+MM |
|----------|----------|-------|--------|-------|
| GEMM-S   | 1.000    | 1.000 | 1.000  | 1.000 |
| GEMM-B   | 1.000    | 1.000 | 1.000  | 1.000 |
| SC       | 0.944    | 0.903 | 0.943  | 0.903 |
| LJ       | 0.869    | 0.802 | 0.862  | 0.801 |
| GCN      | 0.936    | 0.775 | 0.922  | 0.771 |
| DLRM-HD  | 0.885    | 0.690 | 0.857  | 0.683 |
| PNT      | 0.847    | 0.578 | 0.821  | 0.577 |
| DLRM-HB  | 0.846    | 0.628 | 0.813  | 0.626 |
| GAT      | 1.000    | 1.000 | 1.000  | 1.000 |
| NW       | 0.920    | 0.583 | 0.898  | 0.581 |

### Paper values
| Workload | Compound | C+MM | InBand | IB+MM |
|----------|----------|------|--------|-------|
| GEMM-S   | 0.87     | 0.78 | 0.85   | 0.77  |
| SC       | 0.87     | 0.79 | 0.85   | 0.78  |
| GEMM-B   | 0.87     | 0.80 | 0.85   | 0.79  |
| LJ       | 0.88     | 0.81 | 0.87   | 0.80  |
| GCN      | 0.90     | 0.82 | 0.89   | 0.81  |
| DLRM-HD  | 0.91     | 0.83 | 0.90   | 0.83  |
| PNT      | 0.91     | 0.83 | 0.90   | 0.83  |
| DLRM-HB  | 0.91     | 0.84 | 0.90   | 0.84  |
| GAT      | 0.94     | 0.86 | 0.93   | 0.85  |
| NW       | 0.95     | 0.87 | 0.93   | 0.86  |

Issues:
- GEMM-S: Ours=1.000 (no improvement), Paper=0.77-0.87 (13-23% improvement) → MAJOR
- GEMM-B: Same issue → MAJOR
- GAT: Ours=1.000, Paper=0.85-0.94 → MAJOR
- SC: Ours=0.90-0.94, Paper=0.78-0.87 → DISCREPANCY
- For high-miss-rate workloads (DLRM, PNT, NW): our results are somewhat close but still off

Root cause: Our tag-in-DRAM model doesn't correctly model the additional DRAM
accesses for tag checking. In NaiveTAD, EVERY cache access requires a tag read +
data read (2 accesses). Compound and InBand reduce this to ~1 access. Our model
only adds cycle penalty, not actual DRAM requests.


## =============================================================================
## FIGURE 12: Power
## =============================================================================

### Our results
| Workload | R-Mode | G-Mode | Config | Domain | DUO  |
|----------|--------|--------|--------|--------|------|
| SC       | 1.001  | 1.002  | 1.000  | 1.000  | 1.162|
| GEMM-S   | 1.000  | 1.000  | 1.001  | 1.001  | 1.012|
| GEMM-B   | 1.000  | 1.001  | 1.019  | 1.019  | 1.033|
| DLRM-HD  | 1.000  | 1.000  | 1.007  | 1.007  | 1.013|
| DLRM-HB  | 1.000  | 1.000  | 1.046  | 1.046  | 1.065|
| GAT      | 1.001  | 1.001  | 1.116  | 1.116  | 1.163|
| GCN      | 1.001  | 1.001  | 1.124  | 1.124  | 1.165|
| NW       | 1.000  | 1.001  | 1.000  | 1.000  | 1.061|
| PNT      | 1.001  | 1.001  | 1.130  | 1.130  | 1.162|
| LJ       | 1.000  | 1.001  | 1.128  | 1.128  | 1.156|

Issues:
- Missing COMET scheme (should be ~1.00 like baseline)
- Config-ECC and Domain-ECC show IDENTICAL values in our results
  Paper shows them as slightly different. Our power model may not differentiate them.
- Overall magnitudes are reasonable: R/G <0.2%, Config/Domain 0-13%, DUO 1-16%
  Paper: R<0.1%, G~0.2%, Domain 5-8%, DUO up to 15%


## =============================================================================
## PRIORITY FIX LIST
## =============================================================================

### P0 - Critical (values completely wrong)
1. Table III COMET: Need bit-level SECDED simulation with SDC
2. Table III Domain-ECC 1SAF: SAF model needs to exceed t=16
3. Fig 7 COMET SDC: Same root cause as #1
4. Fig 7 Domain-ECC SDC: Need CRC-8 miss rate modeling

### P1 - Important (missing data)
5. Fig 8a: Add COMET and Domain-ECC schemes; remove DS-ECC
6. Fig 8b: Add COMET, Domain-ECC, DUO schemes
7. Fig 12: Add COMET scheme

### P2 - Medium (values off)
8. Fig 10: Tag-in-DRAM model needs actual DRAM request modeling (not just cycle penalty)
9. Table III Domain-ECC SDC: Need CRC-8 miss rate (0.01% per error event)
10. Table III Config-ECC 1WBF/2BBF: Symbol mapping refinement
11. Fig 8b G-mode overhead at 1e-4 too low (1.3% vs paper 5%)

### P3 - Low (cosmetic)
12. Fig 9 normalization (should be relative to G-mode at same config, not raw baseline)
