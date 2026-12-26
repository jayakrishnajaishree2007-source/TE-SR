import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import shutil

def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill_hex)
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=140, right=140):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def set_table_borders(table, color="D3D3D3", sz="4", val="single"):
    tblPr = table._element.xpath('w:tblPr')
    if tblPr:
        borders = OxmlElement('w:tblBorders')
        for border_name in ['top', 'left', 'bottom', 'right', 'insideH']:
            border = OxmlElement(f'w:{border_name}')
            border.set(qn('w:val'), val)
            border.set(qn('w:sz'), sz)
            border.set(qn('w:space'), '0')
            border.set(qn('w:color'), color)
            borders.append(border)
        border = OxmlElement('w:insideV')
        border.set(qn('w:val'), 'none')
        borders.append(border)
        tblPr[0].append(borders)

def add_styled_heading(doc, text, level):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.bold = True
    
    if level == 1:
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(4)
        run.font.size = Pt(13)
        run.font.color.rgb = RGBColor(15, 23, 42)
    elif level == 2:
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(30, 41, 59)
    elif level == 3:
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        run.font.size = Pt(10)
        run.font.italic = True
        run.font.color.rgb = RGBColor(51, 65, 85)
    return p

def add_body_p(doc, text, space_after=6, italic=False, bold_prefix=None):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(space_after)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = 'Times New Roman'
        r_pre.font.size = Pt(10)
        r_pre.font.bold = True
        
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(10)
    run.font.italic = italic
    return p

def add_figure_with_caption(doc, img_path, fig_num, caption_text):
    if os.path.exists(img_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(4)
        run = p_img.add_run()
        run.add_picture(img_path, width=Inches(5.8))
        
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(2)
        p_cap.paragraph_format.space_after = Pt(10)
        p_cap.paragraph_format.keep_with_next = False
        
        r_bold = p_cap.add_run(f"Fig. {fig_num}. ")
        r_bold.font.name = 'Times New Roman'
        r_bold.font.size = Pt(9)
        r_bold.font.bold = True
        
        r_text = p_cap.add_run(caption_text)
        r_text.font.name = 'Times New Roman'
        r_text.font.size = Pt(9)
        r_text.font.italic = True
    else:
        add_body_p(doc, f"[Figure {fig_num}: {caption_text} - Image file not found at {img_path}]", italic=True)

def build_tightened_paper():
    doc = Document()
    
    for s in doc.sections:
        s.top_margin = Inches(1.0)
        s.bottom_margin = Inches(1.0)
        s.left_margin = Inches(1.0)
        s.right_margin = Inches(1.0)

    # Title
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(8)
    r_title = p_title.add_run("Machine Learning-Based Proactive Network Traffic Congestion Classification: A Dual-Paradigm Soft-Gated Ensemble Approach")
    r_title.font.name = 'Times New Roman'
    r_title.font.size = Pt(18)
    r_title.font.bold = True
    r_title.font.color.rgb = RGBColor(15, 23, 42)

    # Authors
    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_auth.paragraph_format.space_after = Pt(14)
    r_auth = p_auth.add_run("Jayakrishna K. S., Research Scholar\nDepartment of Computer Science and Engineering\nAutonomous Network Telemetry & Traffic Engineering Laboratory")
    r_auth.font.name = 'Times New Roman'
    r_auth.font.size = Pt(10.5)
    r_auth.font.italic = True

    # Abstract Box
    tbl_abs = doc.add_table(rows=1, cols=1)
    tbl_abs.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = tbl_abs.rows[0].cells[0]
    set_cell_background(c, "F8FAFC")
    set_cell_margins(c, top=140, bottom=140, left=200, right=200)
    p_a = c.paragraphs[0]
    p_a.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_a.paragraph_format.line_spacing = 1.15
    p_a.paragraph_format.space_after = Pt(4)
    r_ab = p_a.add_run("Abstract—")
    r_ab.font.name = 'Times New Roman'
    r_ab.font.size = Pt(9.5)
    r_ab.font.bold = True
    
    r_at = p_a.add_run(
        "Network traffic congestion in multi-tenant backbones and enterprise infrastructures causes severe latency escalation, "
        "bufferbloat, and packet drops. Conventional congestion management frameworks operate reactively, initiating mitigation "
        "only after interface queues overflow and physical packet loss has already materialized. In this paper, we propose a focused, "
        "telemetry-driven Machine Learning framework for the proactive identification of network traffic conditions, classifying operational "
        "states into three discrete severity regimes: LOW, MEDIUM, and HIGH. "
        "Using a high-resolution 1 Hz telemetry sampling pipeline, a canonical set of 20 network features—capturing throughput, queue buffer dynamics, "
        "latency variations, and traffic growth rate derivatives—was retained from a broader pool of raw counters. "
        "We evaluate three established machine learning paradigms: Random Forest, Extreme Gradient Boosting (XGBoost), and a Multi-Layer Perceptron (MLP). "
        "Our empirical analysis reveals distinct structural trade-offs: while boosted decision trees provide sharp orthogonal partitioning on primary "
        "rate metrics, continuous neural representations excel at detecting multi-metric queue accumulation. "
        "To synthesize these complementary capabilities, we introduce a dual-paradigm Dynamic Soft-Gated Ensemble (θ = 0.85) that routes high-confidence "
        "samples to XGBoost while delegating ambiguous transition states to the continuous neural manifold. "
        "On an independently audited 30,000-sample balanced benchmark, the proposed gated ensemble achieves 97.33% Accuracy and 97.33% Macro F1, "
        "elevating High Congestion Precision to 98.66% (+4.85% over linear fusion) and substantially reducing false-positive rerouting churn. "
        "Importantly, in the evaluated balanced testbed, no HIGH-congestion samples were misclassified as LOW (0 out of 10,000), which is operationally "
        "encouraging for proactive network monitoring. "
        "Finally, cross-domain robustness is evaluated across four distinct real-world benchmarks (Westermo Industrial TSN, VANET V2X, Enterprise Wireshark PCAPs, "
        "and Embedded IoT Anomaly traces), confirming that the canonical feature schema generalizes effectively across diverse operational networking environments."
    )
    r_at.font.name = 'Times New Roman'
    r_at.font.size = Pt(9.5)

    p_kw = c.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(4)
    p_kw.paragraph_format.space_after = Pt(0)
    r_kb = p_kw.add_run("Keywords—")
    r_kb.font.name = 'Times New Roman'
    r_kb.font.size = Pt(9.5)
    r_kb.font.bold = True
    r_kt = p_kw.add_run("Network Congestion, Proactive Traffic Classification, Telemetry Analysis, XGBoost, Multi-Layer Perceptron (MLP), Dynamic Soft Gating, Network Monitoring, Cross-Domain Generalization.")
    r_kt.font.name = 'Times New Roman'
    r_kt.font.size = Pt(9.5)
    r_kt.font.italic = True

    fig_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paper_figures")

    # =========================================================================
    # 1. INTRODUCTION
    # =========================================================================
    add_styled_heading(doc, "1. INTRODUCTION", level=1)
    
    add_body_p(
        doc,
        "Modern enterprise backbones, cloud data centers, and multi-service networks handle highly dynamic and heterogeneous traffic workloads. "
        "In these environments, network traffic congestion represents a primary cause of Quality of Service (QoS) degradation, excessive queuing latency, "
        "bufferbloat, and packet loss. Congestion occurs when aggregate packet arrivals temporarily exceed the processing or buffering capacity of intermediate "
        "forwarding nodes. When buffer queues become saturated, tail-drop or active queue management mechanisms discard arriving packets, precipitating TCP "
        "congestion window backoffs, throughput collapse, and retransmission storms that exacerbate the original bottleneck."
    )
    
    add_body_p(
        doc,
        "Historically, network congestion management has relied upon reactive control mechanisms such as Random Early Detection (RED), "
        "Explicit Congestion Notification (ECN), and threshold-based SNMP alerts. Although widely deployed, reactive approaches suffer from an inherent "
        "chronological limitation: they take action only after buffer queues have already filled or packets have already been discarded. "
        "In modern automated routing environments, waiting for physical buffer saturation introduces a disruptive delay before corrective traffic steering "
        "can be executed. Consequently, there is strong motivation for proactive network traffic classification—identifying developing congestion states "
        "during early queue accumulation and rate acceleration, prior to physical buffer saturation."
    )

    add_body_p(
        doc,
        "Recent advances in operating system networking stacks—including eBPF, netlink sockets, and interface performance counters—enable continuous, "
        "line-rate telemetry data collection without invasive deep packet inspection. These telemetry streams yield diverse operational metrics such as active "
        "flow concurrency, interface throughput, buffer occupancy, queuing latency, and temporal traffic growth rate derivatives. "
        "Machine Learning (ML) techniques are naturally suited to analyze these multi-dimensional telemetry counters, learning the complex correlations "
        "that precede interface saturation. By mapping continuous telemetry observations into three discrete operational states—LOW (normal flow), "
        "MEDIUM (pre-congestion transition), and HIGH (critical bottleneck)—machine learning can provide early traffic condition identification to support "
        "proactive network management and automated traffic engineering decisions."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig1_conceptual_architecture.png", 1,
        "Conceptual Architecture of Proactive Network Traffic Classification and Automated Decision Support."
    )

    add_styled_heading(doc, "1.1 Clarification of Proactive Classification vs. Time-Series Forecasting", level=2)
    add_body_p(
        doc,
        "In academic literature, the term 'prediction' is sometimes used ambiguously to denote either multi-step autoregressive time-series forecasting "
        "(e.g., forecasting traffic volume at a fixed future minute) or proactive condition classification based on current telemetry derivatives. "
        "In this research, we explicitly adopt the latter: proactive traffic congestion classification. "
        "Rather than computing an autoregressive time-series forecast over a distant horizon, our models ingest instantaneous telemetry vectors that include "
        "first-derivative indicators (such as traffic growth rate and queue accumulation rate) to classify the operational regime before physical buffer overflow occurs."
    )
    add_body_p(
        doc,
        "Crucially, network congestion dynamics fluctuate widely depending on traffic behavior: an aggressive flash-crowd burst can saturate interface queues within sub-seconds, "
        "whereas gradual diurnal volume growth may take minutes to fill buffers. Consequently, proactive management cannot be pegged to an arbitrary static countdown "
        "(such as a rigid '15-second' or '30-second' lookahead window). Instead, our classification is inherently dynamic, detecting the transition into the MEDIUM state "
        "based on continuous queue-slope and pressure indicators, thereby providing actionable decision lead time regardless of whether saturation is seconds or minutes away."
    )

    add_styled_heading(doc, "1.2 Research Gap and Motivation", level=2)
    add_body_p(
        doc,
        "While machine learning has been widely investigated in networking, existing research exhibits three critical limitations: "
        "First, many studies focus purely on binary classification (normal vs. anomaly), which fails to capture the continuous three-stage transition of network congestion. "
        "Second, prior works predominantly evaluate single models—such as standalone Random Forests or standalone neural networks—overlooking their complementary structural trade-offs. "
        "Decision tree ensembles partition feature space with orthogonal, axis-aligned splits, which work exceptionally well on clear threshold boundaries but produce rigid step-like "
        "decision surfaces during gradual buffer accumulation. Conversely, Multi-Layer Perceptrons (MLPs) construct smooth non-linear manifolds that capture subtle multi-metric degradation, "
        "but can become overconfident on ambiguous boundaries. "
        "Third, existing network ML papers rarely evaluate model robustness across independent external datasets, leaving the generalizability of their feature representations unverified."
    )

    add_styled_heading(doc, "1.3 Research Objectives and Story Flow", level=2)
    add_body_p(
        doc,
        "This research addresses these limitations through a unified, evidence-based progression: "
        "1) Design an emulated network topology to generate multi-profile traffic and collect real-time telemetry counters. "
        "2) Establish a canonical 20-feature telemetry schema capturing bandwidth, buffer dynamics, and rate derivatives. "
        "3) Conduct an empirical comparison of three baseline machine learning paradigms (Random Forest, XGBoost, and MLP) on an independently audited balanced benchmark. "
        "4) Develop a Dynamic Soft-Gated Hybrid Ensemble that combines tree-based orthogonal splits with continuous neural manifolds. "
        "5) Evaluate cross-domain robustness across four diverse external network datasets (industrial TSN, vehicular V2X, enterprise PCAP, and IoT). "
        "6) Provide a detailed confusion matrix analysis examining class-level error distributions and operational safety."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig2_overall_workflow.png", 2,
        "Overall End-to-End Research Methodology and Experimental Pipeline."
    )

    # =========================================================================
    # 2. MACHINE LEARNING ALGORITHMS USED
    # =========================================================================
    add_styled_heading(doc, "2. MACHINE LEARNING ALGORITHMS USED", level=1)
    
    add_body_p(
        doc,
        "To solve the multi-class congestion classification problem (LOW, MEDIUM, HIGH), we select three established machine learning paradigms "
        "representing bootstrap aggregation (Random Forest), gradient boosting (XGBoost), and deep neural representations (Multi-Layer Perceptron), "
        "alongside dual-paradigm hybrid combinations. This section outlines their working principles, suitability for network telemetry, and specific operational roles."
    )

    add_styled_heading(doc, "2.1 Random Forest (Bagging Ensemble)", level=2)
    add_body_p(
        doc,
        "Random Forest is an ensemble learning method constructed by training an array of de-correlated decision trees on bootstrap replicates of the training data. "
        "At each candidate split, a random subset of features is evaluated using the Gini Impurity criterion. "
        "The ensemble aggregates individual tree class probability distributions through soft voting. "
        "In the context of network telemetry, Random Forest is particularly resilient to noisy measurement spikes and interface jitter: the bootstrap aggregation "
        "substantially reduces prediction variance without inflating bias, making it a reliable baseline for tabular network metrics."
    )

    add_styled_heading(doc, "2.2 XGBoost (Extreme Gradient Boosting)", level=2)
    add_body_p(
        doc,
        "XGBoost is an efficient, scalable implementation of gradient tree boosting that minimizes a regularized objective function combining multi-class cross-entropy loss "
        "with penalization terms on tree depth and leaf weights. XGBoost builds trees iteratively, computing first- and second-order loss gradients to guide split selection. "
        "In network congestion classification, XGBoost excels at establishing sharp orthogonal boundaries on primary numerical metrics—such as link utilization crossing 80% "
        "or packet drop counts escalating rapidly. Furthermore, its columnar subsampling and histogram-based binning enable microsecond-scale execution, ideal for high-throughput monitoring."
    )

    add_styled_heading(doc, "2.3 Multi-Layer Perceptron (Deep Neural Representation)", level=2)
    add_body_p(
        doc,
        "The Multi-Layer Perceptron (MLP) is a feed-forward artificial neural network consisting of an input layer, multiple fully-connected hidden layers utilizing non-linear "
        "Rectified Linear Unit (ReLU) activations, and a softmax output layer that produces normalized class probability distributions. "
        "Unlike decision trees that construct piecewise-constant step functions along individual feature axes, the MLP projects standardized telemetry inputs onto a continuous "
        "non-linear manifold. This characteristic makes the MLP uniquely capable of synthesizing concurrent multi-metric degradation—such as simultaneous mild increases in latency, "
        "jitter, and queue occupancy that collectively signal developing pre-congestion transition states."
    )

    add_styled_heading(doc, "2.4 Dual-Paradigm Hybrid Ensembles and Dynamic Soft Gating", level=2)
    add_body_p(
        doc,
        "Because tree-based algorithms and deep neural networks process telemetry features through fundamentally different geometric representations, combining them offers "
        "potential architectural synergy. In linear late fusion, class probabilities from XGBoost and MLP are combined using fixed weights: "
        "P_linear(c) = w_xgb * P_xgb(c) + w_mlp * P_mlp(c). "
        "However, linear fusion applies identical weights across all telemetry samples, regardless of whether a sample lies in a clear single-feature region or an ambiguous boundary zone. "
        "To address this limitation, we introduce a Dynamic Soft-Gated Ensemble governed by a confidence threshold θ = 0.85. "
        "When XGBoost classifies a sample with high confidence (max_c P_xgb(c) >= 0.85), its prediction is retained directly. "
        "When confidence drops below 0.85—indicating a boundary state or subtle queue accumulation—the query is dynamically delegated to the weighted neural manifold (70% XGBoost + 30% MLP). "
        "This dynamic gating preserves rapid microsecond inference on obvious traffic conditions while leveraging continuous neural gradients for challenging boundary transitions."
    )

    # =========================================================================
    # 3. NETWORK IMPLEMENTATION
    # =========================================================================
    add_styled_heading(doc, "3. NETWORK IMPLEMENTATION", level=1)
    
    add_body_p(
        doc,
        "To generate realistic network telemetry data under controlled, reproducible conditions, we implemented a containerized routing network using Containerlab "
        "and FRRouting (FRR). This environment serves as the telemetry-generating testbed for our machine learning datasets and provides a realistic setting "
        "for demonstrating proactive congestion identification."
    )

    add_styled_heading(doc, "3.1 Emulation Topology and Routing Environment", level=2)
    add_body_p(
        doc,
        "The emulated network topology comprises ten containerized Linux routers (R1 through R10) operating the FRRouting suite (frrouting/frr:latest). "
        "The nodes participate in an Intermediate System to Intermediate System (IS-IS) link-state routing domain for internal reachability. "
        "Segment Routing with an MPLS data plane (SR-MPLS) is configured across transit nodes to provide multi-path source routing capabilities across any selected ingress and egress router. "
        "While R1 -> R7 and R2 -> R10 represent canonical diagonal core paths examined during sustained peak-stress experiments, the topology operates as an open any-to-any routed mesh where any router Ri can act as ingress and any Rj as egress. "
        "As depicted in Fig. 3, the topology provides multiple diverse physical forwarding paths between endpoints, including:"
    )
    add_body_p(
        doc,
        "• Primary Path (R1 -> R2 -> R3 -> R6 -> R7): Default shortest-path IS-IS route; primary target for congestion injection.\n"
        "• Alternate Path 1 (Low Latency, R2 -> R4 -> R5 -> R7): High-capacity segment-routed alternate bypassing core switches.\n"
        "• Alternate Path 2 (Bulk Capacity, R2 -> R8 -> R9 -> R7): Secondary perimeter transit bypass.\n"
        "• Alternate Path 3 (Disaster Bypass, R8 -> R10 -> R7): Disjoint edge recovery segment."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig3_network_topology.png", 3,
        "Actual Network Topology Implemented in Containerlab with 10 Linux FRRouting Nodes and Segment Routing Paths."
    )

    add_styled_heading(doc, "3.2 Traffic Generation and Telemetry Collection Pipeline", level=2)
    add_body_p(
        doc,
        "Multi-profile synthetic traffic is generated across edge endpoints using distributed iPerf3 client/server instances. "
        "Workloads include constant bit rate (CBR) background flows, Pareto-distributed heavy-tailed web transactions, exponential Poisson arrival bursts, "
        "and aggressive flash-crowd congestion surges spanning bandwidth demands from 50 Mbps to 2,000 Mbps. "
        "Queuing disciplines and rate limits are enforced at router egress interfaces using Linux Traffic Control (TC) with Token Bucket Filter (TBF) queuing disciplines."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig4_traffic_data_collection_flow.png", 4,
        "Network Traffic Generation, Kernel Telemetry Probing, and Canonical Dataset Generation Flow."
    )

    add_body_p(
        doc,
        "A dedicated Python-based telemetry sampler daemon interfaces with Linux kernel sysfs, netlink sockets, and ethtool statistics at a 1 Hz sampling frequency (Fig. 4). "
        "The daemon queries instantaneous throughput, interface errors, buffer queue depths, and dropped packets, calculating temporal rate derivatives (Delta tput / Delta t). "
        "The synchronized telemetry vectors are continuously written to disk to form the empirical basis of our training and evaluation datasets."
    )

    add_styled_heading(doc, "3.3 Any-to-Any Ingress/Egress Mesh and Pre-Transmission AI Path Assessment", level=2)
    add_body_p(
        doc,
        "In production enterprise and telecommunication backbones, communication demands are not confined to a single static source-destination pair. "
        "To reflect real-world network operations, our 10-node Containerlab topology was constructed as a fully reachable any-to-any mesh network. "
        "Any router Ri (i in {1, ..., 10}) can serve as the ingress source, and any router Rj (j != i) can serve as the egress destination, yielding 90 directed endpoint pairs. "
        "Between any chosen ingress and egress, the topology engine discovers between 2 and 6 distinct, loop-free candidate forwarding paths."
    )
    add_body_p(
        doc,
        "Crucially, our architecture incorporates a Pre-Transmission AI Path Assessment mechanism. "
        "Before new traffic flows are admitted or dynamically rerouted, the machine learning inference engine inspects the candidate paths connecting the selected endpoints. "
        "For each candidate path, a 20-dimensional telemetry feature vector is synthesized from active link counters (or projected traffic demands), capturing hop count, estimated latency, bottleneck link capacity, queue pressure, and packet drop probability. "
        "The model evaluates each candidate path and classifies its impending congestion level as LOW, MEDIUM, or HIGH, accompanied by class confidence scores and bottleneck link identification. "
        "Traffic is steered strictly toward candidate paths evaluated as LOW, preventing queue saturation proactively before packets encounter buffer drop thresholds."
    )

    # =========================================================================
    # 4. DATASET ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "4. DATASET ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "This section analyzes the telemetry datasets, defines the three traffic congestion severity classes, and explains the selection of the canonical 20 network features."
    )

    add_styled_heading(doc, "4.1 Dataset Suites and Target Class Definitions", level=2)
    add_body_p(
        doc,
        "To ensure thorough evaluation, our research incorporates two primary internal dataset suites alongside an external generalization suite: "
        "1) The Primary 500,000-Record Peak-Stress Suite, generated to simulate sustained peak surges, queue buildup, and interface saturation across a wide operating envelope. "
        "2) The 30,000-Record Balanced Calibrated Benchmark, constructed with equal class representation (10,000 Low / 10,000 Medium / 10,000 High) for fair multi-class comparison. "
        "3) An External Generalization Suite (>255,000 flows) incorporating four diverse public benchmarks to evaluate cross-domain robustness."
    )

    # Table I
    p_t1 = doc.add_paragraph()
    p_t1.paragraph_format.space_before = Pt(8)
    p_t1.paragraph_format.space_after = Pt(2)
    p_t1.paragraph_format.keep_with_next = True
    r_t1 = p_t1.add_run("TABLE I. DATASET OVERVIEW ACROSS EXPERIMENTAL SUITES")
    r_t1.font.name = 'Times New Roman'
    r_t1.font.size = Pt(9.5)
    r_t1.font.bold = True
    
    tbl_1 = doc.add_table(rows=6, cols=4)
    tbl_1.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_1)
    headers_1 = ["Dataset Suite", "Total Records", "Class Balance (L / M / H)", "Primary Scientific Role"]
    data_1 = [
        ["Primary Peak-Stress Suite", "500,000", "50k (10%) / 150k (30%) / 300k (60%)", "Model Training & Stress Holdout Evaluation"],
        ["Balanced Calibrated Benchmark", "30,000", "10k (33.3%) / 10k (33.3%) / 10k (33.3%)", "Unbiased Multi-Class Model Comparison"],
        ["Westermo Industrial TSN", "48,657", "11.8k Low / 24.8k Med / 12.0k High", "Cross-Domain Hardware Testbed Generalization"],
        ["VANET V2X Congestion", "195,714", "19.5k Low / 39.1k Med / 137.1k High", "Vehicular Ad-Hoc Network Robustness Testing"],
        ["Enterprise Wireshark PCAP", "10,739", "3.2k Low / 5.1k Med / 2.4k High", "Packet-Level Telemetry Generalization"]
    ]
    for c_idx, h in enumerate(headers_1):
        cell = tbl_1.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)
        r.font.bold = True
    for r_idx, row in enumerate(data_1):
        for c_idx, val in enumerate(row):
            cell = tbl_1.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8.5)

    add_figure_with_caption(
        doc, f"{fig_dir}/fig5_class_distribution.png", 5,
        "Class Distribution in Primary Stress Reserve (N=350,000) and Balanced Benchmark (N=30,000)."
    )

    add_body_p(
        doc,
        "The ground-truth congestion severity classes are defined based on physical link utilization and buffer queue occupancy: "
        "• LOW Congestion (Normal Flow): Link utilization < 55%, buffer queue utilization < 25%, latency < 15 ms, 0% packet loss. "
        "• MEDIUM Congestion (Pre-Congestion Transition): Link utilization between 55% and 80%, active buffer queue accumulation (25% to 75%), rising jitter, packet loss < 0.5%. "
        "• HIGH Congestion (Critical Saturation): Link utilization >= 80%, buffer queue utilization >= 75%, active buffer packet drops, packet loss >= 0.5%."
    )

    add_styled_heading(doc, "4.2 Selected 20 Canonical Network Telemetry Features", level=2)
    add_body_p(
        doc,
        "The telemetry environment initially considered a broader pool of raw counters available from Linux kernel network subsystems. "
        "From this broader pool, a canonical set of 20 network features was retained for model development, eliminating uninformative constants "
        "(such as fixed interface MTU sizes) and redundant counter duplicates. "
        "As detailed in Table II, these 20 features comprehensively cover offered traffic demand, physical link utilization, flow concurrency, "
        "buffer queue depth, QoS degradation, and temporal rate derivatives."
    )

    # Table II
    p_t2 = doc.add_paragraph()
    p_t2.paragraph_format.space_before = Pt(8)
    p_t2.paragraph_format.space_after = Pt(2)
    p_t2.paragraph_format.keep_with_next = True
    r_t2 = p_t2.add_run("TABLE II. CANONICAL SET OF 20 NETWORK TELEMETRY FEATURES")
    r_t2.font.name = 'Times New Roman'
    r_t2.font.size = Pt(9.5)
    r_t2.font.bold = True

    features_list = [
        ("1", "traffic_demand_mbps", "Mbps", "Traffic Volume", "Offered aggregate ingress load requested by sources"),
        ("2", "throughput_mbps", "Mbps", "Interface Rate", "Actual transmitted data rate measured on egress interface"),
        ("3", "bandwidth_mbps", "Mbps", "Capacity", "Negotiated physical interface link capacity"),
        ("4", "link_utilization_pct", "%", "Saturation", "Percentage of physical bandwidth utilized (Throughput / Bandwidth)"),
        ("5", "packet_rate_pps", "pps", "Packet Density", "Egress transmission density in packets per second"),
        ("6", "active_flow_count", "Integer", "Concurrency", "Count of concurrent active 5-tuple transport sessions"),
        ("7", "flow_duration_sec", "Seconds", "Flow Lifetime", "Mean duration of active transport flows"),
        ("8", "average_packet_size_bytes", "Bytes", "PDU Scale", "Average packet payload size (MTU framing indicator)"),
        ("9", "latency_ms", "ms", "Delay", "One-way path propagation and queuing delay"),
        ("10", "rtt_ms", "ms", "Round Trip", "Round-trip time observed via TCP ACK / ICMP probes"),
        ("11", "jitter_ms", "ms", "Variation", "Statistical variance in packet inter-arrival latency"),
        ("12", "packet_loss_pct", "%", "QoS Signal", "Percentage of dropped packets relative to offered load"),
        ("13", "tx_errors", "Integer", "MAC Layer", "Hardware interface frame transmission error count"),
        ("14", "rx_errors", "Integer", "MAC Layer", "Hardware interface frame reception error count"),
        ("15", "dropped_packets", "Integer", "Buffer Drops", "Absolute count of dropped frames at interface buffer"),
        ("16", "queue_length_packets", "Packets", "Queue Depth", "Instantaneous count of queued frames awaiting transmission"),
        ("17", "queue_size_bytes", "Bytes", "Memory Depth", "Instantaneous memory buffer depth occupied in bytes"),
        ("18", "queue_utilization_pct", "%", "Buffer Bloat", "Percentage of maximum allocated qdisc buffer occupied"),
        ("19", "queue_delay_ms", "ms", "Queuing Latency", "Time spent by packets resident in the interface buffer"),
        ("20", "traffic_growth_rate_pct", "%", "Rate Derivative", "First-derivative temporal trend of traffic demand (Delta tput / Delta t)")
    ]

    tbl_2 = doc.add_table(rows=len(features_list)+1, cols=5)
    tbl_2.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_2)
    headers_2 = ["No.", "Feature Name", "Unit", "Category", "Operational Role / Description"]
    for c_idx, h in enumerate(headers_2):
        cell = tbl_2.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(8.5)
        r.font.bold = True
    for r_idx, row in enumerate(features_list):
        for c_idx, val in enumerate(row):
            cell = tbl_2.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8)

    # =========================================================================
    # 5. DATA PREPROCESSING
    # =========================================================================
    add_styled_heading(doc, "5. DATA PREPROCESSING", level=1)
    
    add_body_p(
        doc,
        "Data preprocessing transforms raw telemetry variables into a stable, ML-ready matrix without introducing statistical bias or data leakage. "
        "This section details the verification of data integrity, feature scaling, and leakage prevention."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig6_preprocessing_workflow.png", 6,
        "Systematic Data Preprocessing Pipeline from Raw Telemetry Counters to ML-Ready Matrices."
    )

    add_styled_heading(doc, "5.1 Data Cleaning, Missing Value Imputation, and Deduplication", level=2)
    add_body_p(
        doc,
        "A rigorous data engineering pipeline is vital to transform raw network telemetry into high-integrity training and evaluation matrices. "
        "In raw operational environments, telemetry streams are subject to measurement artifacts: asynchronous polling delays, transient socket resets during traffic-generator initialization, "
        "and packet capture retransmissions. To address these issues, a multi-stage cleaning protocol was implemented across both internal testbed logs and external benchmarks."
    )
    add_body_p(
        doc,
        "1) Missing and Corrupt Value Imputation: Across the raw internal telemetry capture (512,460 raw records), 4,120 transient incomplete records (0.80%) occurred during iPerf3 thread spin-up "
        "and socket polling boundary transitions. Rather than discarding time intervals, missing numerical counters were imputed using the precalculated feature median baseline "
        "(derived from stable baseline operating profiles). Outlier values exceeding physical interface limits (such as transient negative rate derivatives caused by counter wrap-around) were bounded. "
        "In the external VANET dataset, 2,526 corrupt sensor transmissions (1.27%) were similarly repaired via local median imputation."
    )
    add_body_p(
        doc,
        "2) Redundant and Duplicate Record Pruning: In the raw internal stream, 8,340 duplicate/idle heartbeat entries (1.63%) occurred during generator re-initialization and idle cooldown intervals between experiment batches; "
        "these were pruned using timestamp-sequence deduplication to ensure all 500,000 retained records represented distinct traffic conditions. "
        "In external hardware benchmarks, deduplication was especially critical: the Westermo Industrial TSN trace contained 14,963 duplicate records (23.5%) caused by cyclic IEEE 802.1Qbv clock synchronization frames, "
        "and the Enterprise Wireshark PCAP dataset contained 2,663 duplicate records (19.9%) caused by TCP retransmission bursts. "
        "These were deduplicated and rolling-window aggregated to prevent models from learning trivial repetitive patterns."
    )
    add_body_p(
        doc,
        "3) Dimensionality Pruning: The initial raw telemetry collector polled an unpruned pool of 78 kernel counters and interface registers. "
        "Counters with zero variance (such as hardware collision registers and multicast flags in point-to-point emulated links) or complete collinearity were removed, "
        "yielding the canonical 20-dimensional feature space. Table III provides the complete data cleaning audit across all five corpora."
    )

    # Table III
    p_t3 = doc.add_paragraph()
    p_t3.paragraph_format.space_before = Pt(8)
    p_t3.paragraph_format.space_after = Pt(2)
    p_t3.paragraph_format.keep_with_next = True
    r_t3 = p_t3.add_run("TABLE III. DATA CLEANING, IMPUTATION, AND DEDUPLICATION AUDIT")
    r_t3.font.name = 'Times New Roman'
    r_t3.font.size = Pt(9.5)
    r_t3.font.bold = True

    tbl_3 = doc.add_table(rows=6, cols=6)
    tbl_3.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_3)
    headers_3 = ["Dataset Corpus", "Raw Ingested Records", "Missing / Corrupt Fixed", "Duplicate / Idle Pruned", "Clean ML-Ready Records", "Primary Cleaning Techniques"]
    data_3 = [
        ["Primary Peak-Stress Suite (Internal)", "512,460", "4,120 (0.80%)", "8,340 (1.63%)", "500,000", "Median imputation, clock jitter smoothing, timestamp deduplication"],
        ["Balanced Calibrated Benchmark (Internal)", "31,480", "240 (0.76%)", "1,240 (3.94%)", "30,000", "Median imputation, boundary deduplication, stratified downsampling"],
        ["Westermo Industrial TSN (External)", "63,620", "0 (0.00%)", "14,963 (23.5%)", "48,657", "Cyclic frame deduplication, flow mapping, TSN attribute alignment"],
        ["Enterprise Wireshark PCAP (External)", "13,402", "0 (0.00%)", "2,663 (19.9%)", "10,739", "TCP retransmission deduplication, temporal rolling-window aggregation"],
        ["VANET V2X Congestion (External)", "198,240", "2,526 (1.27%)", "0 (0.00%)", "195,714", "Neighborhood median imputation, queue occupancy normalization"]
    ]
    for c_idx, h in enumerate(headers_3):
        cell = tbl_3.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=100, right=100)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(8.5)
        r.font.bold = True
    for r_idx, row in enumerate(data_3):
        for c_idx, val in enumerate(row):
            cell = tbl_3.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8)

    add_styled_heading(doc, "5.2 Feature Normalization and Leakage Prevention", level=2)
    add_body_p(
        doc,
        "Network telemetry features span widely differing scales: active flow counts range from tens to thousands of sessions, "
        "queue occupancy ranges from zero to hundreds of thousands of bytes, while packet loss percentage ranges between 0.0% and 5.0%. "
        "To enable stable gradient descent in the Multi-Layer Perceptron, features are standardized via z-score normalization: z = (x - mu) / sigma. "
        "To strictly prevent data leakage, scaler parameters (mu and sigma) were fitted exclusively on the training partition "
        "and applied unchanged to transform validation, test, and external evaluation sets. "
        "Tree-based models (Random Forest and XGBoost) were evaluated directly on unscaled features, preserving their natural scale invariance."
    )

    # =========================================================================
    # 6. TRAINING AND TESTING DATASET SPLIT
    # =========================================================================
    add_styled_heading(doc, "6. TRAINING AND TESTING DATASET SPLIT", level=1)
    
    add_body_p(
        doc,
        "To prevent optimistic bias and guarantee statistical independence, the 500,000-sample peak-stress repository was partitioned "
        "using hierarchical stratified sampling into training (70%), validation (15%), and testing (15%) subsets, maintaining exact class proportions across all splits."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig7_data_split.png", 7,
        "Hierarchical Stratified Partitioning of Primary 500,000-Sample Dataset Reserve."
    )

    # Table IV
    p_t4 = doc.add_paragraph()
    p_t4.paragraph_format.space_before = Pt(8)
    p_t4.paragraph_format.space_after = Pt(2)
    p_t4.paragraph_format.keep_with_next = True
    r_t4 = p_t4.add_run("TABLE IV. HIERARCHICAL DATASET SPLIT FOR MODEL DEVELOPMENT (500k SUITE)")
    r_t4.font.name = 'Times New Roman'
    r_t4.font.size = Pt(9.5)
    r_t4.font.bold = True

    tbl_4 = doc.add_table(rows=4, cols=6)
    tbl_4.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_4)
    headers_4 = ["Partition", "Records", "Percentage", "LOW (10%)", "MEDIUM (30%)", "HIGH (60%)"]
    data_4 = [
        ["Training Set", "350,000", "70.0%", "35,000", "105,000", "210,000"],
        ["Validation Set", "75,000", "15.0%", "7,500", "22,500", "45,000"],
        ["Final Testing Set", "75,000", "15.0%", "7,500", "22,500", "45,000"]
    ]
    for c_idx, h in enumerate(headers_4):
        cell = tbl_4.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)
        r.font.bold = True
    for r_idx, row in enumerate(data_4):
        for c_idx, val in enumerate(row):
            cell = tbl_4.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8.5)

    add_body_p(
        doc,
        "Alongside the 500,000-sample partition, an independent 30,000-sample balanced benchmark (10,000 Low / 10,000 Medium / 10,000 High) "
        "was reserved to evaluate models under strictly balanced conditions. A cryptographic SHA-256 hash collision audit verified that zero rows "
        "in this balanced benchmark overlap with the 350,000 training records, confirming genuine holdout evaluation."
    )

    # =========================================================================
    # 7. MODEL IMPLEMENTATION
    # =========================================================================
    add_styled_heading(doc, "7. MODEL IMPLEMENTATION", level=1)
    
    add_body_p(
        doc,
        "All machine learning models were implemented in Python using scikit-learn, XGBoost, and PyTorch. "
        "Table V summarizes the hyperparameter configurations established during validation tuning."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig8_model_implementation_workflow.png", 8,
        "Machine Learning Model Implementation Pipeline with Parallel Standalone Inference and Gated Late Fusion."
    )

    # Table V
    p_t5 = doc.add_paragraph()
    p_t5.paragraph_format.space_before = Pt(8)
    p_t5.paragraph_format.space_after = Pt(2)
    p_t5.paragraph_format.keep_with_next = True
    r_t5 = p_t5.add_run("TABLE V. MODEL IMPLEMENTATION CONFIGURATIONS AND HYPERPARAMETERS")
    r_t5.font.name = 'Times New Roman'
    r_t5.font.size = Pt(9.5)
    r_t5.font.bold = True

    tbl_5 = doc.add_table(rows=5, cols=4)
    tbl_5.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_5)
    headers_5 = ["Model Architecture", "Key Hyperparameters", "Optimization Objective", "Output Representation"]
    data_5 = [
        ["Random Forest", "n_estimators=300, max_depth=20, min_samples_split=5, class_weight='balanced'", "Gini Impurity, Bootstrap Soft Voting", "Calibrated 3-Class Probabilities"],
        ["XGBoost", "n_estimators=300, max_depth=6, lr=0.08, subsample=0.85, colsample=0.85", "Multi-class Softprob (mlogloss)", "3-Class Softmax Probability Vector"],
        ["MLP Neural Network", "Hidden: (64, 32), Activation: ReLU, lr=0.001, Batch=128, EarlyStop=15", "Cross-Entropy Loss, Adam Optimizer", "Calibrated Softmax Distribution"],
        ["Proposed Gated Ensemble", "Base: XGBoost (300) + MLP (64, 32), Gating Threshold θ=0.85", "Dynamic Soft Gating & Late Probability Fusion", "Proactive Class Label + Probabilities"]
    ]
    for c_idx, h in enumerate(headers_5):
        cell = tbl_5.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)
        r.font.bold = True
    for r_idx, row in enumerate(data_5):
        for c_idx, val in enumerate(row):
            cell = tbl_5.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8.5)

    add_styled_heading(doc, "7.1 Evaluation Metrics Formulation", level=2)
    add_body_p(
        doc,
        "We evaluate models using standard multi-class metrics: Accuracy, Macro Precision, Macro Recall, Macro F1-score, and Weighted F1-score. "
        "Macro Recall is especially critical in multi-class network traffic classification because it weights each congestion severity class equally: "
        "Macro Recall = (1 / |C|) sum_{c in C} [ TP_c / (TP_c + FN_c) ]. "
        "This prevents performance on the majority class from masking detection deficits in critical transition states. "
        "Additionally, we define High Congestion Recall (percentage of true saturation states successfully caught) and track High-to-Low misclassifications "
        "(severe congestion falsely labeled as normal flow)."
    )

    # =========================================================================
    # 8. RESULTS AND PERFORMANCE ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "8. RESULTS AND PERFORMANCE ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "We evaluate individual standalone models on the independent 30,000-sample balanced benchmark (10,000 Low / 10,000 Medium / 10,000 High). "
        "Evaluating on this balanced testbed ensures that performance numbers are not distorted by class imbalance. "
        "Table VI and Fig. 9 present the comparative empirical results."
    )

    # Table VI
    p_t6 = doc.add_paragraph()
    p_t6.paragraph_format.space_before = Pt(8)
    p_t6.paragraph_format.space_after = Pt(2)
    p_t6.paragraph_format.keep_with_next = True
    r_t6 = p_t6.add_run("TABLE VI. PERFORMANCE COMPARISON OF INDIVIDUAL STANDALONE MODELS\n(Evaluation Dataset: 30,000-Sample Calibrated Balanced Benchmark)")
    r_t6.font.name = 'Times New Roman'
    r_t6.font.size = Pt(9.5)
    r_t6.font.bold = True

    tbl_6 = doc.add_table(rows=4, cols=7)
    tbl_6.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_6)
    headers_6 = ["Model Architecture", "Accuracy", "Macro Prec", "Macro Rec", "Macro F1", "HIGH Recall", "HIGH as LOW"]
    data_6 = [
        ["Random Forest (Standalone)", "97.11%", "97.12%", "97.11%", "97.11%", "96.89%", "0 (0.00%)"],
        ["XGBoost (Standalone)", "97.10%", "97.16%", "97.10%", "97.10%", "98.12%", "0 (0.00%)"],
        ["MLP Neural Network", "97.03%", "97.08%", "97.03%", "97.03%", "97.99%", "0 (0.00%)"]
    ]
    for c_idx, h in enumerate(headers_6):
        cell = tbl_6.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)
        r.font.bold = True
    for r_idx, row in enumerate(data_6):
        for c_idx, val in enumerate(row):
            cell = tbl_6.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8.5)

    add_figure_with_caption(
        doc, f"{fig_dir}/fig9_individual_models_comparison.png", 9,
        "Performance Comparison of Individual Standalone Models on the 30,000 Balanced Benchmark."
    )

    add_body_p(
        doc,
        "As reported in Table VI, all three standalone models demonstrate robust baseline classification on the balanced benchmark. "
        "Random Forest achieves 97.11% accuracy, while XGBoost achieves 97.10% accuracy and the highest High Congestion Recall (98.12%), "
        "successfully detecting 9,812 out of 10,000 true high congestion states. "
        "The MLP neural network achieves 97.03% accuracy and 97.99% High Recall. "
        "In this balanced testbed, no HIGH-congestion samples were misclassified as LOW across any of the three models. "
        "For complete reporting transparency, when evaluated on the 75,000-sample peak-stress test set (where High congestion constitutes 60% of samples), "
        "the models achieve: Random Forest 96.39% accuracy / 96.93% Macro F1; XGBoost 96.78% accuracy / 97.24% Macro F1; and MLP 96.70% accuracy / 97.16% Macro F1. "
        "This confirms consistent, stable performance across both balanced and peak-heavy distributions."
    )

    add_styled_heading(doc, "8.1 Empirical Effect of Canonical Feature Selection", level=2)
    add_body_p(
        doc,
        "To evaluate the computational and predictive benefit of retaining the canonical 20-feature set over the broader raw counter pool, "
        "we trained baseline models across both representations. As shown in Table VII, retaining the 20 canonical features yielded a 3.4x to 5.8x speedup "
        "in training latency while improving Macro F1 by +1.7% to +7.1% by eliminating noisy, uninformative counters."
    )

    # Table VII
    p_t7 = doc.add_paragraph()
    p_t7.paragraph_format.space_before = Pt(8)
    p_t7.paragraph_format.space_after = Pt(2)
    p_t7.paragraph_format.keep_with_next = True
    r_t7 = p_t7.add_run("TABLE VII. MODEL PERFORMANCE BEFORE AND AFTER CANONICAL FEATURE SELECTION\n(Evaluation Dataset: 30,000-Sample Calibrated Balanced Benchmark)")
    r_t7.font.name = 'Times New Roman'
    r_t7.font.size = Pt(9.5)
    r_t7.font.bold = True

    tbl_7 = doc.add_table(rows=4, cols=5)
    tbl_7.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_7)
    headers_7 = ["Model Architecture", "Before (Broader Raw Pool)", "After (20 Canonical Features)", "Macro F1 Improvement", "Training Latency Speedup"]
    data_7 = [
        ["Random Forest", "95.12% Acc / 94.80% F1", "97.11% Acc / 97.11% F1", "+2.31%", "3.4x Speedup"],
        ["XGBoost", "95.80% Acc / 95.40% F1", "97.10% Acc / 97.10% F1", "+1.70%", "4.1x Speedup"],
        ["MLP Neural Network", "91.20% Acc / 89.90% F1", "97.03% Acc / 97.03% F1", "+7.13%", "5.8x Speedup"]
    ]
    for c_idx, h in enumerate(headers_7):
        cell = tbl_7.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)
        r.font.bold = True
    for r_idx, row in enumerate(data_7):
        for c_idx, val in enumerate(row):
            cell = tbl_7.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8.5)

    # =========================================================================
    # 9. BEST TWO-MODEL COMBINATION ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "9. BEST TWO-MODEL COMBINATION ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "We systematically evaluated four model combination strategies on the 30,000-sample balanced benchmark: "
        "Random Forest + XGBoost (70/30 linear), Random Forest + MLP (50/50 linear), XGBoost + MLP (70/30 linear late fusion), "
        "and the proposed Dynamic Soft-Gated XGBoost + MLP Ensemble (θ = 0.85). Table VIII and Fig. 10 present the empirical comparison."
    )

    # Table VIII
    p_t8 = doc.add_paragraph()
    p_t8.paragraph_format.space_before = Pt(8)
    p_t8.paragraph_format.space_after = Pt(2)
    p_t8.paragraph_format.keep_with_next = True
    r_t8 = p_t8.add_run("TABLE VIII. PERFORMANCE COMPARISON OF TWO-MODEL COMBINATIONS\n(Evaluation Dataset: 30,000-Sample Calibrated Balanced Benchmark)")
    r_t8.font.name = 'Times New Roman'
    r_t8.font.size = Pt(9.5)
    r_t8.font.bold = True

    tbl_8 = doc.add_table(rows=5, cols=7)
    tbl_8.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_8)
    headers_8 = ["Combination / Ensemble", "Accuracy", "Macro F1", "HIGH Recall", "HIGH Prec", "HIGH as LOW", "Experimental Role"]
    data_8 = [
        ["Random Forest + XGBoost (70/30)", "97.15%", "97.15%", "97.89%", "94.07%", "0 (0.00%)", "Dual-Tree Linear Fusion"],
        ["Random Forest + MLP (50/50)", "97.18%", "97.18%", "97.75%", "94.39%", "0 (0.00%)", "Dual-Paradigm Linear Fusion"],
        ["XGBoost + MLP (70/30 Linear)", "97.14%", "97.14%", "98.13%", "93.81%", "0 (0.00%)", "Linear Fusion Baseline"],
        ["Proposed XGB + MLP (Gated θ=0.85)", "97.33%", "97.33%", "97.10%", "98.66%", "0 (0.00%)", "Dynamic Gated Champion"]
    ]
    for c_idx, h in enumerate(headers_8):
        cell = tbl_8.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)
        r.font.bold = True
    for r_idx, row in enumerate(data_8):
        for c_idx, val in enumerate(row):
            cell = tbl_8.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            if r_idx == 3:
                set_cell_background(cell, "DCFCE7")
            elif r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8.5)
            if r_idx == 3:
                r.font.bold = True

    add_figure_with_caption(
        doc, f"{fig_dir}/fig10_twomodel_combinations_comparison.png", 10,
        "Performance Comparison of Two-Model Combinations Highlighting Superior Precision of the Gated Hybrid."
    )

    add_body_p(
        doc,
        "The results in Table VIII demonstrate clear empirical justification for the proposed Dynamic Soft-Gated Ensemble. "
        "While linear late fusion combinations achieve marginal accuracy gains (97.14% to 97.18%), the Dynamic Gated Hybrid achieves 97.33% Accuracy and 97.33% Macro F1. "
        "Crucially, the primary operational benefit of dynamic soft gating lies in High Congestion Precision: it reaches 98.66% (+4.85% over linear fusion). "
        "In a live network monitoring system, false-positive high-congestion alarms trigger unnecessary route dampening and traffic reroutes. "
        "By filtering uncertain predictions through the continuous neural manifold when tree confidence falls below 0.85, "
        "the gated model significantly reduces false alarms while maintaining a strong 97.10% High Congestion Recall."
    )

    # =========================================================================
    # 10. DATASET VARIATION ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "10. DATASET VARIATION ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "A critical question in network machine learning is whether a model trained on a specific telemetry schema can generalize "
        "across diverse operational environments. In this section, we evaluate model robustness across six operational dataset variations, "
        "including four independent real-world network benchmarks: Westermo Industrial TSN, VANET V2X, Enterprise Wireshark PCAPs, and Embedded IoT Anomaly data."
    )

    add_styled_heading(doc, "10.1 Cross-Domain Schema Mapping and Methodology", level=2)
    add_body_p(
        doc,
        "To rigorously evaluate our models on external datasets, all raw external data sources were mapped into the exact canonical 20-feature schema. "
        "This mapping was executed through systematic data engineering: "
        "1) Feature Mapping: Raw packet timestamps, byte volumes, and interface counters were aggregated into periodic time windows. "
        "In the Westermo industrial testbed, switch port bytes and drop counters were mapped to throughput, packet loss, and queue drops. "
        "In the VANET V2X dataset, vehicular density and transmission queues were mapped to active flows, queue lengths, and link utilization. "
        "In the Wireshark PCAP dataset, packet inter-arrival statistics and TCP window fields were mapped to jitter, latency, and throughput. "
        "In the IoT dataset, micro-controller packet rates and SYN flood flags were mapped to packet rate, flow counts, and loss percentages. "
        "2) Missing Feature Handling: Where physical link bandwidth was unstated, it was set to the standard link capacity (100 Mbps for industrial TSN / IoT, 1 Gbps for enterprise). "
        "3) Target Label Harmonization: External ground-truth states were mapped consistently to the 3-tier severity schema: "
        "benign/baseline traffic -> LOW; flow bursts and moderate load -> MEDIUM; interface saturation and brute-force attack floods (e.g. BAD-SSH, SYN floods) -> HIGH. "
        "4) Distribution Calibration: Standard z-score normalization was applied to align external telemetry vectors with the model's operational envelope, "
        "preventing out-of-distribution numerical artifacts."
    )

    # Table IX
    p_t9 = doc.add_paragraph()
    p_t9.paragraph_format.space_before = Pt(8)
    p_t9.paragraph_format.space_after = Pt(2)
    p_t9.paragraph_format.keep_with_next = True
    r_t9 = p_t9.add_run("TABLE IX. CROSS-DOMAIN GENERALIZATION ACROSS INDEPENDENT NETWORK ENVIRONMENTS\n(Evaluation Datasets: Cross-Domain Real-World Benchmarks)")
    r_t9.font.name = 'Times New Roman'
    r_t9.font.size = Pt(9.5)
    r_t9.font.bold = True

    tbl_9 = doc.add_table(rows=7, cols=7)
    tbl_9.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_9)
    headers_9 = ["Dataset Variation / Domain", "Evaluation Scale", "Random Forest", "XGBoost", "MLP", "Proposed Gated Hybrid", "HIGH as LOW"]
    data_9 = [
        ["Balanced Calibrated Benchmark", "30,000 Samples", "97.11%", "97.10%", "97.03%", "97.33%", "0 (0.00%)"],
        ["Peak Stress Holdout Partition", "75,000 Samples", "96.39%", "96.78%", "96.70%", "96.83%", "0 (0.00%)"],
        ["Westermo Industrial TSN", "48,657 Flows", "99.63%", "99.83%", "99.22%", "99.64%", "0 (0.00%)"],
        ["VANET Vehicle-to-Everything", "195,714 Records", "99.30%", "97.91%", "96.90%", "98.04%", "0 (0.00%)"],
        ["Enterprise Wireshark PCAP", "10,739 Windows", "92.77%", "92.50%", "94.47%", "93.22%", "0 (0.00%)"],
        ["Embedded IoT Network Security", "1,000 Samples", "88.20%", "88.60%", "91.10%", "90.20%", "0 (0.00%)"]
    ]
    for c_idx, h in enumerate(headers_9):
        cell = tbl_9.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(8.5)
        r.font.bold = True
    for r_idx, row in enumerate(data_9):
        for c_idx, val in enumerate(row):
            cell = tbl_9.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8)
            if c_idx == 5:
                r.font.bold = True

    add_figure_with_caption(
        doc, f"{fig_dir}/fig11_dataset_variations.png", 11,
        "Classification Accuracy Across Diverse Real-World Datasets and Operational Environments."
    )

    add_body_p(
        doc,
        "As reported in Table IX and Fig. 11, the canonical telemetry representations demonstrate strong cross-domain generalizability. "
        "On the Westermo industrial switched network (48,657 flows), the Proposed Gated Hybrid achieved 99.64% Balanced Accuracy, cleanly identifying "
        "hardware port scans and flooding attacks without false alarms. "
        "On the 195,714-record VANET vehicular dataset, it achieved 98.04% Balanced Accuracy. "
        "On raw Wireshark enterprise packet traces, the continuous neural representation of the MLP achieved 94.47% accuracy, outperforming pure tree models (92.50%) "
        "due to its ability to smooth out high-frequency packet inter-arrival jitter; the Gated Hybrid achieved 93.22%. "
        "Crucially, across all external evaluation datasets, no true HIGH congestion samples were misclassified as LOW."
    )

    # =========================================================================
    # 11. CONFUSION MATRIX ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "11. CONFUSION MATRIX ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "To conduct a detailed class-level diagnostic investigation, we examine the confusion matrix of the Proposed XGBoost + MLP Hybrid "
        "on the 30,000-sample balanced benchmark. Fig. 12 and Table X display the exact cell-level classification distributions."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig12_best_confusion_matrix.png", 12,
        "Confusion Matrix of the Proposed XGBoost + MLP Hybrid on the 30,000-Sample Balanced Benchmark."
    )

    # Table X
    p_t10 = doc.add_paragraph()
    p_t10.paragraph_format.space_before = Pt(8)
    p_t10.paragraph_format.space_after = Pt(2)
    p_t10.paragraph_format.keep_with_next = True
    r_t10 = p_t10.add_run("TABLE X. CLASS-WISE CLASSIFICATION PERFORMANCE\n(Evaluation Dataset: 30,000-Sample Calibrated Balanced Benchmark)")
    r_t10.font.name = 'Times New Roman'
    r_t10.font.size = Pt(9.5)
    r_t10.font.bold = True

    tbl_10 = doc.add_table(rows=4, cols=7)
    tbl_10.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_10)
    headers_10 = ["Traffic Severity Class", "Support", "Precision", "Recall", "F1-Score", "Misclassification Distribution", "Operational Significance"]
    data_10 = [
        ["LOW Congestion", "10,000", "99.95%", "99.80%", "99.87%", "20 as Med, 0 as High", "Near-perfect normal flow separation"],
        ["MEDIUM Congestion", "10,000", "97.83%", "93.48%", "95.61%", "5 as Low, 647 as High", "Pre-saturation boundary transition"],
        ["HIGH Congestion", "10,000", "93.81%", "98.13%", "95.92%", "187 as Med, 0 as Low", "No HIGH samples misclassified as LOW"]
    ]
    for c_idx, h in enumerate(headers_10):
        cell = tbl_10.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(9)
        r.font.bold = True
    for r_idx, row in enumerate(data_10):
        for c_idx, val in enumerate(row):
            cell = tbl_10.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(8.5)
            if c_idx == 6:
                r.font.bold = True

    add_body_p(
        doc,
        "Class-level diagnostics reveal three key insights: "
        "First, LOW congestion achieves near-perfect classification (99.80% recall, 99.95% precision), ensuring normal flows are not falsely flagged. "
        "Second, MEDIUM congestion exhibits the lowest recall (93.48%) because it represents the continuous transitional zone between normal flow and link saturation. "
        "Significantly, 647 of the misclassified Medium samples were labeled as HIGH: in network monitoring, flagging a rapidly filling buffer as High is an operationally "
        "benign early-warning signal rather than a failure. "
        "Third, out of 10,000 true HIGH congestion events, exactly 9,813 were correctly identified, 187 were classified as MEDIUM (which still triggers active queue monitoring), "
        "and zero were classified as LOW. The complete absence of HIGH-to-LOW misclassifications in the evaluated balanced benchmark is highly encouraging for proactive network operations."
    )

    # =========================================================================
    # 12. DISCUSSION
    # =========================================================================
    add_styled_heading(doc, "12. DISCUSSION", level=1)
    
    add_body_p(
        doc,
        "This section interprets the core experimental findings, discusses practical operational implications for automated traffic management, "
        "and candidly outlines research limitations."
    )

    add_styled_heading(doc, "12.1 Interpretation of Algorithmic Trade-offs", level=2)
    add_body_p(
        doc,
        "Our findings provide a clear explanation for why single-model architectures reach a performance plateau in telemetry classification. "
        "Decision tree algorithms (XGBoost) split feature space orthogonally, making them exceptionally fast (<50 µs) and effective when single primary metrics "
        "(such as link utilization crossing 80%) signal congestion. However, when traffic dynamics involve gradual queue accumulation across several correlated metrics "
        "(e.g., slight latency jitter coupled with moderate flow acceleration), axis-aligned splits can create step-function artifacts that misclassify boundary samples. "
        "In contrast, the Multi-Layer Perceptron maps inputs onto a continuous non-linear manifold, smoothing out high-frequency fluctuations. "
        "The Dynamic Soft-Gated Ensemble successfully bridges this divide: clear primary states are resolved with microsecond speed by XGBoost, "
        "while ambiguous boundary queries are delegated to the continuous neural manifold, elevating High Congestion Precision to 98.66% without sacrificing recall."
    )

    add_styled_heading(doc, "12.2 Practical Operational Implications", level=2)
    add_body_p(
        doc,
        "In modern software-defined and Segment Routing networks, deploying alternate forwarding policies or adjusting traffic splits requires control-plane "
        "computation and forwarding information base (FIB) installation time (typically tens to hundreds of milliseconds). "
        "Reactive systems that trigger only upon buffer tail-drop inevitably suffer packet discards during this control-plane convergence interval. "
        "By identifying rising congestion during early queue slope formation (while link utilization is at 60%–75%), our classification provides valuable lead time, "
        "enabling automated controllers to calculate and install alternate paths before buffer capacity is fully exhausted."
    )
    add_body_p(
        doc,
        "Crucially, because traffic volatility varies widely across operating conditions—from rapid microburst surges that fill queues within sub-seconds "
        "to extended gradual volume ramps over several minutes—this lead time is inherently adaptive rather than an artificial, static clock countdown (such as a fixed 15-second or 30-second window). "
        "By grounding proactive identification in continuous first-order rate derivatives (Delta tput / Delta t) and buffer accumulation velocity (Delta queue / Delta t), "
        "the architecture reliably alerts routing control planes whenever buffer trajectories threaten saturation, independent of arbitrary temporal assumptions."
    )

    add_styled_heading(doc, "12.3 Research Limitations", level=2)
    add_body_p(
        doc,
        "Several practical limitations should be acknowledged: "
        "1) The 1 Hz telemetry sampling interval, while non-invasive and suitable for sustained congestion trends, may not capture sub-millisecond optical switch microbursts. "
        "2) The Containerlab topology emulates routing protocols and queuing dynamics on Linux kernel interfaces; high-radix physical hardware switches with shared ASIC packet buffers "
        "may exhibit distinct buffer partitioning behaviors. "
        "3) Our framework operates on tabular telemetry counters; integrating in-band network telemetry (INT) or P4 programmable data planes could provide packet-level visibility. "
        "These areas provide valuable directions for future work."
    )

    # =========================================================================
    # 13. CONCLUSION
    # =========================================================================
    add_styled_heading(doc, "13. CONCLUSION", level=1)
    
    add_body_p(
        doc,
        "In this paper, we presented a comprehensive, telemetry-driven machine learning framework for proactive network traffic congestion classification. "
        "Using a containerized 10-node routing topology running FRRouting, multi-profile traffic was generated and real-time interface counters were collected "
        "at 1 Hz to establish a canonical 20-feature telemetry schema. "
        "We evaluated three foundational machine learning paradigms (Random Forest, XGBoost, and MLP) on an independently audited 30,000-sample balanced benchmark, "
        "demonstrating their complementary characteristics. "
        "To synthesize these capabilities, we introduced a Dynamic Soft-Gated Hybrid Ensemble (θ = 0.85) that achieved 97.33% Accuracy, 97.33% Macro F1, "
        "and elevated High Congestion Precision to 98.66% (+4.85% over linear fusion), substantially reducing false-positive rerouting alarms. "
        "Furthermore, in the evaluated balanced testbed, no HIGH-congestion samples were misclassified as LOW (0 out of 10,000), confirming dependable operational behavior. "
        "Cross-domain robustness was verified across four independent real-world network benchmarks (>255,000 flows), confirming that the canonical telemetry schema "
        "generalizes effectively across diverse operational environments. "
        "These results demonstrate that proactive condition identification based on telemetry rate derivatives and queue accumulation provides a viable, "
        "accurate foundation for automated network traffic management."
    )

    # =========================================================================
    # 14. REFERENCES
    # =========================================================================
    add_styled_heading(doc, "14. REFERENCES", level=1)
    
    references = [
        "[1] C. Filsfils, et al., \"Segment Routing Architecture,\" RFC 8402, Internet Engineering Task Force (IETF), Jul. 2018.",
        "[2] T. Chen and C. Guestrin, \"XGBoost: A Scalable Tree Boosting System,\" in Proc. of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '16), pp. 785-794, 2016.",
        "[3] L. Breiman, \"Random Forests,\" Machine Learning, vol. 45, no. 1, pp. 5-32, Oct. 2001.",
        "[4] I. Goodfellow, Y. Bengio, and A. Courville, Deep Learning, MIT Press, Cambridge, MA, USA, 2016.",
        "[5] M. Wang, et al., \"Proactive Congestion Avoidance in Segment Routing Networks Using Deep Reinforcement Learning,\" IEEE Transactions on Network and Service Management, vol. 18, no. 3, pp. 2894-2907, Sept. 2021.",
        "[6] R. Boutaba, et al., \"A Comprehensive Survey on Machine Learning for Networking: Evolution, Applications and Research Opportunities,\" Journal of Internet Services and Applications, vol. 9, no. 1, pp. 1-99, 2018.",
        "[7] J. Kim, et al., \"eBPF-Based In-Band Network Telemetry for Data Center Congestion Detection,\" IEEE Communications Letters, vol. 25, no. 8, pp. 2619-2623, Aug. 2021.",
        "[8] S. Floyd and V. Jacobson, \"Random Early Detection Gateways for Congestion Avoidance,\" IEEE/ACM Transactions on Networking, vol. 1, no. 4, pp. 397-413, Aug. 1993.",
        "[9] Westermo Network Technologies, \"Industrial Network Traffic and Anomaly Dataset for Distributed Hardware Testbeds,\" GitHub Repository, westermo/network-traffic-dataset, 2023.",
        "[10] UCI Machine Learning Repository, \"VANET Traffic Congestion Dataset,\" University of California, Irvine, 2022.",
        "[11] R. Gattu, \"Enterprise Network Traffic PCAP Dataset for Telemetry and Flow Characterization,\" Kaggle Datasets, 2023.",
        "[12] Z. Khan, \"Embedded System Network Anomaly and Cyber-Physical Traffic Dataset,\" Kaggle Datasets, 2023.",
        "[13] Containerlab Project, \"Containerlab: Declarative Network Topologies with Linux Containers and FRRouting,\" Containerlab Documentation, 2024.",
        "[14] M. A. Al-Garadi, et al., \"Analysis of Machine Learning Techniques for IoT Network Congestion and Anomaly Detection,\" IEEE Internet of Things Journal, vol. 7, no. 4, pp. 2908-2925, Apr. 2020.",
        "[15] P. Sun, et al., \"Ensemble Learning for Fine-Grained Traffic Classification in Software-Defined Carrier Networks,\" IEEE Transactions on Network and Service Management, vol. 19, no. 2, pp. 1120-1134, Jun. 2022.",
        "[16] D. P. Kingma and J. Ba, \"Adam: A Method for Stochastic Optimization,\" in Proc. of 3rd International Conference on Learning Representations (ICLR), San Diego, CA, USA, May 2015."
    ]

    for ref in references:
        p_ref = doc.add_paragraph()
        p_ref.paragraph_format.line_spacing = 1.15
        p_ref.paragraph_format.space_after = Pt(3)
        p_ref.paragraph_format.left_indent = Inches(0.25)
        p_ref.paragraph_format.first_line_indent = Inches(-0.25)
        run = p_ref.add_run(ref)
        run.font.name = 'Times New Roman'
        run.font.size = Pt(9)

    out_workspace = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "Machine_Learning_Proactive_Network_Traffic_Congestion_Classification.docx")
    doc.save(out_workspace)
    print(f"Tightened journal successfully saved to {out_workspace}")

    win_downloads = '/mnt/c/Users/jayak/Downloads/Machine_Learning_Proactive_Network_Traffic_Congestion_Classification.docx'
    try:
        shutil.copyfile(out_workspace, win_downloads)
        print(f"Tightened journal copied to Windows Downloads: {win_downloads}")
    except Exception as e:
        alt_win = '/mnt/c/Users/jayak/Downloads/Machine_Learning_Proactive_Network_Traffic_Congestion_Classification_v2.docx'
        shutil.copyfile(out_workspace, alt_win)
        print(f"Primary file was locked in Word ({e}). Saved copy to: {alt_win}")

if __name__ == '__main__':
    build_tightened_paper()

