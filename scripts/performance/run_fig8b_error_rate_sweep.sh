#!/bin/bash
# ============================================================================
# Figure 8(b): Error-Rate Impact on Performance
# ============================================================================
# Combines cycle-accurate simulation (from Fig 8a) with analytical error
# correction overhead model.  The simulation captures DRAM timing overhead
# (nCL+1 for R/G-mode, RMW for Domain-ECC/DUO).  The analytical model adds:
#   - Scrub/verification base overhead (constant at all BERs)
#   - Per-error correction re-reads (scales with post-ECC error rate)
#   - G-mode batch verification failure overhead (scales with BER & batch)
#
# Error rates tested: 1e-8, 1e-7, 1e-6, 1e-5, 1e-4
# Workloads: PENNANT+LAMMPS (High BW), NW+GCN (Low BW)
# ============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

FIG8A_RESULTS="$ARTIFACT_ROOT/results/performance/fig8a/results.csv"
OUTPUT_DIR="$ARTIFACT_ROOT/results/performance/fig8b"

mkdir -p "$OUTPUT_DIR"

# Check that fig8a results exist
if [ ! -f "$FIG8A_RESULTS" ]; then
    echo "ERROR: Fig 8a results not found at $FIG8A_RESULTS"
    echo "Please run run_fig8a_perf_comparison.sh first."
    exit 1
fi

echo "============================================================"
echo "  Figure 8(b): Error-Rate Impact on Performance"
echo "============================================================"

python3 "$SCRIPT_DIR/fig8b_error_correction_model.py" \
    --fig8a "$FIG8A_RESULTS" \
    --output-dir "$OUTPUT_DIR"

echo ""
echo "============================================================"
echo "  Done. Results: $OUTPUT_DIR/results.csv"
echo "============================================================"
