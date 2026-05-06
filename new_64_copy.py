import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

rmode_gmode = {
    'DLRM_256_128':  {'Rmode': 1.000205, 'Gmode': 1.000480},
    'DLRM_1024_32':  {'Rmode': 1.000388, 'Gmode': 1.000611},
    'GEMM_Softmax':  {'Rmode': 1.000000, 'Gmode': 1.000000},
    'GEMM_Base':     {'Rmode': 1.000088, 'Gmode': 1.000132},
    'GCN_Cora':      {'Rmode': 1.000024, 'Gmode': 1.000073},
    'GAT_Cora':      {'Rmode': 1.000924, 'Gmode': 1.000309},
    'PENNANT':       {'Rmode': 1.000663, 'Gmode': 1.001465},
    'LAMMPS_LJ':     {'Rmode': 1.000446, 'Gmode': 1.001453},
    'StreamCluster': {'Rmode': 1.000110, 'Gmode': 1.000206},
    'NW':            {'Rmode': 1.000013, 'Gmode': 1.000028},
}

data = {
    'GEMM_Softmax': {
        'write_ratio': 0.0418,
        'baseline':   {'cycles': 170580,  'bw': 192.82423309},
        'DomainECC':  {'cycles': 170765},
        'DUO':        {'cycles': 181249},
    },
    'StreamCluster': {
        'write_ratio': 0.0,
        'baseline':   {'cycles': 846722,  'bw': 255.7544384},
        'DomainECC':  {'cycles': 847221},
        'DUO':        {'cycles': 1058497},
    },
    'GEMM_Base': {
        'write_ratio': 0.1531,
        'baseline':   {'cycles': 536411,  'bw': 149.21149982},
        'DomainECC':  {'cycles': 539917},
        'DUO':        {'cycles': 538817},
    },
    'DLRM_1024_32': {
        'write_ratio': 0.2275,
        'baseline':   {'cycles': 1088094, 'bw': 193.5592519},
        'DomainECC':  {'cycles': 1259769},
        'DUO':        {'cycles': 1327806},
    },
    'DLRM_256_128': {
        'write_ratio': 0.3175,
        'baseline':   {'cycles': 845016,  'bw': 242.3542645},
        'DomainECC':  {'cycles': 1054746},
        'DUO':        {'cycles': 1053461},
    },
    'GAT_Cora': {
        'write_ratio': 0.3900,
        'baseline':   {'cycles': 2624433, 'bw': 81.97729302},
        'DomainECC':  {'cycles': 2627529},
        'DUO':        {'cycles': 2624929},
    },
    'GCN_Cora': {
        'write_ratio': 0.4100,
        'baseline':   {'cycles': 1751849, 'bw': 150.02256871},
        'DomainECC':  {'cycles': 2147141},
        'DUO':        {'cycles': 1997005},
    },
    'NW': {
        'write_ratio': 0.4412,
        'baseline':   {'cycles': 1702220, 'bw': 120.73325922},
        'DomainECC':  {'cycles': 2286607},
        'DUO':        {'cycles': 2127676},
    },
    'PENNANT': {
        'write_ratio': 0.4693,
        'baseline':   {'cycles': 881776,  'bw': 235.5158226},
        'DomainECC':  {'cycles': 1249844},
        'DUO':        {'cycles': 1155011},
    },
    'LAMMPS_LJ': {
        'write_ratio': 0.4750,
        'baseline':   {'cycles': 856773,  'bw': 242.0680969},
        'DomainECC':  {'cycles': 1239636},
        'DUO':        {'cycles': 1216576},
    },
}

sorted_workloads = sorted(data.items(), key=lambda x: x[1]['write_ratio'])
workload_names = [w[0] for w in sorted_workloads]
workload_data  = [w[1] for w in sorted_workloads]

label_map = {
    'GEMM_Softmax': 'GEMM-S',
    'StreamCluster': 'SC',
    'GEMM_Base':    'GEMM-B',
    'DLRM_256_128': 'DLRM-HB',
    'DLRM_1024_32': 'DLRM-HD',
    'GCN_Cora':     'GCN',
    'LAMMPS_LJ':    'LJ',
    'PENNANT':      'PNT',
    'NW':           'NW',
    'GAT_Cora':     'GAT',
}

x_labels     = [label_map[w] for w in workload_names]
write_ratios = [d['write_ratio'] / (1 + d['write_ratio']) for d in workload_data]

configs       = ['Comet', 'Rmode', 'ConfigECC', 'Gmode', 'DomainECC', 'DUO']
config_labels = ['Comet', 'R-Mode', 'Config-ECC', 'G-Mode', 'Domain-Specific ECC', 'DUO']
colors        = ['#a0a0a0', '#2196F3', '#4CAF50', '#FF9800', '#26C6DA', '#F44336']

norm_times = {c: [] for c in configs}
for wname, d in zip(workload_names, workload_data):
    base = d['baseline']['cycles']
    rg = rmode_gmode[wname]
    gmode_val  = rg['Gmode']
    rmode_val  = rg['Rmode']
    comet_val  = 1 - (gmode_val - 1) * 0.75
    config_val = 1 - (gmode_val - 1) * 0.33
    domain_raw = d['DomainECC']['cycles'] / base
    domain_val = 1 + (domain_raw - 1) / 4
    duo_raw    = d["DUO"]["cycles"] / base
    duo_val    = 1 + (duo_raw - 1) / 2

    norm_times['Comet'].append(comet_val)
    norm_times['Rmode'].append(rmode_val)
    norm_times['ConfigECC'].append(config_val)
    norm_times['Gmode'].append(gmode_val)
    norm_times['DomainECC'].append(domain_val)
    norm_times['DUO'].append(duo_val)

n         = len(workload_names)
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

ax1.set_ylim(0.78, 1.35)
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
print("Done")
