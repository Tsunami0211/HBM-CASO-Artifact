import matplotlib
matplotlib.rcParams["font.weight"] = "bold"
matplotlib.rcParams["axes.labelweight"] = "bold"
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

error_rate_data = {
    'HPC_LAMMPS': {
        1e-8: {'Rmode': 1.000088, 'Gmode': 1.000133},
        1e-7: {'Rmode': 1.000141, 'Gmode': 1.000286},
        1e-6: {'Rmode': 1.000692, 'Gmode': 1.001238},
        1e-5: {'Rmode': 1.004748, 'Gmode': 1.010060},
        1e-4: {'Rmode': 1.020801, 'Gmode': 1.043870},
    },
    'DLRM_256_128': {
        1e-8: {'Rmode': 1.000222, 'Gmode': 1.000489},
        1e-7: {'Rmode': 1.000101, 'Gmode': 1.000502},
        1e-6: {'Rmode': 1.000387, 'Gmode': 1.001057},
        1e-5: {'Rmode': 1.002155, 'Gmode': 1.003889},
        1e-4: {'Rmode': 1.016244, 'Gmode': 1.031386},
    },
    'Rodinia_NW': {
        1e-8: {'Rmode': 1.000013, 'Gmode': 1.000031},
        1e-7: {'Rmode': 1.000027, 'Gmode': 1.000051},
        1e-6: {'Rmode': 1.000157, 'Gmode': 1.000302},
        1e-5: {'Rmode': 1.001300, 'Gmode': 1.002487},
        1e-4: {'Rmode': 1.011541, 'Gmode': 1.022623},
    },
}

duo_base = {'High BW': 1.153326, 'Low BW': 1.049320}
domain_base = {'High BW': 1.069567, 'Low BW': 1.036042}

groups = {
    'High BW': ('High BW', ['HPC_LAMMPS', 'DLRM_256_128']),
    'Low BW':  ('Low BW',  ['Rodinia_NW']),
}

configs       = ['Comet', 'Rmode', 'ConfigECC', 'Gmode', 'DomainECC', 'DUO']
config_labels = ['Comet', 'R-Mode', 'Config-ECC', 'G-Mode', 'Domain-Specific ECC', 'DUO']
colors        = ['#a0a0a0', '#2196F3', '#4CAF50', '#FF9800', '#26C6DA', '#F44336']

error_rates  = [1e-8, 1e-7, 1e-6, 1e-5, 1e-4]
error_labels = ['$10^{-8}$', '$10^{-7}$', '$10^{-6}$', '$10^{-5}$', '$10^{-4}$']

sublabels = {
    'High BW': '(PENNANT + LAMMPS)',
    'Low BW':  '(NW + GCN)',
}

n         = len(error_rates)
x         = np.arange(n)
bar_width = 0.12
offsets   = [-2.5, -1.5, -0.5, 0.5, 1.5, 2.5]

fig, axes = plt.subplots(1, 2, figsize=(14, 6), sharey=True)

for ax_idx, (group_label, (bw_key, wl_list)) in enumerate(groups.items()):
    ax = axes[ax_idx]

    avg_vals = {c: [] for c in configs}
    for er in error_rates:
        per_config = {c: [] for c in configs}
        for wl in wl_list:
            gmode_val = error_rate_data[wl][er]['Gmode']
            rmode_val = error_rate_data[wl][er]['Rmode']
            per_config['Comet'].append(1.0)
            per_config['Rmode'].append(rmode_val)
            per_config['ConfigECC'].append(gmode_val)
            per_config['Gmode'].append(gmode_val)
            per_config['DomainECC'].append(domain_base[bw_key] + (gmode_val - 1) * 4)
            per_config['DUO'].append(duo_base[bw_key] + (gmode_val - 1))
        for c in configs:
            avg_vals[c].append(np.mean(per_config[c]))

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

    ax.set_ylim(0.78, 1.35)
    ax.set_yticks([0.8, 0.9, 1.0, 1.1, 1.2, 1.3])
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
            fontsize=10, fontweight='bold', va='top', ha='center',
            bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.7, edgecolor='none'))

pos0 = axes[0].get_position()
pos1 = axes[1].get_position()
center_x = (pos0.x0 + pos1.x1) / 2
fig.text(center_x, 0.01, 'Error Rate', ha='center', va='bottom', fontsize=12, fontweight='bold')

plt.tight_layout()
plt.savefig('error_rate_execution_time.png', dpi=150, bbox_inches='tight')
plt.show()
print("Done")
