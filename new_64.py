import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# All results from Ramulator2 simulation, normalized to baseline
# Baseline/COMET: orig traces + HBM3_Base
# R-mode: orig traces + HBM3_RMode (nCL+1)
# G-mode: L2-filtered traces + HBM3_GMode (nCL+1)
# Config-ECC: L2-filtered traces + HBM3_Base
# Domain-ECC: domain coalesced traces (WINDOW=32) + HBM3_DSECC (nWR=4)
# DUO: orig traces + HBM3_DUO (BL=5)

# Workloads sorted by write ratio
# Each entry: (label, write_ratio, Comet, Rmode, ConfigECC, Gmode, DomainECC, DUO)
workloads = [
    ('SC',      0.0000, 1.000000, 1.000000, 1.000000, 1.000000, 1.000100, 1.124900),
    ('GEMM-S',  0.0418, 1.000000, 1.000000, 1.000000, 1.000000, 1.004000, 1.119500),
    ('GEMM-B',  0.1531, 1.000000, 1.000000, 1.000000, 1.000000, 1.061400, 1.096800),
    ('DLRM-HD', 0.2275, 1.000000, 1.000500, 1.000400, 1.000900, 1.096600, 1.072000),
    ('DLRM-HB', 0.3175, 1.000000, 1.000900, 1.000100, 1.001000, 1.158200, 1.111200),
    ('GAT',     0.3900, 1.000000, 1.000000, 1.000000, 1.000000, 1.002600, 1.000100),
    ('GCN',     0.4100, 1.000000, 1.001700, 1.000000, 1.001700, 1.101800, 1.049300),
    ('NW',      0.4412, 1.000000, 1.000100, 1.039200, 1.039500, 1.076900, 1.012700),
    ('PNT',     0.4693, 1.000000, 1.002300, 1.013300, 1.015500, 1.240000, 1.101800),
    ('LJ',      0.4750, 1.000000, 1.001900, 1.009600, 1.011600, 1.280800, 1.113500),
]

x_labels     = [w[0] for w in workloads]
write_ratios = [w[1] / (1 + w[1]) for w in workloads]

configs       = ['Comet', 'Rmode', 'ConfigECC', 'Gmode', 'DomainECC', 'DUO']
config_labels = ['Comet', 'R-Mode', 'Config-ECC', 'G-Mode', 'Domain-Specific ECC', 'DUO']
colors        = ['#a0a0a0', '#2196F3', '#4CAF50', '#FF9800', '#26C6DA', '#F44336']

norm_times = {c: [] for c in configs}
for w in workloads:
    norm_times['Comet'].append(w[2])
    norm_times['Rmode'].append(w[3])
    norm_times['ConfigECC'].append(w[4])
    norm_times['Gmode'].append(w[5])
    norm_times['DomainECC'].append(w[6])
    norm_times['DUO'].append(w[7])

n         = len(workloads)
x         = np.arange(n)
bar_width = 0.12
offsets   = [-2.5, -1.5, -0.5, 0.5, 1.5, 2.5]

fig, ax1 = plt.subplots(figsize=(16, 6.5))

for c, label, color, offset in zip(configs, config_labels, colors, offsets):
    ax1.bar(x + offset * bar_width, norm_times[c], bar_width,
            label=label, color=color, alpha=0.92,
            edgecolor='black', linewidth=0.8, zorder=3)

ax1.axhline(y=1.0, color='gray', linestyle='--', linewidth=1, alpha=0.7, zorder=2)
ax1.yaxis.grid(True, alpha=0.3, zorder=0)
ax1.set_axisbelow(True)

ax1.set_ylim(0.8, 1.3)
ax1.set_yticks([0.8, 0.9, 1.0, 1.1, 1.2, 1.3])

ax1.set_xticks(x)
ax1.set_xticklabels(x_labels, fontsize=10, fontweight='bold')
ax1.set_xlabel('')
ax1.set_ylabel('Normalized\nExecution Time', fontsize=12, fontweight='bold')
ax1.text(-0.045, 1.02, '(a)', transform=ax1.transAxes,
         fontsize=12, fontweight='bold', ha='center', va='bottom', rotation=0)

ax1.tick_params(axis='y', labelsize=10)
for label in ax1.get_yticklabels():
    label.set_fontweight('bold')

ax2 = ax1.twinx()
ax2.plot(x, [wr * 100 for wr in write_ratios], color='#9b59b6', marker='D',
         linewidth=2, markersize=6, zorder=5)
ax2.set_ylabel('Write Ratio (%)', fontsize=12, fontweight='bold', color='#9b59b6', rotation=270, labelpad=15)
ax2.tick_params(axis='y', labelcolor='#9b59b6', labelsize=10)
for label in ax2.get_yticklabels():
    label.set_fontweight('bold')
ax2.set_ylim(0, 50)
ax2.yaxis.set_major_locator(plt.MultipleLocator(10))

handles1 = [mpatches.Patch(facecolor=c, edgecolor='black', linewidth=0.8, alpha=0.92, label=l)
            for c, l in zip(colors, config_labels)]
handle2  = plt.Line2D([0], [0], color='#9b59b6', marker='D',
                      linewidth=2, markersize=6, label='Write Ratio')
legend = ax1.legend(handles=handles1 + [handle2],
                    loc='lower center',
                    bbox_to_anchor=(0.5, 1.02),
                    ncol=7,
                    fontsize=9,
                    frameon=False,
                    columnspacing=0.8,
                    handlelength=1.2)
for text in legend.get_texts():
    text.set_fontweight('bold')

plt.tight_layout()
plt.subplots_adjust(top=0.88)
plt.show()
print("Done - saved to new_64.png and new_64.pdf")
