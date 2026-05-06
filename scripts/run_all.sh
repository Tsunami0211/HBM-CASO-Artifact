#!/bin/bash
# ============================================================================
# HBM-CASO Artifact: Master Run Script
# ============================================================================
# Runs all experiments for the ISCA 2026 artifact evaluation.
#
# Experiments:
#   1. Performance (Ramulator2):  Fig 8a, 8b, 9, 11
#   2. Power (DRAMSim3):          Fig 12
#   3. Tag-in-DRAM (Ramulator2):  Fig 10
#   4. Reliability (Python):      Table III, IV, Fig 7
#
# Usage:
#   ./scripts/run_all.sh           # Run everything
#   ./scripts/run_all.sh perf      # Performance only
#   ./scripts/run_all.sh power     # Power only
#   ./scripts/run_all.sh tag       # Tag-in-DRAM only
#   ./scripts/run_all.sh rel       # Reliability only
# ============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

MODE=${1:-all}

echo "============================================================"
echo "  HBM-CASO Artifact Evaluation"
echo "  Mode: $MODE"
echo "============================================================"

# --- Performance ---
if [[ "$MODE" == "all" || "$MODE" == "perf" ]]; then
    echo ""
    echo ">>> [1/4] Performance Evaluation (Ramulator2)"
    echo "    Fig 8(a): Basic comparison..."
    bash "$SCRIPT_DIR/performance/run_fig8a_perf_comparison.sh"

    echo "    Fig 8(b): Error rate sweep..."
    bash "$SCRIPT_DIR/performance/run_fig8b_error_rate_sweep.sh"

    echo "    Fig 9: Batch size sweep..."
    bash "$SCRIPT_DIR/performance/run_fig9_batch_size_sweep.sh"

    echo "    Fig 11: Write ratio sweep..."
    bash "$SCRIPT_DIR/performance/run_fig11_write_ratio_sweep.sh"
fi

# --- Power ---
if [[ "$MODE" == "all" || "$MODE" == "power" ]]; then
    echo ""
    echo ">>> [2/4] Power Evaluation (DRAMSim3)"
    echo "    Fig 12: Power overhead..."
    bash "$SCRIPT_DIR/power/run_fig12_power.sh"
fi

# --- Tag-in-DRAM ---
if [[ "$MODE" == "all" || "$MODE" == "tag" ]]; then
    echo ""
    echo ">>> [3/4] Tag-in-DRAM Evaluation (Ramulator2_Cache)"
    echo "    Fig 10: Tag management comparison..."
    bash "$SCRIPT_DIR/tag_in_dram/run_fig10_tag_in_dram.sh"
fi

# --- Reliability ---
if [[ "$MODE" == "all" || "$MODE" == "rel" ]]; then
    echo ""
    echo ">>> [4/4] Reliability Evaluation (Monte Carlo Simulation)"

    echo "    Table III: Error coverage..."
    python3 "$SCRIPT_DIR/reliability/run_table3_coverage.py" --trials 1000000

    echo "    Table IV: Transmission error detection..."
    python3 "$SCRIPT_DIR/reliability/run_table4_transmission.py" --trials 1000000

    echo "    Figure 7: Lifetime reliability..."
    python3 "$SCRIPT_DIR/reliability/run_fig7_lifetime.py" --cachelines 100000
fi

# --- Plot generation ---
echo ""
echo ">>> Generating plots..."
python3 "$ARTIFACT_ROOT/plots/plot_all.py"

echo ""
echo "============================================================"
echo "  All experiments completed!"
echo "  Results: $ARTIFACT_ROOT/results/"
echo "  Plots:   $ARTIFACT_ROOT/plots/output/"
echo "============================================================"
