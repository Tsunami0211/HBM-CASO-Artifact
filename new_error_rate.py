import matplotlib
matplotlib.rcParams["font.weight"] = "bold"
matplotlib.rcParams["axes.labelweight"] = "bold"
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# All results from real Ramulator2 simulation
# Error correction model:
#   COMET              : no EC penalty
#   R-mode             : 25 mem-cycle bubble per error
#   G-mode/Config/DUO  : 25 mem-cycle bubble + 1 extra read per error
#   Domain-ECC         : 8 extra reads per error (512B RS codeword)
# p_error = 1 - (1 - BER)^512 per read

sim_data = {
    'PNT': {
        'Comet':     {1e-8: 1.000000, 1e-7: 1.000000, 1e-6: 1.000000, 1e-5: 1.000000, 1e-4: 1.000000},
        'Rmode':     {1e-8: 1.002304, 1e-7: 1.002304, 1e-6: 1.002304, 1e-5: 1.002304, 1e-4: 1.002304},
        'Gmode':     {1e-8: 1.015529, 1e-7: 1.015504, 1e-6: 1.015830, 1e-5: 1.018174, 1e-4: 1.040925},
        'ConfigECC': {1e-8: 1.013276, 1e-7: 1.013288, 1e-6: 1.013357, 1e-5: 1.016010, 1e-4: 1.038432},
        'DomainECC': {1e-8: 1.239965, 1e-7: 1.240252, 1e-6: 1.242914, 1e-5: 1.269796, 1e-4: 1.532155},
        'DUO':       {1e-8: 1.101816, 1e-7: 1.101873, 1e-6: 1.101929, 1e-5: 1.104566, 1e-4: 1.129303},
    },
    'LJ': {
        'Comet':     {1e-8: 1.000000, 1e-7: 1.000000, 1e-6: 1.000000, 1e-5: 1.000000, 1e-4: 1.000000},
        'Rmode':     {1e-8: 1.001914, 1e-7: 1.001914, 1e-6: 1.001914, 1e-5: 1.001914, 1e-4: 1.001914},
        'Gmode':     {1e-8: 1.011619, 1e-7: 1.011657, 1e-6: 1.011908, 1e-5: 1.014268, 1e-4: 1.037539},
        'ConfigECC': {1e-8: 1.009630, 1e-7: 1.009656, 1e-6: 1.009941, 1e-5: 1.012319, 1e-4: 1.035594},
        'DomainECC': {1e-8: 1.280767, 1e-7: 1.281041, 1e-6: 1.283846, 1e-5: 1.312667, 1e-4: 1.590606},
        'DUO':       {1e-8: 1.113502, 1e-7: 1.113541, 1e-6: 1.113852, 1e-5: 1.116497, 1e-4: 1.142382},
    },
    'GCN': {
        'Comet':     {1e-8: 1.000000, 1e-7: 1.000000, 1e-6: 1.000000, 1e-5: 1.000000, 1e-4: 1.000000},
        'Rmode':     {1e-8: 1.001694, 1e-7: 1.001694, 1e-6: 1.001694, 1e-5: 1.001694, 1e-4: 1.001694},
        'Gmode':     {1e-8: 1.001709, 1e-7: 1.001560, 1e-6: 1.001481, 1e-5: 0.998800, 1e-4: 1.017631},
        'ConfigECC': {1e-8: 1.000016, 1e-7: 0.999849, 1e-6: 0.999847, 1e-5: 0.997492, 1e-4: 1.016148},
        'DomainECC': {1e-8: 1.101779, 1e-7: 1.101921, 1e-6: 1.104041, 1e-5: 1.124273, 1e-4: 1.328945},
        'DUO':       {1e-8: 1.049298, 1e-7: 1.049305, 1e-6: 1.049384, 1e-5: 1.047148, 1e-4: 1.067389},
    },
    'GAT': {
        'Comet':     {1e-8: 1.000000, 1e-7: 1.000000, 1e-6: 1.000000, 1e-5: 1.000000, 1e-4: 1.000000},
        'Rmode':     {1e-8: 1.000000, 1e-7: 1.000057, 1e-6: 1.000621, 1e-5: 1.006265, 1e-4: 1.061141},
        'Gmode':     {1e-8: 1.000000, 1e-7: 1.000057, 1e-6: 1.000623, 1e-5: 1.006287, 1e-4: 1.061342},
        'ConfigECC': {1e-8: 1.000000, 1e-7: 1.000057, 1e-6: 1.000623, 1e-5: 1.006287, 1e-4: 1.061342},
        'DomainECC': {1e-8: 1.002577, 1e-7: 1.002577, 1e-6: 1.002593, 1e-5: 1.002725, 1e-4: 1.050335},
        'DUO':       {1e-8: 1.000147, 1e-7: 1.000204, 1e-6: 1.000769, 1e-5: 1.006413, 1e-4: 1.061289},
    },
}

groups = {
    'High BW': ['PNT', 'LJ'],
    'Low BW':  ['GCN', 'GAT'],
}

configs       = ['Comet', 'Rmode', 'ConfigECC', 'Gmode', 'DUO', 'DomainECC']
config_labels = ['Comet', 'R-Mode', 'Config-ECC', 'G-Mode', 'DUO', 'Domain-Specific ECC']
colors        = ['#a0a0a0', '#2196F3', '#4CAF50', '#FF9800', '#F44336', '#26C6DA']

error_rates  = [1e-8, 1e-7, 1e-6, 1e-5, 1e-4]
error_labels = ['$10^{-8}$', '$10^{-7}$', '$10^{-6}$', '$10^{-5}$', '$10^{-4}$']

sublabels = {
    'High BW': '(PNT + LAMMPS)',
    'Low BW':  '(GCN + GAT)',
}

n         = len(error_rates)
x         = np.arange(n)
bar_width = 0.12
offsets   = [-2.5, -1.5, -0.5, 0.5, 1.5, 2.5]

fig, axes = plt.subplots(1, 2, figsize=(14, 6), sharey=True)

for ax_idx, (group_label, wl_list) in enumerate(groups.items()):
    ax = axes[ax_idx]

    avg_vals = {c: [] for c in configs}
    for er in error_rates:
        for c in configs:
            vals = [sim_data[wl][c][er] for wl in wl_list]
            avg_vals[c].append(np.mean(vals))

    for c, color, offset in zip(configs, colors, offsets):
        ax.bar(x + offset * bar_width, avg_vals[c], bar_width,
               color=color, alpha=0.92,
               edgecolor='black', linewidth=0.8, zorder=3)

    ax.axhline(y=1.0, color='gray', linestyle='--', linewidth=1, alpha=0.7, zorder=2)
    ax.yaxis.grid(True, alpha=0.3, zorder=0)
    ax.set_axisbelow(True)

    ax.set_xticks(x)
    ax.set_xticklabels(error_labels, fontsize=10)
    ax.tick_params(axis='x', labelsize=10, labelcolor='black')
    for lbl in ax.get_xticklabels():
        lbl.set_color('black')
        lbl.set_fontweight('bold')

    ax.set_ylim(0.75, 1.75)
    ax.set_yticks([0.75, 1.00, 1.25, 1.50, 1.75])
    ax.tick_params(axis='y', labelsize=10)
    for lbl in ax.get_yticklabels():
        lbl.set_fontweight('bold')

    if ax_idx == 0:
        ax.set_ylabel('Normalized\nExecution Time', fontsize=12, fontweight='bold')
        ax.text(-0.10, 1.02, '(b)', transform=ax.transAxes,
                fontsize=12, fontweight='bold', ha='center', va='bottom')

    line1 = "High BW Util." if group_label == 'High BW' else "Low BW Util."
    line2 = sublabels[group_label]
    ax.text(0.5, 0.97, f"{line1}\n{line2}", transform=ax.transAxes,
            fontsize=10, fontweight='bold', va='top', ha='center')

handles = [mpatches.Patch(facecolor=c, edgecolor='black', linewidth=0.8, alpha=0.92, label=l)
           for c, l in zip(colors, config_labels)]
fig.legend(handles=handles,
           loc='lower center',
           bbox_to_anchor=(0.5, 1.0),
           ncol=6,
           fontsize=9,
           frameon=False,
           columnspacing=0.8,
           handlelength=1.2)
for text in fig.legends[0].get_texts():
    text.set_fontweight('bold')

pos0 = axes[0].get_position()
pos1 = axes[1].get_position()
center_x = (pos0.x0 + pos1.x1) / 2
fig.text(center_x, 0.01, 'Error Rate', ha='center', va='bottom', fontsize=12, fontweight='bold')

plt.tight_layout()
plt.subplots_adjust(top=0.88)
plt.savefig('error_rate_execution_time.png', dpi=150, bbox_inches='tight')
plt.show()
print("Done")
