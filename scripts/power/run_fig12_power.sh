#!/bin/bash
# ============================================================================
# Figure 12: Normalized Power Overhead of Different ECC Schemes
# ============================================================================
# Uses DRAMSim3 with modified HBM3 configs to evaluate power consumption.
#
# 6 ECC schemes compared:
#   - Baseline (ecc_mode=none): no ECC overhead
#   - R-mode (ecc_mode=rmode): IDD4R=391 (+0.26% read current)
#   - G-mode (ecc_mode=gmode): IDD4R=392 (+0.51% read current)
#   - Config-ECC (ecc_mode=config_ecc): +1 cycle R/W delay, RMW on writes
#   - Domain-Specific ECC (ecc_mode=domain_ecc): RMW on writes, no timing penalty
#   - DUO (ecc_mode=duo): BL=5, burst_cycle=3, +2/+8 R/W decode latency
#
# Key metrics: total_energy, average_power (per channel, aggregated)
# ============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ARTIFACT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

DRAMSIM3="$ARTIFACT_ROOT/DRAMsim3/build/dramsim3main"
CONFIG_DIR="$ARTIFACT_ROOT/DRAMsim3/configs"
TRACE_DIR="$ARTIFACT_ROOT/DRAMsim3/baseline"
OUTPUT_DIR="$ARTIFACT_ROOT/results/power/fig12"

mkdir -p "$OUTPUT_DIR"

# --- Workloads ---
WORKLOADS=(
    "GEMM_Traces_GEMM_Softmax"
    "GEMM_Traces_GEMM_Base"
    "DLRM_Traces_DLRM_1024_32"
    "DLRM_Traces_DLRM_256_128"
    "GNN_Traces_GAT_Cora"
    "GNN_Traces_GCN_Cora"
    "HPC_Traces_PENNANT"
    "HPC_Traces_LAMMPS_LJ"
    "Rodinia_Traces_NW"
    "Rodinia_Traces_StreamCluster"
)

declare -A SHORT_NAMES=(
    ["GEMM_Traces_GEMM_Softmax"]="GEMM-S"
    ["GEMM_Traces_GEMM_Base"]="GEMM-B"
    ["DLRM_Traces_DLRM_1024_32"]="DLRM-HD"
    ["DLRM_Traces_DLRM_256_128"]="DLRM-HB"
    ["GNN_Traces_GAT_Cora"]="GAT"
    ["GNN_Traces_GCN_Cora"]="GCN"
    ["HPC_Traces_PENNANT"]="PNT"
    ["HPC_Traces_LAMMPS_LJ"]="LJ"
    ["Rodinia_Traces_NW"]="NW"
    ["Rodinia_Traces_StreamCluster"]="SC"
)

# --- ECC Configs (mapping to .ini files) ---
ECC_SCHEMES=(
    "baseline:HBM3_baseline.ini"
    "COMET:HBM3_baseline.ini"
    "R-mode:HBM3_rmode.ini"
    "G-mode:HBM3_gmode.ini"
    "Config-ECC:HBM3_config_ecc.ini"
    "Domain-ECC:HBM3_domain_ecc.ini"
    "DUO:HBM3_DUO.ini"
)

SIM_CYCLES=10000000

RESULT_CSV="$OUTPUT_DIR/results.csv"

echo "============================================================"
echo "  Figure 12: Power Overhead of ECC Schemes (DRAMSim3)"
echo "============================================================"

echo "workload,short_name,scheme,total_energy,average_power,num_cycles" > "$RESULT_CSV"

for wl in "${WORKLOADS[@]}"; do
    sname="${SHORT_NAMES[$wl]}"
    trace_file="$TRACE_DIR/${wl}.trace"

    if [ ! -f "$trace_file" ]; then
        echo "[WARN] Trace not found: $trace_file"
        continue
    fi

    echo ""
    echo "=== $wl ($sname) ==="

    for scheme_spec in "${ECC_SCHEMES[@]}"; do
        IFS=':' read -r label config_file <<< "$scheme_spec"

        config_path="$CONFIG_DIR/$config_file"
        if [ ! -f "$config_path" ]; then
            echo "  [WARN] Config not found: $config_path"
            continue
        fi

        out_dir="$OUTPUT_DIR/${wl}_${label}"
        mkdir -p "$out_dir"

        # Run DRAMSim3
        cd "$ARTIFACT_ROOT/DRAMsim3"
        ./build/dramsim3main "$config_path" \
            -c "$SIM_CYCLES" \
            -t "$trace_file" \
            -o "$out_dir" > /dev/null 2>&1

        # Parse JSON output for power metrics
        json_file="${out_dir}/dramsim3.json"
        if [ ! -f "$json_file" ]; then
            echo "  [WARN] $label: no JSON output"
            continue
        fi

        # Aggregate power across all channels
        result=$(python3 - "$json_file" <<'PYEOF'
import json, sys

with open(sys.argv[1]) as f:
    data = json.load(f)

total_energy = 0
total_power = 0
num_channels = 0

for ch_key in sorted(data.keys(), key=lambda x: int(x) if x.isdigit() else float('inf')):
    if not ch_key.isdigit():
        continue
    ch = data[ch_key]
    total_energy += ch.get('total_energy', 0)
    total_power += ch.get('average_power', 0)
    num_channels += 1

avg_power = total_power / num_channels if num_channels > 0 else 0
num_cycles = data.get('0', {}).get('num_cycles', 0)
print(f"{total_energy:.2f},{avg_power:.4f},{num_cycles}")
PYEOF
)

        IFS=',' read -r energy power cycles <<< "$result"
        echo "$wl,$sname,$label,$energy,$power,$cycles" >> "$RESULT_CSV"
        echo "  $label: energy=$energy  avg_power=$power mW  cycles=$cycles"
    done
done

echo ""
echo "============================================================"
echo "  Generating normalized results..."
echo "============================================================"

# Normalize to baseline
python3 - "$RESULT_CSV" "$OUTPUT_DIR/normalized.csv" << 'PYEOF'
import csv, sys

SHORT_NAMES = {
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

results_file = sys.argv[1]
output_file = sys.argv[2]

data = {}
with open(results_file) as f:
    reader = csv.DictReader(f)
    for row in reader:
        wl = row['workload']
        scheme = row['scheme']
        power = float(row['average_power'])
        if wl not in data:
            data[wl] = {}
        data[wl][scheme] = power

with open(output_file, 'w') as f:
    f.write("workload,short_name,scheme,normalized_power\n")
    for wl in data:
        baseline = data[wl].get('baseline', 1)
        sname = SHORT_NAMES.get(wl, wl.split('_')[-1])
        for scheme, power in data[wl].items():
            norm = power / baseline if baseline > 0 else 0
            f.write(f"{wl},{sname},{scheme},{norm:.4f}\n")

print(f"Normalized power results written to {output_file}")

# Print summary
print("\nPower Summary (normalized to baseline):")
print(f"{'Workload':<30} {'Baseline':>10} {'R-mode':>10} {'G-mode':>10} {'Config':>10} {'Domain':>10} {'DUO':>10}")
print("-" * 100)
for wl in data:
    baseline = data[wl].get('baseline', 1)
    sname = SHORT_NAMES.get(wl, wl.split('_')[-1])
    vals = []
    for s in ['baseline', 'R-mode', 'G-mode', 'Config-ECC', 'Domain-ECC', 'DUO']:
        v = data[wl].get(s, 0)
        norm = v / baseline if baseline > 0 else 0
        vals.append(f"{norm:.3f}")
    print(f"{sname:<30} {'  '.join(vals)}")
PYEOF

echo ""
echo "  Done. Results: $RESULT_CSV"
echo "  Normalized: $OUTPUT_DIR/normalized.csv"
