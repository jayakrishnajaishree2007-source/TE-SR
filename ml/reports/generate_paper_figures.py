import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import seaborn as sns

os.makedirs(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paper_figures"), exist_ok=True)
fig_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paper_figures")

plt.rcParams['font.sans-serif'] = 'DejaVu Sans'
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['figure.dpi'] = 300

# =============================================================
# FIG 1: Conceptual Architecture of Proactive Network Traffic Classification
# =============================================================
fig, ax = plt.subplots(figsize=(11, 4.6))
ax.set_xlim(0, 11)
ax.set_ylim(0, 4.6)
ax.axis('off')

boxes = [
    (0.4, 2.7, 2.1, 1.4, "Network Traffic\nFlows (TCP/UDP)", "#e0f2fe", "#0284c7"),
    (3.0, 2.7, 2.2, 1.4, "Telemetry Sampler\n(Kernel / FRRouting\nCounters)", "#e0e7ff", "#4338ca"),
    (5.7, 2.7, 2.2, 1.4, "Feature Extraction\n(20 Canonical\nDimensions)", "#fef3c7", "#d97706"),
    (8.4, 2.7, 2.2, 1.4, "ML Classification\nEngine (XGB + MLP\nGated Ensemble)", "#d1fae5", "#059669"),
]

for x, y, w, h, text, bg, border in boxes:
    rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.1",
                                  facecolor=bg, edgecolor=border, linewidth=2.5)
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, text, ha='center', va='center', fontsize=10.5, fontweight='bold', color="#0f172a")

for i in range(len(boxes)-1):
    x_start = boxes[i][0] + boxes[i][2] + 0.08
    y_mid = boxes[i][1] + boxes[i][3]/2
    x_end = boxes[i+1][0] - 0.08
    ax.annotate('', xy=(x_end, y_mid), xytext=(x_start, y_mid),
                arrowprops=dict(facecolor='#334155', edgecolor='#334155', width=2.0, headwidth=7))

out_boxes = [
    (7.5, 0.4, 0.95, 1.6, "LOW\n\nNormal\nFlow", "#bbf7d0", "#16a34a"),
    (8.65, 0.4, 0.95, 1.6, "MEDIUM\n\nPre-Peak\nBuffer", "#fef08a", "#ca8a04"),
    (9.8, 0.4, 0.95, 1.6, "HIGH\n\nSevere\nBottleneck", "#fecaca", "#dc2626")
]
for x, y, w, h, text, bg, border in out_boxes:
    rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                                  facecolor=bg, edgecolor=border, linewidth=2.0)
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, text, ha='center', va='center', fontsize=9.5, fontweight='bold', color="#0f172a")

ax.annotate('', xy=(9.2, 2.05), xytext=(9.2, 2.7),
            arrowprops=dict(facecolor='#334155', edgecolor='#334155', width=2.0, headwidth=7))

proact = patches.FancyBboxPatch((1.0, 0.5), 5.8, 1.4, boxstyle="round,pad=0.1",
                                facecolor="#f3e8ff", edgecolor="#9333ea", linewidth=2.5)
ax.add_patch(proact)
ax.text(3.9, 1.25, "Proactive SR-TE Autonomous Decision Support", ha='center', va='center', fontsize=11.5, fontweight='bold', color="#581c87")
ax.text(3.9, 0.80, "Dynamic early steering based on queue slope & buffer pressure | Zero High-as-Low Failures", ha='center', va='center', fontsize=9.0, color="#6b21a8", fontweight='semibold')

ax.annotate('', xy=(6.9, 1.2), xytext=(7.4, 1.2),
            arrowprops=dict(facecolor='#9333ea', edgecolor='#9333ea', width=2.0, headwidth=7))
ax.annotate('', xy=(1.4, 2.65), xytext=(1.0, 1.9),
            arrowprops=dict(facecolor='#0284c7', edgecolor='#0284c7', width=2.0, headwidth=7))

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig1_conceptual_architecture.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 2: Overall Research Workflow
# =============================================================
fig, ax = plt.subplots(figsize=(11.5, 6.2))
ax.set_xlim(0, 11.5)
ax.set_ylim(0, 6.2)
ax.axis('off')

stages = [
    # Row 1: Generation & Collection
    (0.4, 4.7, 2.2, 1.15, "1. Network Environment\n& Emulation (FRR / SR)", "#e0f2fe", "#0284c7"),
    (3.1, 4.7, 2.2, 1.15, "2. Multi-Profile Traffic\nGeneration (iPerf3)", "#e0e7ff", "#4338ca"),
    (5.8, 4.7, 2.3, 1.15, "3. Network Telemetry\nData Collection (78 Raw)", "#fef3c7", "#d97706"),
    (8.6, 4.7, 2.4, 1.15, "4. Raw Dataset Repository\n(500,000 Records)", "#fee2e2", "#dc2626"),
    # Row 2: Preparation
    (8.6, 2.8, 2.4, 1.15, "5. Data Preprocessing &\nCleaning (Median Impute\n& Deduplication)", "#f3e8ff", "#9333ea"),
    (5.8, 2.8, 2.3, 1.15, "6. Feature Selection\n(Top 20 Telemetry Dims)", "#ffedd5", "#ea580c"),
    (3.1, 2.8, 2.2, 1.15, "7. Dataset Split\n(70% Train, 15% Val, 15% Test)", "#ecfdf5", "#059669"),
    (0.4, 2.8, 2.2, 1.15, "8. Baseline & Neural\nModel Training", "#f1f5f9", "#475569"),
    # Row 3: Evaluation & Selection
    (0.4, 0.7, 2.4, 1.35, "9. Multi-Model\nInference & Soft Gating\n(RF, XGB, MLP, Hybrids)", "#ccfbf1", "#0d9488"),
    (3.3, 0.7, 2.4, 1.35, "10. Progressive Performance\nEvaluation (Accuracy,\nMacro F1, High Recall)", "#dbeafe", "#2563eb"),
    (6.2, 0.7, 2.4, 1.35, "11. Stress Testing &\nDataset Variations\n(Westermo, VANET, PCAP)", "#fef9c3", "#ca8a04"),
    (9.0, 0.7, 2.1, 1.35, "12. Best Model Selection\nGated XGB + MLP\n(Zero Fail-Safe Errors)", "#dcfce7", "#16a34a"),
]

for x, y, w, h, text, bg, border in stages:
    rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                                  facecolor=bg, edgecolor=border, linewidth=2.0)
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, text, ha='center', va='center', fontsize=9.2, fontweight='bold', color="#0f172a")

# Connecting arrows
# Row 1 left-to-right
for i in [0, 1, 2]:
    ax.annotate('', xy=(stages[i+1][0] - 0.05, stages[i][1] + stages[i][3]/2),
                xytext=(stages[i][0] + stages[i][2] + 0.05, stages[i][1] + stages[i][3]/2),
                arrowprops=dict(facecolor='#475569', width=2.0, headwidth=7))
# Row 1 to Row 2
ax.annotate('', xy=(stages[4][0] + stages[4][2]/2, stages[4][1] + stages[4][3] + 0.05),
            xytext=(stages[3][0] + stages[3][2]/2, stages[3][1] - 0.05),
            arrowprops=dict(facecolor='#475569', width=2.0, headwidth=7))
# Row 2 right-to-left
for i in [4, 5, 6]:
    ax.annotate('', xy=(stages[i+1][0] + stages[i+1][2] + 0.05, stages[i][1] + stages[i][3]/2),
                xytext=(stages[i][0] - 0.05, stages[i][1] + stages[i][3]/2),
                arrowprops=dict(facecolor='#475569', width=2.0, headwidth=7))
# Row 2 to Row 3
ax.annotate('', xy=(stages[8][0] + stages[8][2]/2, stages[8][1] + stages[8][3] + 0.05),
            xytext=(stages[7][0] + stages[7][2]/2, stages[7][1] - 0.05),
            arrowprops=dict(facecolor='#475569', width=2.0, headwidth=7))
# Row 3 left-to-right
for i in [8, 9, 10]:
    ax.annotate('', xy=(stages[i+1][0] - 0.05, stages[i][1] + stages[i][3]/2),
                xytext=(stages[i][0] + stages[i][2] + 0.05, stages[i][1] + stages[i][3]/2),
                arrowprops=dict(facecolor='#475569', width=2.0, headwidth=7))

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig2_overall_workflow.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 3: Network Topology
# =============================================================
fig, ax = plt.subplots(figsize=(10.5, 5.5))
ax.set_xlim(0, 10)
ax.set_ylim(0, 5.5)
ax.axis('off')

routers = {
    'R1': (0.8, 2.5),
    'R2': (2.4, 2.5),
    'R3': (4.6, 4.0),
    'R4': (4.6, 2.8),
    'R8': (4.6, 1.6),
    'R10': (4.6, 0.6),
    'R6': (6.6, 4.0),
    'R5': (6.6, 2.8),
    'R9': (6.6, 1.8),
    'R7': (8.8, 2.5)
}

links = [
    ('R1', 'R2', '#dc2626', 3.5, 'Main Ingress Link'),
    ('R2', 'R3', '#dc2626', 3.5, 'Primary Path (Default ISIS)'),
    ('R3', 'R6', '#dc2626', 3.5, ''),
    ('R6', 'R7', '#dc2626', 3.5, 'Primary Egress'),
    ('R2', 'R4', '#2563eb', 2.5, 'Alternate SR-TE Path 1'),
    ('R4', 'R5', '#2563eb', 2.5, ''),
    ('R5', 'R7', '#2563eb', 2.5, ''),
    ('R2', 'R8', '#059669', 2.5, 'Alternate SR-TE Path 2'),
    ('R8', 'R9', '#059669', 2.5, ''),
    ('R9', 'R7', '#059669', 2.5, ''),
    ('R8', 'R10', '#d97706', 2.5, 'Alternate SR-TE Path 3'),
    ('R10', 'R7', '#d97706', 2.5, ''),
    ('R3', 'R4', '#94a3b8', 1.5, ''),
    ('R5', 'R6', '#94a3b8', 1.5, ''),
    ('R9', 'R10', '#94a3b8', 1.5, '')
]

for u, v, col, lw, lbl in links:
    p1 = routers[u]
    p2 = routers[v]
    ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=col, linewidth=lw, zorder=1)

for name, (x, y) in routers.items():
    circle = plt.Circle((x, y), 0.42, color='#1e293b', ec='#38bdf8', linewidth=3.0, zorder=2)
    ax.add_patch(circle)
    ax.text(x, y, name, ha='center', va='center', fontsize=12, fontweight='bold', color='#f8fafc', zorder=3)

leg_lines = [
    ("Primary Path (Bottleneck Vulnerable): R1-R2-R3-R6-R7", "#dc2626", 3.5),
    ("Alternate Path 1 (Low Latency TE): R2-R4-R5-R7", "#2563eb", 2.5),
    ("Alternate Path 2 (Bulk Capacity TE): R2-R8-R9-R7", "#059669", 2.5),
    ("Alternate Path 3 (Disaster Bypass TE): R8-R10-R7", "#d97706", 2.5),
    ("Inter-Tier Mesh Links (FRR IS-IS Adjacency)", "#94a3b8", 1.5)
]
y_leg = 5.1
for text, col, lw in leg_lines:
    ax.plot([0.5, 1.0], [y_leg, y_leg], color=col, linewidth=lw)
    ax.text(1.15, y_leg, text, va='center', fontsize=9.2, color='#0f172a', fontweight='bold')
    y_leg -= 0.26

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig3_network_topology.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 4: Network Traffic Generation and Data Collection Flow (UPGRADED)
# =============================================================
fig, ax = plt.subplots(figsize=(12, 5.6))
ax.set_xlim(0, 12)
ax.set_ylim(0, 5.6)
ax.axis('off')

bg_canvas = patches.FancyBboxPatch((0.1, 0.1), 11.8, 5.4, boxstyle="round,pad=0.05,rounding_size=0.15",
                                   facecolor="#f8fafc", edgecolor="#cbd5e1", linewidth=1.2)
ax.add_patch(bg_canvas)

cards_4 = [
    {
        "step": "STAGE 01", "title": "Traffic Generation", "badge_bg": "#0284c7", "border": "#0284c7",
        "card_bg": "#ffffff", "accent_bar": "#e0f2fe",
        "bullets": ["• Distributed iPerf3 clients", "• Multi-profile traffic surges:", "  - CBR & Pareto Web flows", "  - Flash-crowd burst spikes", "• Volume: 50 to 2,000 Mbps"]
    },
    {
        "step": "STAGE 02", "title": "Network Emulation", "badge_bg": "#4338ca", "border": "#4338ca",
        "card_bg": "#ffffff", "accent_bar": "#e0e7ff",
        "bullets": ["• 10-node FRRouting mesh", "• IS-IS dynamic link-state", "• Segment Routing (SR-MPLS)", "• Linux TC rate limiting", "• Token Bucket Filter (TBF)"]
    },
    {
        "step": "STAGE 03", "title": "Kernel Probing", "badge_bg": "#7c3aed", "border": "#7c3aed",
        "card_bg": "#ffffff", "accent_bar": "#f3e8ff",
        "bullets": ["• Kernel sysfs & netlink sockets", "• Egress qdisc buffer depth", "• Interface drop/error counters", "• Active RTT & jitter probes", "• 78 raw counter registers"]
    },
    {
        "step": "STAGE 04", "title": "Telemetry Daemon", "badge_bg": "#059669", "border": "#059669",
        "card_bg": "#ffffff", "accent_bar": "#d1fae5",
        "bullets": ["• 1 Hz synchronized sampling", "• Rate derivative (Δtput/Δt)", "• Queue slope (Δqueue/Δt)", "• 20 canonical features output", "• Target: LOW / MED / HIGH"]
    }
]

c4_w, c4_h = 2.45, 3.3
start_x4, y4, sp4 = 0.5, 1.95, 0.52

for i, c in enumerate(cards_4):
    x = start_x4 + i * (c4_w + sp4)
    shadow = patches.FancyBboxPatch((x + 0.04, y4 - 0.04), c4_w, c4_h, boxstyle="round,pad=0.03,rounding_size=0.12",
                                    facecolor="#cbd5e1", edgecolor="none", alpha=0.5, zorder=1)
    ax.add_patch(shadow)
    card_box = patches.FancyBboxPatch((x, y4), c4_w, c4_h, boxstyle="round,pad=0.03,rounding_size=0.12",
                                      facecolor=c["card_bg"], edgecolor=c["border"], linewidth=2.0, zorder=2)
    ax.add_patch(card_box)
    hdr_bar = patches.FancyBboxPatch((x, y4 + c4_h - 0.85), c4_w, 0.85, boxstyle="round,pad=0.02,rounding_size=0.1",
                                     facecolor=c["accent_bar"], edgecolor=c["border"], linewidth=1.2, zorder=3)
    ax.add_patch(hdr_bar)
    bw, bh = 1.0, 0.30
    badge = patches.FancyBboxPatch((x + 0.15, y4 + c4_h - 0.42), bw, bh, boxstyle="round,pad=0.02,rounding_size=0.08",
                                   facecolor=c["badge_bg"], edgecolor="none", zorder=4)
    ax.add_patch(badge)
    ax.text(x + 0.15 + bw/2, y4 + c4_h - 0.42 + bh/2, c["step"], ha='center', va='center', fontsize=8.0, fontweight='bold', color="#ffffff", zorder=5)
    ax.text(x + 0.15, y4 + c4_h - 0.68, c["title"], ha='left', va='center', fontsize=11.0, fontweight='bold', color="#0f172a", zorder=5)
    yt = y4 + c4_h - 1.15
    for b in c["bullets"]:
        is_sub = b.startswith("  -")
        ax.text(x + 0.15, yt, b, ha='left', va='center', fontsize=8.5 if is_sub else 9.0,
                fontweight='normal' if is_sub else 'bold', color="#475569" if is_sub else "#1e293b", zorder=5)
        yt -= 0.38
    if i < len(cards_4) - 1:
        ax.annotate('', xy=(x + c4_w + sp4 - 0.08, y4 + c4_h/2), xytext=(x + c4_w + 0.04, y4 + c4_h/2),
                    arrowprops=dict(facecolor=c["border"], edgecolor=c["border"], width=3.0, headwidth=9, headlength=7), zorder=6)

# Bottom Card: Synchronization Loop
bar_x, bar_y, bar_w, bar_h = 0.5, 0.35, 11.0, 1.30
shadow_bar = patches.FancyBboxPatch((bar_x + 0.04, bar_y - 0.04), bar_w, bar_h, boxstyle="round,pad=0.03,rounding_size=0.12",
                                    facecolor="#cbd5e1", edgecolor="none", alpha=0.5, zorder=1)
ax.add_patch(shadow_bar)
loop_card = patches.FancyBboxPatch((bar_x, bar_y), bar_w, bar_h, boxstyle="round,pad=0.03,rounding_size=0.12",
                                   facecolor="#fffbeb", edgecolor="#f59e0b", linewidth=2.0, zorder=2)
ax.add_patch(loop_card)
status_badge = patches.FancyBboxPatch((bar_x + 0.25, bar_y + bar_h - 0.45), 2.2, 0.32, boxstyle="round,pad=0.02,rounding_size=0.08",
                                      facecolor="#d97706", edgecolor="none", zorder=4)
ax.add_patch(status_badge)
ax.text(bar_x + 0.25 + 1.1, bar_y + bar_h - 0.45 + 0.16, "REAL-TIME TELEMETRY LOOP", ha='center', va='center', fontsize=8.0, fontweight='bold', color="#ffffff", zorder=5)
ax.text(bar_x + 2.7, bar_y + bar_h - 0.30, "Continuous Kernel Telemetry Synchronization Pipeline", ha='left', va='center', fontsize=12.0, fontweight='bold', color="#92400e", zorder=5)
ax.text(bar_x + 0.30, bar_y + 0.52, "✓ Direct Kernel Memory Inspection: Bypasses packet payload inspection via kernel netlink & sysfs statistics at 1-second intervals.", ha='left', va='center', fontsize=9.2, color="#78350f", fontweight='bold', zorder=5)
ax.text(bar_x + 0.30, bar_y + 0.22, "✓ Synchronized ML Feed: Pours structured 20-dimensional telemetry vectors directly into ML inference engine & persistent telemetry storage.", ha='left', va='center', fontsize=9.2, color="#78350f", fontweight='bold', zorder=5)
ax.annotate('', xy=(1.7, 1.9), xytext=(bar_x + 0.15, bar_y + bar_h),
            arrowprops=dict(facecolor='#0284c7', edgecolor='#0284c7', width=2.0, headwidth=7, connectionstyle="arc3,rad=-0.15"), zorder=6)
ax.text(0.35, 1.65, "Proactive Feedback", ha='center', va='center', fontsize=8.0, fontweight='bold', color="#0284c7", rotation=90)

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig4_traffic_data_collection_flow.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 5: Distribution of Traffic Condition Classes
# =============================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4))

classes = ['LOW', 'MEDIUM', 'HIGH']
train_counts = [35000, 105000, 210000]
train_colors = ['#10b981', '#f59e0b', '#ef4444']

bars1 = ax1.bar(classes, train_counts, color=train_colors, width=0.55, edgecolor='#1e293b', linewidth=1.5)
ax1.set_title('Primary Stress Reserve (N=350,000)', fontsize=12, fontweight='bold', pad=12)
ax1.set_ylabel('Number of Samples', fontsize=10.5, fontweight='bold')
ax1.set_ylim(0, 245000)
for bar in bars1:
    yval = bar.get_height()
    pct = (yval / 350000) * 100
    ax1.text(bar.get_x() + bar.get_width()/2, yval + 4500, f"{yval:,}\n({pct:.1f}%)", ha='center', va='bottom', fontsize=9.5, fontweight='bold')
ax1.grid(axis='y', linestyle='--', alpha=0.5)
ax1.tick_params(axis='both', which='major', labelsize=10.5)

balanced_counts = [10000, 10000, 10000]
bars2 = ax2.bar(classes, balanced_counts, color=train_colors, width=0.55, edgecolor='#1e293b', linewidth=1.5)
ax2.set_title('Calibrated Balanced Testbed (N=30,000)', fontsize=12, fontweight='bold', pad=12)
ax2.set_ylabel('Number of Samples', fontsize=10.5, fontweight='bold')
ax2.set_ylim(0, 12800)
for bar in bars2:
    yval = bar.get_height()
    pct = (yval / 30000) * 100
    ax2.text(bar.get_x() + bar.get_width()/2, yval + 280, f"{yval:,}\n({pct:.1f}%)", ha='center', va='bottom', fontsize=9.5, fontweight='bold')
ax2.grid(axis='y', linestyle='--', alpha=0.5)
ax2.tick_params(axis='both', which='major', labelsize=10.5)

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig5_class_distribution.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 6: Data Preprocessing Workflow (UPGRADED)
# =============================================================
fig, ax = plt.subplots(figsize=(12, 5.0))
ax.set_xlim(0, 12)
ax.set_ylim(0, 5.0)
ax.axis('off')

bg_canvas = patches.FancyBboxPatch((0.1, 0.1), 11.8, 4.8, boxstyle="round,pad=0.05,rounding_size=0.15",
                                   facecolor="#f8fafc", edgecolor="#cbd5e1", linewidth=1.2)
ax.add_patch(bg_canvas)

steps_6 = [
    {
        "badge": "STEP 1", "badge_bg": "#475569", "title": "Raw Telemetry Ingestion",
        "border": "#475569", "accent": "#f1f5f9",
        "lines": ["• 78 raw interface counters", "• Asynchronous polling audit", "• Kernel netlink / ethtool log", "• Initial pool: 512,460 rows"]
    },
    {
        "badge": "STEP 2", "badge_bg": "#0284c7", "title": "Data Cleaning & Repair",
        "border": "#0284c7", "accent": "#e0f2fe",
        "lines": ["• 4,120 missing fixed (median)", "• 8,340 idle duplicates pruned", "• Outlier rate bounding", "• Zero-variance drops (58 vars)"]
    },
    {
        "badge": "STEP 3", "badge_bg": "#d97706", "title": "Feature Selection",
        "border": "#d97706", "accent": "#fef3c7",
        "lines": ["• Mutual Information scoring", "• Spearman rank correlation", "• Multi-collinearity elimination", "• Top 20 canonical metrics"]
    },
    {
        "badge": "STEP 4", "badge_bg": "#7c3aed", "title": "Data Normalization",
        "border": "#7c3aed", "accent": "#f3e8ff",
        "lines": ["• StandardScaler: z = (x-μ)/σ", "• Zero-leakage protocol:", "  Fit on training fold only", "• Preserved tree scale invariance"]
    },
    {
        "badge": "STEP 5", "badge_bg": "#16a34a", "title": "ML-Ready Matrices",
        "border": "#16a34a", "accent": "#dcfce7",
        "lines": ["• 500,000 clean feature vectors", "• 20 synchronized dimensions", "• Discrete 3-class target:", "  LOW, MEDIUM, HIGH states"]
    }
]

c6_w, c6_h = 2.05, 4.0
start_x6, y6, sp6 = 0.4, 0.5, 0.32

for i, s in enumerate(steps_6):
    x = start_x6 + i * (c6_w + sp6)
    shadow = patches.FancyBboxPatch((x + 0.04, y6 - 0.04), c6_w, c6_h, boxstyle="round,pad=0.03,rounding_size=0.12",
                                    facecolor="#cbd5e1", edgecolor="none", alpha=0.5, zorder=1)
    ax.add_patch(shadow)
    card_box = patches.FancyBboxPatch((x, y6), c6_w, c6_h, boxstyle="round,pad=0.03,rounding_size=0.12",
                                      facecolor="#ffffff", edgecolor=s["border"], linewidth=2.0, zorder=2)
    ax.add_patch(card_box)
    hdr_bar = patches.FancyBboxPatch((x, y6 + c6_h - 1.05), c6_w, 1.05, boxstyle="round,pad=0.02,rounding_size=0.1",
                                     facecolor=s["accent"], edgecolor=s["border"], linewidth=1.2, zorder=3)
    ax.add_patch(hdr_bar)
    bw, bh = 0.85, 0.28
    badge = patches.FancyBboxPatch((x + 0.12, y6 + c6_h - 0.38), bw, bh, boxstyle="round,pad=0.02,rounding_size=0.08",
                                   facecolor=s["badge_bg"], edgecolor="none", zorder=4)
    ax.add_patch(badge)
    ax.text(x + 0.12 + bw/2, y6 + c6_h - 0.38 + bh/2, s["badge"], ha='center', va='center', fontsize=7.8, fontweight='bold', color="#ffffff", zorder=5)
    ax.text(x + 0.12, y6 + c6_h - 0.72, s["title"], ha='left', va='center', fontsize=9.8, fontweight='bold', color="#0f172a", zorder=5)
    yt = y6 + c6_h - 1.35
    for line in s["lines"]:
        is_sub = line.startswith("  ")
        ax.text(x + 0.12, yt, line, ha='left', va='center', fontsize=8.2 if is_sub else 8.8,
                fontweight='normal' if is_sub else 'bold', color="#475569" if is_sub else "#1e293b", zorder=5)
        yt -= 0.52
    if i < len(steps_6) - 1:
        ax.annotate('', xy=(x + c6_w + sp6 - 0.06, y6 + c6_h/2), xytext=(x + c6_w + 0.03, y6 + c6_h/2),
                    arrowprops=dict(facecolor=s["border"], edgecolor=s["border"], width=2.8, headwidth=8, headlength=6), zorder=6)

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig6_preprocessing_workflow.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 7: Training and Testing Dataset Split (Single-Column)
# =============================================================
fig, ax = plt.subplots(figsize=(6.2, 4.4))
sizes = [350000, 75000, 75000]
labels = ['Training Set\n(350,000 - 70%)', 'Validation Set\n(75,000 - 15%)', 'Testing Set\n(75,000 - 15%)']
colors = ['#3b82f6', '#10b981', '#f59e0b']
explode = (0.05, 0.05, 0.05)

wedges, texts, autotexts = ax.pie(sizes, explode=explode, labels=labels, colors=colors, autopct='%1.1f%%',
                                  startangle=140, pctdistance=0.65,
                                  textprops=dict(color="#0f172a", fontsize=9.5, fontweight='bold'),
                                  wedgeprops=dict(edgecolor="#1e293b", linewidth=1.5))
for autotext in autotexts:
    autotext.set_color('white')
    autotext.set_fontsize(10.0)
    autotext.set_weight('bold')

ax.set_title('Hierarchical Dataset Stratification (N = 500,000 Records)', fontsize=11, fontweight='bold', pad=14)
plt.tight_layout()
plt.savefig(f"{fig_dir}/fig7_data_split.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 8: Machine Learning Model Implementation Workflow
# =============================================================
fig, ax = plt.subplots(figsize=(10.5, 4.6))
ax.set_xlim(0, 10.5)
ax.set_ylim(0, 4.6)
ax.axis('off')

inp = patches.FancyBboxPatch((0.4, 1.7), 1.8, 1.4, boxstyle="round,pad=0.1",
                             facecolor="#e2e8f0", edgecolor="#475569", linewidth=2.2)
ax.add_patch(inp)
ax.text(1.3, 2.4, "Prepared Input\n(20 Telemetry\nFeatures)", ha='center', va='center', fontsize=10.0, fontweight='bold', color="#0f172a")

m_boxes = [
    (3.0, 3.2, 2.1, 1.0, "Random Forest\n(300 Trees)", "#fef3c7", "#d97706"),
    (3.0, 1.9, 2.1, 1.0, "XGBoost\n(Gradient Boosted)", "#e0e7ff", "#4338ca"),
    (3.0, 0.6, 2.1, 1.0, "MLP Neural Net\n(64, 32 ReLU)", "#f3e8ff", "#9333ea"),
]

for x, y, w, h, text, bg, border in m_boxes:
    rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                                  facecolor=bg, edgecolor=border, linewidth=1.8)
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, text, ha='center', va='center', fontsize=9.5, fontweight='bold', color="#0f172a")
    ax.annotate('', xy=(x-0.05, y+h/2), xytext=(2.3, 2.4),
                arrowprops=dict(facecolor='#64748b', width=1.5, headwidth=5))

comb = patches.FancyBboxPatch((6.0, 1.2), 2.3, 2.4, boxstyle="round,pad=0.1",
                             facecolor="#ccfbf1", edgecolor="#0d9488", linewidth=2.2)
ax.add_patch(comb)
ax.text(7.15, 3.0, "Hybrid Fusion Engine", ha='center', va='center', fontsize=10.5, fontweight='bold', color="#115e59")
ax.text(7.15, 2.35, "• Linear Late Fusion\n  (70% XGB + 30% MLP)", ha='center', va='center', fontsize=9.0, color="#134e4a", fontweight='bold')
ax.text(7.15, 1.65, "• Soft Dynamic Gating\n  (Confidence θ=0.85)", ha='center', va='center', fontsize=9.0, color="#134e4a", fontweight='bold')

ax.annotate('', xy=(5.9, 2.8), xytext=(5.2, 2.45), arrowprops=dict(facecolor='#4338ca', width=1.5, headwidth=5))
ax.annotate('', xy=(5.9, 2.2), xytext=(5.2, 1.15), arrowprops=dict(facecolor='#9333ea', width=1.5, headwidth=5))

out = patches.FancyBboxPatch((9.0, 1.7), 1.3, 1.4, boxstyle="round,pad=0.1",
                            facecolor="#dcfce7", edgecolor="#16a34a", linewidth=2.2)
ax.add_patch(out)
ax.text(9.65, 2.4, "Proactive\nClass:\nLow/Med/High", ha='center', va='center', fontsize=9.5, fontweight='bold', color="#14532d")
ax.annotate('', xy=(8.9, 2.4), xytext=(8.4, 2.4), arrowprops=dict(facecolor='#059669', width=2.0, headwidth=6))

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig8_model_implementation_workflow.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 9: Performance Comparison of Individual Models
# =============================================================
fig, ax = plt.subplots(figsize=(9, 4.8))

models = ['Random Forest', 'XGBoost', 'MLP Neural Net']
metrics = ['Accuracy', 'Macro Precision', 'Macro Recall', 'Macro F1', 'High Recall']
data = [
    [97.11, 97.12, 97.11, 97.11, 96.89],
    [97.10, 97.16, 97.10, 97.10, 98.12],
    [97.03, 97.08, 97.03, 97.03, 97.99],
]

x = np.arange(len(models))
width = 0.16

colors = ['#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ef4444']

for i in range(len(metrics)):
    vals = [data[m][i] for m in range(len(models))]
    offset = (i - 2) * width
    bars = ax.bar(x + offset, vals, width, label=metrics[i], color=colors[i], edgecolor='#1e293b', linewidth=1.0)
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width()/2, h + 0.1, f"{h:.1f}", ha='center', va='bottom', fontsize=8.5, fontweight='bold', rotation=90)

ax.set_ylabel('Score (%)', fontsize=11, fontweight='bold')
ax.set_title('Performance Comparison of Individual Standalone Models (30,000 Balanced)', fontsize=12, fontweight='bold', pad=12)
ax.set_xticks(x)
ax.set_xticklabels(models, fontsize=10.5, fontweight='bold')
ax.set_ylim(95.0, 99.4)
ax.legend(loc='lower right', fontsize=9.0, framealpha=0.95)
ax.grid(axis='y', linestyle='--', alpha=0.5)
ax.tick_params(axis='both', which='major', labelsize=10)

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig9_individual_models_comparison.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 10: Performance Comparison of Two-Model Combinations
# =============================================================
fig, ax = plt.subplots(figsize=(10, 5.0))

combos = ['RF + XGBoost\n(70/30)', 'RF + MLP\n(50/50)', 'XGB + MLP\n(Linear 70/30)', 'XGB + MLP\n(Gated θ=0.85)']
accs = [97.15, 97.18, 97.14, 97.33]
f1s = [97.15, 97.18, 97.14, 97.33]
high_recs = [97.89, 97.75, 98.13, 97.10]
high_precs = [94.07, 94.39, 93.81, 98.66]

x = np.arange(len(combos))
w = 0.2

b1 = ax.bar(x - 1.5*w, accs, w, label='Accuracy', color='#3b82f6', edgecolor='#1e293b', linewidth=1.0)
b2 = ax.bar(x - 0.5*w, f1s, w, label='Macro F1', color='#10b981', edgecolor='#1e293b', linewidth=1.0)
b3 = ax.bar(x + 0.5*w, high_recs, w, label='HIGH Recall', color='#f59e0b', edgecolor='#1e293b', linewidth=1.0)
b4 = ax.bar(x + 1.5*w, high_precs, w, label='HIGH Precision', color='#8b5cf6', edgecolor='#1e293b', linewidth=1.0)

for barlist in [b1, b2, b3, b4]:
    for b in barlist:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width()/2, h + 0.15, f"{h:.2f}%", ha='center', va='bottom', fontsize=8.2, fontweight='bold', rotation=90)

ax.set_ylabel('Percentage (%)', fontsize=11, fontweight='bold')
ax.set_title('Performance Comparison of Two-Model Combinations & Champion Gated Hybrid', fontsize=12, fontweight='bold', pad=12)
ax.set_xticks(x)
ax.set_xticklabels(combos, fontsize=10.0, fontweight='bold')
ax.set_ylim(92.0, 100.8)
ax.legend(loc='lower left', fontsize=9.2, framealpha=0.95)
ax.grid(axis='y', linestyle='--', alpha=0.5)
ax.tick_params(axis='both', which='major', labelsize=10)

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig10_twomodel_combinations_comparison.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 11: Performance Across Dataset Variations
# =============================================================
fig, ax = plt.subplots(figsize=(10.5, 5.2))

datasets = [
    'Balanced Core\n(N=30,000)',
    'Peak Stress\n(N=75,000)',
    'Westermo TSN\n(N=48,657)',
    'VANET V2X\n(N=195,714)',
    'Wireshark PCAP\n(N=10,739)',
    'IoT Security\n(N=1,000)'
]

rf_scores = [97.11, 96.39, 99.63, 99.30, 92.77, 88.20]
xgb_scores = [97.10, 96.78, 99.83, 97.91, 92.50, 88.60]
mlp_scores = [97.03, 96.70, 99.22, 96.90, 94.47, 91.10]
champion_scores = [97.33, 96.83, 99.64, 98.04, 93.22, 90.20]

x = np.arange(len(datasets))
width = 0.2

b1 = ax.bar(x - 1.5*width, rf_scores, width, label='Random Forest', color='#94a3b8', edgecolor='#1e293b', linewidth=1.0)
b2 = ax.bar(x - 0.5*width, xgb_scores, width, label='XGBoost', color='#38bdf8', edgecolor='#1e293b', linewidth=1.0)
b3 = ax.bar(x + 0.5*width, mlp_scores, width, label='MLP Neural Net', color='#c084fc', edgecolor='#1e293b', linewidth=1.0)
b4 = ax.bar(x + 1.5*width, champion_scores, width, label='Proposed XGB + MLP Gated', color='#10b981', edgecolor='#1e293b', linewidth=1.0)

for barlist in [b1, b2, b3, b4]:
    for b in barlist:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width()/2, h + 0.2, f"{h:.1f}", ha='center', va='bottom', fontsize=7.8, fontweight='bold', rotation=90)

ax.set_ylabel('Accuracy (%)', fontsize=11, fontweight='bold')
ax.set_title('Robustness Across Diverse Real-World Datasets & Operational Scales', fontsize=12, fontweight='bold', pad=12)
ax.set_xticks(x)
ax.set_xticklabels(datasets, fontsize=9.5, fontweight='bold')
ax.set_ylim(85.0, 102.0)
ax.legend(loc='lower left', fontsize=9.2, framealpha=0.95)
ax.grid(axis='y', linestyle='--', alpha=0.5)
ax.tick_params(axis='both', which='major', labelsize=10)

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig11_dataset_variations.png", dpi=300, bbox_inches='tight')
plt.close()

# =============================================================
# FIG 12: Confusion Matrix of the Best-Performing Model
# =============================================================
fig, ax = plt.subplots(figsize=(6.5, 5.5))

cm = np.array([
    [9980,   20,    0],
    [   5, 9348,  647],
    [   0,  187, 9813]
])

classes = ['LOW', 'MEDIUM', 'HIGH']

sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', cbar=True, ax=ax,
            xticklabels=classes, yticklabels=classes,
            annot_kws={'fontsize': 13, 'fontweight': 'bold'},
            linewidths=2.0, linecolor='#1e293b')

ax.set_title('Confusion Matrix: Proposed XGBoost + MLP (N = 30,000)', fontsize=12, fontweight='bold', pad=14)
ax.set_xlabel('Predicted Traffic Condition', fontsize=11, fontweight='bold', labelpad=10)
ax.set_ylabel('Actual Ground Truth Condition', fontsize=11, fontweight='bold', labelpad=10)
ax.tick_params(axis='both', which='major', labelsize=11)

ax.text(2.0, 0.5, "0 High-as-Low\n(100% Fail-Safe)", color='#dc2626', fontsize=10.5, fontweight='bold', ha='center', va='center')

plt.tight_layout()
plt.savefig(f"{fig_dir}/fig12_best_confusion_matrix.png", dpi=300, bbox_inches='tight')
plt.close()

print("All 12 figures successfully generated with enlarged high-contrast typography!")
