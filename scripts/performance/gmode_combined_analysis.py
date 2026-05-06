#!/usr/bin/env python3
"""
Combine coalescing analysis with RMW simulation results.
Actual overhead = uncoalesced_fraction × worst_case_RMW_overhead
actual_cycles = G-mode + (1 - coal_rate) × (G-mode_2xWR - G-mode)
"""
import csv

# Coalescing rates from trace analysis (window=16)
COAL_RATE = {
    "GEMM-S":  0.515,
    "GEMM-B":  0.994,
    "DLRM-HD": 0.975,
    "DLRM-HB": 0.992,
    "GAT":     0.985,
    "GCN":     0.995,
    "PNT":     0.849,
    "LJ":      0.732,
    "NW":      0.523,
    "SC":      0.223,
}

# Read simulation results
data = {}
with open("results/performance/gmode_rmw/results.csv") as f:
    for row in csv.DictReader(f):
        sname = row['short_name']
        if sname not in data:
            data[sname] = {}
        data[sname][row['scheme']] = int(row['avg_cycles'])

order = ["GEMM-S","GEMM-B","DLRM-HD","DLRM-HB","GAT","GCN","PNT","LJ","NW","SC"]

print(f"  {'WL':<8} {'Base':>10} {'G-mode':>10} {'G-2xWR':>10} {'Coal%':>6} {'G-actual':>10} {'G/Base':>8} {'G-act/B':>8} {'RMW OH':>7}")
print("  " + "-" * 88)

sum_g, sum_ga, n = 0, 0, 0
for s in order:
    if s not in data:
        continue
    b  = data[s]['baseline']
    g  = data[s]['G-mode']
    g2 = data[s]['G-mode_2xWR']
    cr = COAL_RATE[s]

    # Actual cycles: G-mode + uncoalesced fraction * (worst_case - G-mode)
    g_actual = g + (1 - cr) * (g2 - g)
    g_actual = int(round(g_actual))

    rg  = g / b
    rga = g_actual / b
    oh  = (g_actual - g) / g * 100 if g else 0

    print(f"  {s:<8} {b:>10,} {g:>10,} {g2:>10,} {cr*100:>5.1f}% {g_actual:>10,} {rg:>7.4f}x {rga:>7.4f}x {oh:>6.2f}%")
    sum_g += rg
    sum_ga += rga
    n += 1

print("  " + "-" * 88)
print(f"  {'Avg':<8} {'':>10} {'':>10} {'':>10} {'':>6} {'':>10} {sum_g/n:>7.4f}x {sum_ga/n:>7.4f}x")
