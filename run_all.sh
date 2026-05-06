#!/bin/bash
# ============================================================================
# HBM-CASO Artifact: One-Command Reproduction (ISCA 2026 #1366)
# ============================================================================
# Usage:
#   ./run_all.sh           # Build simulators + run all experiments + plot
#   ./run_all.sh perf      # Performance only  (Figures 8-10)
#   ./run_all.sh power     # Power only        (Figure 11)
#   ./run_all.sh rel       # Reliability only  (Tables III-IV, Figure 7)
# ============================================================================

set -e

ARTIFACT_ROOT="$(cd "$(dirname "$0")" && pwd)"
SCRIPT_DIR="$ARTIFACT_ROOT/scripts"

MODE=${1:-all}

echo "============================================================"
echo "  HBM-CASO Artifact Evaluation"
echo "  Mode: $MODE"
echo "============================================================"

# --- Auto-build simulators ---
build_ramulator2() {
    if [[ ! -f "$ARTIFACT_ROOT/ramulator2/build/ramulator2" ]]; then
        echo ""
        echo ">>> Building Ramulator2..."
        cd "$ARTIFACT_ROOT/ramulator2" && mkdir -p build && cd build
        cmake .. && make -j$(nproc)
        cd "$ARTIFACT_ROOT"
    else
        echo ">>> Ramulator2 already built."
    fi
}

build_dramsim3() {
    if [[ ! -f "$ARTIFACT_ROOT/DRAMsim3/build/dramsim3main" ]]; then
        echo ""
        echo ">>> Building DRAMSim3..."
        cd "$ARTIFACT_ROOT/DRAMsim3" && mkdir -p build && cd build
        cmake .. && make -j$(nproc)
        cd "$ARTIFACT_ROOT"
    else
        echo ">>> DRAMSim3 already built."
    fi
}

if [[ "$MODE" == "all" || "$MODE" == "perf" ]]; then
    build_ramulator2
fi
if [[ "$MODE" == "all" || "$MODE" == "power" ]]; then
    build_dramsim3
fi

# --- Reliability (Tables III-IV, Figure 7) ---
if [[ "$MODE" == "all" || "$MODE" == "rel" ]]; then
    echo ""
    echo ">>> [Reliability] Tables III-IV, Figure 7"

    echo "    Table III: Error coverage..."
    python3 "$SCRIPT_DIR/reliability/run_table3_coverage.py" --trials 1000000

    echo "    Table IV: Transmission error detection..."
    python3 "$SCRIPT_DIR/reliability/run_table4_transmission.py" --trials 1000000

    echo "    Figure 7: Lifetime reliability..."
    python3 "$SCRIPT_DIR/reliability/run_fig7_lifetime.py" --cachelines 100000
fi

# --- Performance (Figures 8-10) ---
if [[ "$MODE" == "all" || "$MODE" == "perf" ]]; then
    echo ""
    echo ">>> [Performance] Figures 8-10"

    echo "    Figure 8(a): Basic comparison..."
    bash "$SCRIPT_DIR/performance/run_fig8a_perf_comparison.sh"

    echo "    Figure 8(b): Error rate sweep..."
    bash "$SCRIPT_DIR/performance/run_fig8b_error_rate_sweep.sh"

    echo "    Figure 9: Batch size sweep..."
    bash "$SCRIPT_DIR/performance/run_fig9_batch_size_sweep.sh"

    echo "    Figure 10: Write ratio sweep..."
    bash "$SCRIPT_DIR/performance/run_fig10_write_ratio_sweep.sh"
fi

# --- Power (Figure 11) ---
if [[ "$MODE" == "all" || "$MODE" == "power" ]]; then
    echo ""
    echo ">>> [Power] Figure 11"
    bash "$SCRIPT_DIR/power/run_fig11_power.sh"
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
