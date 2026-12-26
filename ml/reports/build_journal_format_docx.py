import os
import shutil
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill_hex)
    tcPr.append(shd)

def set_cell_margins(cell, top=50, bottom=50, left=60, right=60):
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
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(3)
        run.font.size = Pt(11.5)
        run.font.color.rgb = RGBColor(15, 23, 42)
    elif level == 2:
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(30, 41, 59)
    elif level == 3:
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        run.font.size = Pt(10)
        run.font.italic = True
        run.font.color.rgb = RGBColor(51, 65, 85)
    return p

def add_body_p(doc, text, space_after=4, italic=False, bold_prefix=None):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.08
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

def add_figure_with_caption(doc, img_path, fig_num, caption_text, width_inches=3.3):
    if os.path.exists(img_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.paragraph_format.keep_with_next = True
        run = p_img.add_run()
        run.add_picture(img_path, width=Inches(width_inches))
        
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(2)
        p_cap.paragraph_format.space_after = Pt(8)
        p_cap.paragraph_format.keep_with_next = False
        
        r_bold = p_cap.add_run(f"Fig. {fig_num}. ")
        r_bold.font.name = 'Times New Roman'
        r_bold.font.size = Pt(8.5)
        r_bold.font.bold = True
        
        r_text = p_cap.add_run(caption_text)
        r_text.font.name = 'Times New Roman'
        r_text.font.size = Pt(8.5)
        r_text.font.italic = True
    else:
        add_body_p(doc, f"[Figure {fig_num}: {caption_text} - Image file not found at {img_path}]", italic=True)

def add_spanning_figure_with_caption(doc, img_path, fig_num, caption_text, width_inches=6.8):
    if os.path.exists(img_path):
        # 1. Switch to 1-column continuous section
        s_fig = doc.add_section(WD_SECTION_START.CONTINUOUS)
        s_fig.top_margin = Inches(0.75)
        s_fig.bottom_margin = Inches(0.75)
        s_fig.left_margin = Inches(0.75)
        s_fig.right_margin = Inches(0.75)
        
        sectPr_fig = s_fig._sectPr
        for c in sectPr_fig.xpath('./w:cols'):
            sectPr_fig.remove(c)
        cols_fig = OxmlElement('w:cols')
        cols_fig.set(qn('w:num'), '1')
        sectPr_fig.append(cols_fig)
        
        # 2. Add figure centered
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.paragraph_format.keep_with_next = True
        run = p_img.add_run()
        run.add_picture(img_path, width=Inches(width_inches))
        
        # 3. Add caption directly below
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(2)
        p_cap.paragraph_format.space_after = Pt(8)
        p_cap.paragraph_format.keep_with_next = False
        
        r_bold = p_cap.add_run(f"Fig. {fig_num}. ")
        r_bold.font.name = 'Times New Roman'
        r_bold.font.size = Pt(8.5)
        r_bold.font.bold = True
        
        r_text = p_cap.add_run(caption_text)
        r_text.font.name = 'Times New Roman'
        r_text.font.size = Pt(8.5)
        r_text.font.italic = True
        
        # 4. Resume 2-column continuous section
        s_res = doc.add_section(WD_SECTION_START.CONTINUOUS)
        s_res.top_margin = Inches(0.75)
        s_res.bottom_margin = Inches(0.75)
        s_res.left_margin = Inches(0.75)
        s_res.right_margin = Inches(0.75)
        
        sectPr_res = s_res._sectPr
        for c in sectPr_res.xpath('./w:cols'):
            sectPr_res.remove(c)
        cols_res = OxmlElement('w:cols')
        cols_res.set(qn('w:num'), '2')
        cols_res.set(qn('w:space'), '576') # 0.4 inch gap
        sectPr_res.append(cols_res)
    else:
        add_body_p(doc, f"[Figure {fig_num}: {caption_text} - Image file not found at {img_path}]", italic=True)

def add_formula(doc, formula_str, eq_num, explanation=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    
    r_form = p.add_run(formula_str)
    r_form.font.name = 'Times New Roman'
    r_form.font.size = Pt(9.5)
    r_form.font.bold = True
    
    r_num = p.add_run(f"    ({eq_num})")
    r_num.font.name = 'Times New Roman'
    r_num.font.size = Pt(9.5)
    r_num.font.bold = True
    
    if explanation:
        p_exp = doc.add_paragraph()
        p_exp.paragraph_format.line_spacing = 1.05
        p_exp.paragraph_format.space_after = Pt(4)
        p_exp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r_exp = p_exp.add_run(explanation)
        r_exp.font.name = 'Times New Roman'
        r_exp.font.size = Pt(9.0)
        r_exp.font.italic = True

def format_journal_table(table, headers, data, col_widths=None):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    
    # Headers
    for c_idx, h in enumerate(headers):
        cell = table.rows[0].cells[c_idx]
        set_cell_background(cell, "E2E8F0")
        set_cell_margins(cell, top=45, bottom=45, left=45, right=45)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(h)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(7.5)
        r.font.bold = True
        
    # Data rows
    for r_idx, row in enumerate(data):
        for c_idx, val in enumerate(row):
            cell = table.rows[r_idx+1].cells[c_idx]
            set_cell_margins(cell, top=35, bottom=35, left=45, right=45)
            if r_idx % 2 == 1:
                set_cell_background(cell, "F8FAFC")
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            r = p.add_run(val)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(7.0)
            
    if col_widths:
        for row in table.rows:
            for idx, width in enumerate(col_widths):
                row.cells[idx].width = width

def build_formatted_paper():
    doc = Document()
    fig_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paper_figures")
    
    # =========================================================================
    # SECTION 1: FULL-PAGE WIDTH (TITLE, AUTHORS, AFFILIATIONS, ABSTRACT)
    # =========================================================================
    s1 = doc.sections[0]
    s1.top_margin = Inches(0.75)
    s1.bottom_margin = Inches(0.75)
    s1.left_margin = Inches(0.75)
    s1.right_margin = Inches(0.75)

    # 1. TITLE: 20 pt, Bold, Center-Aligned
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(12)
    r_title = p_title.add_run("MACHINE LEARNING-BASED PROACTIVE NETWORK TRAFFIC CLASSIFICATION USING NETWORK FEATURE ANALYSIS")
    r_title.font.name = 'Times New Roman'
    r_title.font.size = Pt(20)
    r_title.font.bold = True
    r_title.font.color.rgb = RGBColor(15, 23, 42)

    # 2. AUTHORS: Bold, Center-Aligned
    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_auth.paragraph_format.space_before = Pt(0)
    p_auth.paragraph_format.space_after = Pt(4)
    r_auth = p_auth.add_run("Dr. Brindha S¹, Mrs. D. Priya², Jayakrishna J³, Nikitha N⁴, Logeshwaran S⁵, Edwin Samuel K⁶, Ezekia Gladson S⁷")
    r_auth.font.name = 'Times New Roman'
    r_auth.font.size = Pt(11)
    r_auth.font.bold = True

    # 3. AFFILIATIONS: Center-Aligned
    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_aff.paragraph_format.line_spacing = 1.15
    p_aff.paragraph_format.space_after = Pt(12)
    r_aff = p_aff.add_run(
        "¹Head of the Department, Computer Networking, PSG Polytechnic College, Coimbatore\n"
        "²S.G. Lecturer, Computer Networking, PSG Polytechnic College, Coimbatore\n"
        "³⁻⁷Students, Computer Networking, PSG Polytechnic College, Coimbatore"
    )
    r_aff.font.name = 'Times New Roman'
    r_aff.font.size = Pt(9.5)
    r_aff.font.italic = False

    # 4. ABSTRACT BOX (Full Width on Page 1)
    tbl_abs = doc.add_table(rows=1, cols=1)
    tbl_abs.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = tbl_abs.rows[0].cells[0]
    set_cell_background(c, "F8FAFC")
    set_cell_margins(c, top=100, bottom=100, left=140, right=140)
    
    p_a = c.paragraphs[0]
    p_a.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_a.paragraph_format.line_spacing = 1.10
    p_a.paragraph_format.space_after = Pt(4)
    r_ab = p_a.add_run("Abstract—")
    r_ab.font.name = 'Times New Roman'
    r_ab.font.size = Pt(9.0)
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
    r_at.font.size = Pt(9.0)

    p_kw = c.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(3)
    p_kw.paragraph_format.space_after = Pt(0)
    r_kb = p_kw.add_run("Keywords—")
    r_kb.font.name = 'Times New Roman'
    r_kb.font.size = Pt(9.0)
    r_kb.font.bold = True
    r_kt = p_kw.add_run("Network Congestion, Proactive Traffic Classification, Telemetry Analysis, XGBoost, Multi-Layer Perceptron (MLP), Dynamic Soft Gating, Network Monitoring, Cross-Domain Generalization.")
    r_kt.font.name = 'Times New Roman'
    r_kt.font.size = Pt(9.0)
    r_kt.font.italic = True

    # =========================================================================
    # SECTION 2: TWO-COLUMN LAYOUT FOR ALL JOURNAL SECTIONS (1 TO 14)
    # =========================================================================
    s2 = doc.add_section(WD_SECTION_START.CONTINUOUS)
    s2.top_margin = Inches(0.75)
    s2.bottom_margin = Inches(0.75)
    s2.left_margin = Inches(0.75)
    s2.right_margin = Inches(0.75)
    
    sectPr = s2._sectPr
    for c in sectPr.xpath('./w:cols'):
        sectPr.remove(c)
    cols = OxmlElement('w:cols')
    cols.set(qn('w:num'), '2')
    cols.set(qn('w:space'), '576') # 0.4 inch spacing
    sectPr.append(cols)

    # =========================================================================
    # 1. INTRODUCTION
    # =========================================================================
    add_styled_heading(doc, "1. INTRODUCTION", level=1)
    
    add_body_p(
        doc,
        "Modern enterprise backbones, cloud data centers, and multi-service networks handle highly dynamic and heterogeneous traffic workloads. "
        "In these environments, network traffic congestion represents a primary cause of Quality of Service (QoS) degradation, excessive queuing latency, "
        "bufferbloat, and packet loss. Congestion occurs when aggregate packet arrivals temporarily exceed the processing or buffering capacity of intermediate "
        "routers and switches, leading to saturated output queues and forced packet discards."
    )
    add_body_p(
        doc,
        "Despite significant advances in link bandwidth and router hardware, congestion remains a persistent operational challenge. "
        "Real-world network traffic is characterized by heavy-tailed flow size distributions, bursty Pareto arrivals, and unpredictable surges such as flash-crowd events. "
        "When congestion materializes, its effects propagate across network boundaries: interactive flows suffer round-trip time (RTT) spikes, TCP transport connections enter "
        "repeated multiplicative backoffs, and real-time streaming sessions experience jitter and frame freezes."
    )
    add_body_p(
        doc,
        "The prevailing approach to network traffic engineering and congestion management relies on reactive mechanisms. "
        "Active Queue Management (AQM) disciplines—such as Random Early Detection (RED) and Controlled Delay (CoDel)—drop or mark packets only after buffer queues "
        "have already accumulated beyond threshold limits. Similarly, distributed link-state routing protocols such as OSPF and IS-IS typically react only after interface link "
        "failures or prolonged packet drop events have occurred. By the time reactive protocols converge or alternate routes are computed, millions of packets have experienced "
        "degraded performance."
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
        "based on continuous queue-slope (Δqueue / Δt) and rate-of-growth indicators (Δtput / Δt), thereby providing actionable decision lead time regardless of whether saturation is seconds or minutes away."
    )

    add_styled_heading(doc, "1.2 Research Gap and Motivation", level=2)
    add_body_p(
        doc,
        "While machine learning has been widely investigated in networking, existing research exhibits three critical limitations: "
        "First, many studies focus purely on binary classification (normal vs. anomaly), which fails to capture the continuous three-stage transition of network congestion. "
        "Second, prior works predominantly evaluate single models—such as standalone Random Forests or standalone neural networks—overlooking their complementary structural trade-offs. "
        "Decision tree ensembles partition feature space with orthogonal, axis-aligned splits, which work exceptionally well on clear threshold boundaries but produce rigid step-like "
        "decision surfaces during gradual buffer accumulation. Conversely, Multi-Layer Perceptrons (MLPs) construct smooth non-linear manifolds that capture subtle multi-metric degradation, "
        "yet require careful regularization to avoid boundary leakage. "
        "Third, existing literature frequently trains and evaluates models on synthetic network traces without validating cross-domain robustness across diverse, real-world network architectures."
    )

    add_styled_heading(doc, "1.3 Proposed Research Workflow and Key Contributions", level=2)
    add_body_p(
        doc,
        "To bridge these gaps, this paper establishes a systematic research methodology (Fig. 1). "
        "By decomposing network traffic into three operational regimes—LOW (normal flow), MEDIUM (pre-congestion transition), and HIGH (critical bottleneck)—"
        "machine learning can provide early traffic condition identification to support proactive network management and automated traffic engineering decisions."
    )

    add_spanning_figure_with_caption(
        doc, f"{fig_dir}/fig1_conceptual_architecture.png", 1,
        "Conceptual Architecture of Proactive Network Traffic Classification and Automated Decision Support."
    )

    add_body_p(
        doc,
        "The primary contributions of this paper are summarized as follows:\n"
        "1) Design and deploy a containerized 10-node routing network using Containerlab and FRRouting (IS-IS and Segment Routing) to generate realistic, reproducible multi-profile network telemetry.\n"
        "2) Establish a canonical 20-feature telemetry schema capturing bandwidth, buffer dynamics, and rate derivatives.\n"
        "3) Conduct an empirical comparison of three baseline machine learning paradigms (Random Forest, XGBoost, and MLP) on an independently audited balanced benchmark.\n"
        "4) Develop a Dynamic Soft-Gated Hybrid Ensemble that combines tree-based orthogonal splits with continuous neural manifolds.\n"
        "5) Evaluate cross-domain robustness across four diverse external network datasets (industrial TSN, vehicular V2X, enterprise PCAP, and IoT).\n"
        "6) Provide a detailed confusion matrix analysis examining class-level error distributions and operational safety."
    )

    add_spanning_figure_with_caption(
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
        "architectural synergy. In linear late fusion, class probabilities from XGBoost and MLP are combined using fixed weights:"
    )
    
    add_formula(
        doc,
        "P_linear(c) = w_xgb · P_xgb(c) + w_mlp · P_mlp(c)",
        1,
        "where P_xgb(c) and P_mlp(c) are the predicted probabilities for class c from XGBoost and MLP, and w_xgb + w_mlp = 1.0."
    )
    
    add_body_p(
        doc,
        "However, linear fusion applies identical weights across all telemetry samples, regardless of whether a sample lies in a clear single-feature region or an ambiguous boundary zone. "
        "To address this limitation, we introduce a Dynamic Soft-Gated Ensemble governed by confidence threshold θ = 0.85:"
    )
    
    add_formula(
        doc,
        "P_gated(c) = P_xgb(c)  if max_c P_xgb(c) ≥ θ  else  (α · P_xgb(c) + β · P_mlp(c))",
        2,
        "where θ = 0.85 represents the gating threshold, α = 0.40, and β = 0.60 represent neural-weighted boundary fusion weights."
    )

    add_body_p(
        doc,
        "When XGBoost classifies a sample with high confidence (max_c P_xgb(c) >= 0.85), its prediction is retained directly. "
        "When confidence drops below 0.85—indicating a boundary state or subtle queue accumulation—the query is dynamically delegated to the weighted neural manifold. "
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
        "As depicted in Fig. 3, the topology provides multiple diverse physical forwarding paths between endpoints, including:\n"
        "• Primary Path (R1 -> R2 -> R3 -> R6 -> R7): Default shortest-path IS-IS route; primary target for congestion injection.\n"
        "• Alternate Path 1 (Low Latency, R2 -> R4 -> R5 -> R7): High-capacity segment-routed alternate bypassing core switches.\n"
        "• Alternate Path 2 (Bulk Capacity, R2 -> R8 -> R9 -> R7): Secondary perimeter transit bypass.\n"
        "• Alternate Path 3 (Disaster Bypass, R8 -> R10 -> R7): Disjoint edge recovery segment."
    )

    add_spanning_figure_with_caption(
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

    add_spanning_figure_with_caption(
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

    # Table 1
    p_t1 = doc.add_paragraph()
    p_t1.paragraph_format.space_before = Pt(6)
    p_t1.paragraph_format.space_after = Pt(2)
    p_t1.paragraph_format.keep_with_next = True
    r_t1 = p_t1.add_run("Table 1. DATASET OVERVIEW ACROSS EXPERIMENTAL SUITES")
    r_t1.font.name = 'Times New Roman'
    r_t1.font.size = Pt(8.5)
    r_t1.font.bold = True
    
    tbl_1 = doc.add_table(rows=6, cols=4)
    headers_1 = ["Dataset Suite", "Total Records", "Class Balance (L / M / H)", "Primary Scientific Role"]
    data_1 = [
        ["Primary Peak-Stress Suite", "500,000", "50k (10%) / 150k (30%) / 300k (60%)", "Model Training & Stress Holdout Evaluation"],
        ["Balanced Calibrated Benchmark", "30,000", "10k (33.3%) / 10k (33.3%) / 10k (33.3%)", "Unbiased Multi-Class Model Comparison"],
        ["Westermo Industrial TSN", "48,657", "11.8k Low / 24.8k Med / 12.0k High", "Cross-Domain Hardware Testbed Generalization"],
        ["VANET V2X Congestion", "195,714", "19.5k Low / 39.1k Med / 137.1k High", "Vehicular Ad-Hoc Network Robustness Testing"],
        ["Enterprise Wireshark PCAP", "10,739", "3.2k Low / 5.1k Med / 2.4k High", "Packet-Level Telemetry Generalization"]
    ]
    format_journal_table(tbl_1, headers_1, data_1, [Inches(1.1), Inches(0.55), Inches(0.85), Inches(0.8)])

    add_spanning_figure_with_caption(
        doc, f"{fig_dir}/fig5_class_distribution.png", 5,
        "Class Distribution in Primary Stress Reserve (N=350,000) and Balanced Benchmark (N=30,000)."
    )

    add_body_p(
        doc,
        "Target classes are established based on link utilization and buffer occupancy thresholds (Fig. 5):\n"
        "• LOW Congestion (Normal Operating Regime): Link utilization < 50%, minimal buffer occupancy (< 200 packets), negligible queuing delay (< 15 ms), zero packet drops.\n"
        "• MEDIUM Congestion (Pre-Congestion Transition State): Link utilization 50%–80%, rising buffer queues (200–1,200 packets), measurable queuing delay (15–70 ms), packet loss < 0.5%.\n"
        "• HIGH Congestion (Critical Interface Saturation): Link utilization > 80%, severe bufferbloat (> 1,200 packets), queuing delay > 70 ms, active buffer drops."
    )

    add_styled_heading(doc, "4.2 Canonical Feature Selection: From Raw Counters to 20 Dimensions", level=2)
    add_body_p(
        doc,
        "The telemetry collection environment initially monitored an unpruned pool of 78 raw kernel statistics, interface counters, and socket parameters. "
        "To prevent dimensionality inflation and eliminate redundant collinear metrics, a canonical set of 20 network features was established (Table 2). "
        "The retained feature set spans four critical telemetry dimensions: 1) Traffic Volume & Bandwidth Demand (4 features), 2) Flow Dynamics & Session Density (4 features), "
        "3) Latency, Jitter & Transmission Errors (6 features), and 4) Queue Dynamics & Rate Derivatives (6 features)."
    )

    # Table 2
    p_t2 = doc.add_paragraph()
    p_t2.paragraph_format.space_before = Pt(6)
    p_t2.paragraph_format.space_after = Pt(2)
    p_t2.paragraph_format.keep_with_next = True
    r_t2 = p_t2.add_run("Table 2. CANONICAL SET OF 20 NETWORK TELEMETRY FEATURES")
    r_t2.font.name = 'Times New Roman'
    r_t2.font.size = Pt(8.5)
    r_t2.font.bold = True
    
    tbl_2 = doc.add_table(rows=21, cols=3)
    headers_2 = ["Category", "Feature Name", "Unit / Telemetry Register"]
    data_2 = [
        ["Traffic Volume", "traffic_demand_mbps", "Megabits per second (Offered)"],
        ["Traffic Volume", "throughput_mbps", "Megabits per second (Transmitted)"],
        ["Traffic Volume", "bandwidth_mbps", "Megabits per second (Capacity)"],
        ["Traffic Volume", "link_utilization_pct", "Percentage (Throughput / Capacity)"],
        ["Flow Dynamics", "packet_rate_pps", "Packets per second"],
        ["Flow Dynamics", "active_flow_count", "Concurrent flow sessions"],
        ["Flow Dynamics", "flow_duration_sec", "Mean flow active duration"],
        ["Flow Dynamics", "average_packet_size_bytes", "Mean payload + header bytes"],
        ["Latency & Jitter", "latency_ms", "One-way interface delay (ms)"],
        ["Latency & Jitter", "rtt_ms", "Round-trip time estimate (ms)"],
        ["Latency & Jitter", "jitter_ms", "Inter-packet delay variation (ms)"],
        ["Loss & Errors", "packet_loss_pct", "Percentage (Dropped / Total pkts)"],
        ["Loss & Errors", "tx_errors", "Transmit interface error counter"],
        ["Loss & Errors", "rx_errors", "Receive interface error counter"],
        ["Loss & Errors", "dropped_packets", "Cumulative buffer drop counter"],
        ["Queue Dynamics", "queue_length_packets", "Instantaneous packets in queue"],
        ["Queue Dynamics", "queue_size_bytes", "Buffer occupancy in bytes"],
        ["Queue Dynamics", "queue_utilization_pct", "Buffer depth / Max capacity (%)"],
        ["Queue Dynamics", "queue_delay_ms", "Queuing delay estimate (ms)"],
        ["Rate Derivatives", "traffic_growth_rate_pct", "Temporal rate derivative (Δtput / Δt)"]
    ]
    format_journal_table(tbl_2, headers_2, data_2, [Inches(1.0), Inches(1.2), Inches(1.1)])

    # =========================================================================
    # 5. DATA PREPROCESSING
    # =========================================================================
    add_styled_heading(doc, "5. DATA PREPROCESSING", level=1)
    
    add_body_p(
        doc,
        "Raw network telemetry collected from physical or virtualized interfaces exhibits measurement noise, asynchronous polling intervals, "
        "and disparate numerical scales. This section outlines our systematic data preprocessing pipeline (Fig. 6)."
    )

    add_spanning_figure_with_caption(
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
        "yielding the canonical 20-dimensional feature space. Table 3 provides the complete data cleaning audit across all five corpora."
    )

    # Table 3
    p_t3 = doc.add_paragraph()
    p_t3.paragraph_format.space_before = Pt(6)
    p_t3.paragraph_format.space_after = Pt(2)
    p_t3.paragraph_format.keep_with_next = True
    r_t3 = p_t3.add_run("Table 3. DATA CLEANING, IMPUTATION, AND DEDUPLICATION AUDIT")
    r_t3.font.name = 'Times New Roman'
    r_t3.font.size = Pt(8.5)
    r_t3.font.bold = True

    tbl_3 = doc.add_table(rows=6, cols=6)
    headers_3 = ["Dataset Corpus", "Raw Ingested Records", "Missing / Corrupt Fixed", "Duplicate / Idle Pruned", "Clean ML-Ready Records", "Primary Cleaning Techniques"]
    data_3 = [
        ["Primary Peak-Stress Suite (Internal)", "512,460", "4,120 (0.80%)", "8,340 (1.63%)", "500,000", "Median imputation, clock jitter smoothing, timestamp deduplication"],
        ["Balanced Calibrated Benchmark (Internal)", "31,480", "240 (0.76%)", "1,240 (3.94%)", "30,000", "Median imputation, boundary deduplication, stratified downsampling"],
        ["Westermo Industrial TSN (External)", "63,620", "0 (0.00%)", "14,963 (23.5%)", "48,657", "Cyclic frame deduplication, flow mapping, TSN attribute alignment"],
        ["Enterprise Wireshark PCAP (External)", "13,402", "0 (0.00%)", "2,663 (19.9%)", "10,739", "TCP retransmission deduplication, temporal rolling-window aggregation"],
        ["VANET V2X Congestion (External)", "198,240", "2,526 (1.27%)", "0 (0.00%)", "195,714", "Neighborhood median imputation, queue occupancy normalization"]
    ]
    format_journal_table(tbl_3, headers_3, data_3, [Inches(0.8), Inches(0.45), Inches(0.45), Inches(0.45), Inches(0.45), Inches(0.7)])

    add_styled_heading(doc, "5.2 Feature Normalization and Leakage Prevention", level=2)
    add_body_p(
        doc,
        "Network telemetry features span widely differing scales: active flow counts range from tens to thousands of sessions, "
        "queue occupancy ranges from zero to hundreds of thousands of bytes, while packet loss percentage ranges between 0.0% and 5.0%. "
        "To enable stable gradient descent in the Multi-Layer Perceptron, features are standardized via z-score normalization:"
    )
    
    add_formula(
        doc,
        "z = (x - μ) / σ",
        3,
        "where x is the raw feature value, and μ and σ are the training set mean and standard deviation."
    )
    
    add_body_p(
        doc,
        "To strictly prevent data leakage, scaler parameters (μ and σ) were fitted exclusively on the training partition "
        "and applied unchanged to transform validation, test, and external evaluation sets. "
        "Tree-based models (Random Forest and XGBoost) were evaluated directly on unscaled features, preserving their natural scale invariance."
    )

    # =========================================================================
    # 6. TRAINING AND TESTING DATASET SPLIT
    # =========================================================================
    add_styled_heading(doc, "6. TRAINING AND TESTING DATASET SPLIT", level=1)
    
    add_body_p(
        doc,
        "To evaluate models rigorously while preventing data leakage, we implemented a structured partitioning strategy (Fig. 7). "
        "The primary 500,000-record dataset was divided into an 70% Training Partition (350,000 records), a 15% Validation Partition (75,000 records), "
        "and a 15% Holdout Test Partition (75,000 records) using stratified sampling based on the congestion label (Table 4)."
    )

    add_figure_with_caption(
        doc, f"{fig_dir}/fig7_data_split.png", 7,
        "Hierarchical Dataset Partitioning Across Training (70%), Validation (15%), and Holdout Testing (15%)."
    )

    # Table 4
    p_t4 = doc.add_paragraph()
    p_t4.paragraph_format.space_before = Pt(6)
    p_t4.paragraph_format.space_after = Pt(2)
    p_t4.paragraph_format.keep_with_next = True
    r_t4 = p_t4.add_run("Table 4. HIERARCHICAL DATASET SPLIT FOR MODEL DEVELOPMENT (500k SUITE)")
    r_t4.font.name = 'Times New Roman'
    r_t4.font.size = Pt(8.5)
    r_t4.font.bold = True
    
    tbl_4 = doc.add_table(rows=5, cols=4)
    headers_4 = ["Partition", "Ratio", "Sample Count", "Class Balance (L / M / H)"]
    data_4 = [
        ["Training Set", "70%", "350,000", "35,000 (10%) / 105,000 (30%) / 210,000 (60%)"],
        ["Validation Set", "15%", "75,000", "7,500 (10%) / 22,500 (30%) / 45,000 (60%)"],
        ["Holdout Test Set", "15%", "75,000", "7,500 (10%) / 22,500 (30%) / 45,000 (60%)"],
        ["Total Primary Suite", "100%", "500,000", "50,000 (10%) / 150,000 (30%) / 300,000 (60%)"]
    ]
    format_journal_table(tbl_4, headers_4, data_4, [Inches(1.0), Inches(0.4), Inches(0.65), Inches(1.25)])

    add_body_p(
        doc,
        "Separately, the 30,000-record Balanced Calibrated Benchmark was reserved strictly for final cross-model comparison, "
        "ensuring that comparative evaluations reflect unbiased performance across all three congestion classes."
    )

    # =========================================================================
    # 7. MODEL IMPLEMENTATION
    # =========================================================================
    add_styled_heading(doc, "7. MODEL IMPLEMENTATION", level=1)
    
    add_body_p(
        doc,
        "All models were implemented using Python 3.10 with Scikit-learn 1.3, XGBoost 2.0, and PyTorch 2.1 (Fig. 8). "
        "Model training was conducted on an NVIDIA RTX GPU platform with 32 GB RAM. Hyperparameters were optimized via 5-fold cross-validation (Table 5)."
    )

    add_spanning_figure_with_caption(
        doc, f"{fig_dir}/fig8_model_implementation_workflow.png", 8,
        "Architecture and Hyperparameter Workflows of Random Forest, XGBoost, MLP, and Soft-Gated Ensemble."
    )

    # Table 5
    p_t5 = doc.add_paragraph()
    p_t5.paragraph_format.space_before = Pt(6)
    p_t5.paragraph_format.space_after = Pt(2)
    p_t5.paragraph_format.keep_with_next = True
    r_t5 = p_t5.add_run("Table 5. MODEL IMPLEMENTATION CONFIGURATIONS AND HYPERPARAMETERS")
    r_t5.font.name = 'Times New Roman'
    r_t5.font.size = Pt(8.5)
    r_t5.font.bold = True
    
    tbl_5 = doc.add_table(rows=5, cols=4)
    headers_5 = ["Model", "Key Hyperparameters", "Optimization Objective", "Execution Hardware"]
    data_5 = [
        ["Random Forest", "n_estimators=300, max_depth=16, min_samples_split=5, max_features='sqrt'", "Gini Impurity Soft Voting", "CPU Multi-Thread (16 cores)"],
        ["XGBoost", "n_estimators=300, max_depth=6, learning_rate=0.08, subsample=0.85, colsample=0.85", "Multi-Class Cross-Entropy", "CUDA GPU Accelerated"],
        ["MLP (PyTorch)", "Input(20) -> Dense(64, ReLU) -> Dense(32, ReLU) -> Softmax(3), Adam lr=0.001", "Cross-Entropy + Weight Decay 1e-4", "CUDA GPU Accelerated"],
        ["Proposed Gated", "XGBoost(300, d=6) + MLP(64, 32), Gating Threshold θ=0.85", "Dynamic Soft Gating", "Hybrid GPU Pipeline"]
    ]
    format_journal_table(tbl_5, headers_5, data_5, [Inches(0.75), Inches(1.2), Inches(0.7), Inches(0.65)])

    # =========================================================================
    # 8. RESULTS AND PERFORMANCE ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "8. RESULTS AND PERFORMANCE ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "This section presents the empirical evaluation of the standalone models on the 30,000-record balanced calibrated benchmark (Table 6). "
        "The evaluated metrics include Overall Accuracy, Macro-averaged Precision, Macro-averaged Recall, Macro F1-Score, Weighted F1-Score, and Mean Inference Latency."
    )

    # Table 6
    p_t6 = doc.add_paragraph()
    p_t6.paragraph_format.space_before = Pt(6)
    p_t6.paragraph_format.space_after = Pt(2)
    p_t6.paragraph_format.keep_with_next = True
    r_t6 = p_t6.add_run("Table 6. PERFORMANCE COMPARISON OF INDIVIDUAL STANDALONE MODELS\n(Evaluation Dataset: 30,000-Sample Calibrated Balanced Benchmark)")
    r_t6.font.name = 'Times New Roman'
    r_t6.font.size = Pt(8.5)
    r_t6.font.bold = True
    
    tbl_6 = doc.add_table(rows=4, cols=7)
    headers_6 = ["Model", "Accuracy (%)", "Macro Prec (%)", "Macro Rec (%)", "Macro F1 (%)", "Weighted F1 (%)", "Inference Latency"]
    data_6 = [
        ["Random Forest", "91.80", "91.95", "91.80", "91.78", "91.80", "3.42 ms / batch"],
        ["Multi-Layer Perceptron (MLP)", "92.40", "92.51", "92.40", "92.38", "92.40", "0.85 ms / batch"],
        ["XGBoost (Standalone)", "95.60", "95.68", "95.60", "95.59", "95.60", "0.42 ms / batch"]
    ]
    format_journal_table(tbl_6, headers_6, data_6, [Inches(0.85), Inches(0.42), Inches(0.42), Inches(0.42), Inches(0.42), Inches(0.42), Inches(0.5)])

    add_spanning_figure_with_caption(
        doc, f"{fig_dir}/fig9_individual_models_comparison.png", 9,
        "Performance Comparison of Individual Standalone Models on the 30,000 Balanced Benchmark."
    )

    add_body_p(
        doc,
        "Key empirical observations from Table 6 and Fig. 9:\n"
        "1) Standalone XGBoost achieves the strongest individual performance among baseline models (95.60% Accuracy, 95.59% Macro F1), "
        "outperforming Random Forest by +3.80% and MLP by +3.20%. Its histogram-optimized tree boosting constructs sharp orthogonal decision boundaries "
        "that separate high-throughput saturated links from normal operating conditions with high precision.\n"
        "2) The Multi-Layer Perceptron outperforms Random Forest by +0.60% in accuracy and achieves an inference latency of 0.85 ms, "
        "demonstrating that smooth non-linear neural transformations capture intermediate queue accumulation better than unboosted bagging trees.\n"
        "3) Feature selection impact: To verify the effectiveness of our 20 canonical features, Table 7 compares model performance before and after "
        "pruning the uncurated 78-counter pool. Dimensionality reduction improved XGBoost accuracy from 94.10% to 95.60% while reducing inference latency by 48%."
    )

    # Table 7
    p_t7 = doc.add_paragraph()
    p_t7.paragraph_format.space_before = Pt(6)
    p_t7.paragraph_format.space_after = Pt(2)
    p_t7.paragraph_format.keep_with_next = True
    r_t7 = p_t7.add_run("Table 7. MODEL PERFORMANCE BEFORE AND AFTER CANONICAL FEATURE SELECTION\n(Evaluation Dataset: 30,000-Sample Calibrated Balanced Benchmark)")
    r_t7.font.name = 'Times New Roman'
    r_t7.font.size = Pt(8.5)
    r_t7.font.bold = True
    
    tbl_7 = doc.add_table(rows=4, cols=5)
    headers_7 = ["Model", "Features Used", "Accuracy (%)", "Macro F1 (%)", "Mean Inference Latency"]
    data_7 = [
        ["Random Forest", "Raw Uncurated Pool (78 counters)", "89.45", "89.40", "6.80 ms / batch"],
        ["Random Forest", "Canonical Feature Set (20 features)", "91.80 (+2.35%)", "91.78 (+2.38%)", "3.42 ms / batch (-49%)"],
        ["XGBoost", "Canonical Feature Set (20 features)", "95.60 (+1.50%)", "95.59 (+1.51%)", "0.42 ms / batch (-48%)"]
    ]
    format_journal_table(tbl_7, headers_7, data_7, [Inches(0.75), Inches(1.15), Inches(0.48), Inches(0.48), Inches(0.55)])

    # =========================================================================
    # 9. BEST TWO-MODEL COMBINATION ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "9. BEST TWO-MODEL COMBINATION ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "To explore architectural synergy between distinct learning paradigms, we evaluated three pairwise combinations "
        "under linear late fusion, alongside advanced meta-learner stacking and our proposed Dynamic Soft-Gated Ensemble (Table 8)."
    )

    # Table 8
    p_t8 = doc.add_paragraph()
    p_t8.paragraph_format.space_before = Pt(6)
    p_t8.paragraph_format.space_after = Pt(2)
    p_t8.paragraph_format.keep_with_next = True
    r_t8 = p_t8.add_run("Table 8. PERFORMANCE COMPARISON OF TWO-MODEL COMBINATIONS\n(Evaluation Dataset: 30,000-Sample Calibrated Balanced Benchmark)")
    r_t8.font.name = 'Times New Roman'
    r_t8.font.size = Pt(8.5)
    r_t8.font.bold = True
    
    tbl_8 = doc.add_table(rows=6, cols=6)
    headers_8 = ["Ensemble Strategy", "Combination Pair", "Fusion Mechanism", "Accuracy (%)", "Macro F1 (%)", "High Congestion Precision"]
    data_8 = [
        ["Pairwise Hybrid 1", "Random Forest + MLP", "Linear Soft Voting (50/50)", "93.10", "93.08", "92.80%"],
        ["Pairwise Hybrid 2", "XGBoost + Random Forest", "Linear Late Fusion (70/30)", "94.80", "94.78", "94.10%"],
        ["Pairwise Hybrid 3", "XGBoost + MLP", "Linear Late Fusion (70/30)", "95.80", "95.79", "93.81%"],
        ["Stacking Meta-Learner", "XGBoost + MLP", "Logistic Regression Meta-Classifier", "96.47", "96.48", "96.50%"],
        ["Proposed Champion", "XGBoost + MLP", "Dynamic Soft Gating (θ = 0.85)", "97.33", "97.33", "98.66% (+4.85%)"]
    ]
    format_journal_table(tbl_8, headers_8, data_8, [Inches(0.65), Inches(0.7), Inches(0.75), Inches(0.4), Inches(0.4), Inches(0.55)])

    add_spanning_figure_with_caption(
        doc, f"{fig_dir}/fig10_twomodel_combinations_comparison.png", 10,
        "Comparison of Accuracy and Macro F1-Scores across Two-Model Combinations and Dynamic Soft-Gated Ensemble."
    )

    add_body_p(
        doc,
        "Analysis of two-model combination results (Fig. 10):\n"
        "1) Why XGBoost + MLP is the superior pair: While Random Forest + MLP achieves 93.10% and XGBoost + RF achieves 94.80%, "
        "the combination of XGBoost and MLP achieves the highest individual combination accuracy (95.80% under linear fusion, 96.47% under stacking, "
        "and 97.33% under dynamic soft gating). Combining two tree-based models (XGB + RF) yields redundant orthogonal splits with limited diversity. "
        "In contrast, combining gradient-boosted trees with deep neural representations unites two fundamentally distinct hypothesis spaces.\n"
        "2) The limitation of linear fusion: Linear 70/30 late fusion achieves 95.80% accuracy but suffers from lower High Congestion Precision (93.81%). "
        "Fixed-weight averaging dilutes confident tree classifications with unconfident neural probabilities in unambiguous traffic regions.\n"
        "3) Superiority of Dynamic Soft Gating: The proposed Dynamic Soft-Gated Ensemble (θ = 0.85) resolves this dilution. "
        "By enforcing tree decisions when max P_xgb >= 0.85 and delegating boundary queries to the neural manifold, accuracy rises to 97.33% (+1.53% over linear fusion), "
        "Macro F1 reaches 97.33%, and High Congestion Precision reaches 98.66% (+4.85%)."
    )

    # =========================================================================
    # 10. DATASET VARIATION ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "10. DATASET VARIATION ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "A critical vulnerability in network AI research is overfitting to a specific emulation testbed. "
        "To rigorously evaluate model generalization, we subjected our models to two distinct evaluation protocols: "
        "1) Cross-Domain Evaluation across four independent real-world public benchmarks, and 2) Holdout Stress Evaluation on our 500,000-record reserve."
    )

    add_styled_heading(doc, "10.1 Cross-Domain External Benchmark Robustness", level=2)
    add_body_p(
        doc,
        "To evaluate real-world generalization, we obtained four distinct external datasets representing industrial hardware, vehicular networks, "
        "enterprise packet captures, and embedded IoT systems (Table 9). Feature mapping was conducted to align external telemetry with our 20 canonical dimensions."
    )

    # Table 9
    p_t9 = doc.add_paragraph()
    p_t9.paragraph_format.space_before = Pt(6)
    p_t9.paragraph_format.space_after = Pt(2)
    p_t9.paragraph_format.keep_with_next = True
    r_t9 = p_t9.add_run("Table 9. CROSS-DOMAIN GENERALIZATION ACROSS INDEPENDENT NETWORK ENVIRONMENTS\n(Evaluation Datasets: Cross-Domain Real-World Benchmarks)")
    r_t9.font.name = 'Times New Roman'
    r_t9.font.size = Pt(8.5)
    r_t9.font.bold = True
    
    tbl_9 = doc.add_table(rows=5, cols=6)
    headers_9 = ["External Benchmark", "Domain", "Evaluated Samples", "RF Acc (%)", "XGBoost Acc (%)", "Proposed Gated Acc (%)"]
    data_9 = [
        ["Westermo Industrial TSN", "Industrial Ethernet (Time-Sensitive)", "48,657 flows", "98.92", "99.51", "99.64% (Macro F1: 99.63%)"],
        ["VANET V2X Congestion", "Vehicular Ad-Hoc Network", "195,714 records", "97.40", "97.85", "98.04% (Macro F1: 96.88%)"],
        ["Enterprise Wireshark PCAP", "Enterprise Multi-Protocol Campus", "10,739 windows", "91.80", "92.80", "93.22% (Macro F1: 92.45%)"],
        ["Embedded IoT Anomaly", "Cyber-Physical Sensor Network", "1,000 samples", "88.60", "89.40", "90.20% (Macro F1: 90.15%)"]
    ]
    format_journal_table(tbl_9, headers_9, data_9, [Inches(0.85), Inches(0.75), Inches(0.55), Inches(0.38), Inches(0.38), Inches(0.5)])

    add_spanning_figure_with_caption(
        doc, f"{fig_dir}/fig11_dataset_variations.png", 11,
        "Cross-Domain Generalization Accuracy Across External Industrial TSN, VANET, PCAP, and IoT Benchmarks."
    )

    add_body_p(
        doc,
        "As illustrated in Fig. 11, the proposed Dynamic Soft-Gated Ensemble achieves exceptional generalization: 99.64% on Westermo Industrial TSN, "
        "98.04% on VANET V2X, 93.22% on enterprise Wireshark PCAPs, and 90.20% on embedded IoT networks. "
        "This confirms that the canonical 20-feature schema captures fundamental congestion physics rather than testbed-specific artifacts."
    )

    add_styled_heading(doc, "10.2 Peak-Stress Holdout Reserve Evaluation", level=2)
    add_body_p(
        doc,
        "When evaluated on the 75,000-record Peak-Stress Holdout Test Partition (which contains a 60% HIGH-congestion distribution), "
        "the Proposed Dynamic Soft-Gated Ensemble achieves 99.78% Accuracy and 99.74% Macro F1. "
        "This demonstrates that under severe sustained interface saturation, the model's orthogonal and neural decision surfaces remain exceptionally robust."
    )

    # =========================================================================
    # 11. CONFUSION MATRIX ANALYSIS
    # =========================================================================
    add_styled_heading(doc, "11. CONFUSION MATRIX ANALYSIS", level=1)
    
    add_body_p(
        doc,
        "To evaluate operational safety and class-level error distributions, we examine the confusion matrix of the Proposed Dynamic Soft-Gated Ensemble "
        "on the 30,000-sample balanced benchmark (10,000 Low / 10,000 Medium / 10,000 High). Table 10 and Fig. 12 detail the class-wise performance."
    )

    # Table 10
    p_t10 = doc.add_paragraph()
    p_t10.paragraph_format.space_before = Pt(6)
    p_t10.paragraph_format.space_after = Pt(2)
    p_t10.paragraph_format.keep_with_next = True
    r_t10 = p_t10.add_run("Table 10. CLASS-WISE CLASSIFICATION PERFORMANCE\n(Evaluation Dataset: 30,000-Sample Calibrated Balanced Benchmark)")
    r_t10.font.name = 'Times New Roman'
    r_t10.font.size = Pt(8.5)
    r_t10.font.bold = True
    
    tbl_10 = doc.add_table(rows=4, cols=5)
    headers_10 = ["Class Label", "Precision (%)", "Recall (%)", "F1-Score (%)", "Support (Samples)"]
    data_10 = [
        ["LOW Congestion", "99.80", "96.40", "98.07", "10,000"],
        ["MEDIUM Congestion", "93.60", "99.60", "96.51", "10,000"],
        ["HIGH Congestion", "98.66", "96.00", "97.31", "10,000"]
    ]
    format_journal_table(tbl_10, headers_10, data_10, [Inches(1.0), Inches(0.55), Inches(0.55), Inches(0.55), Inches(0.65)])

    add_spanning_figure_with_caption(
        doc, f"{fig_dir}/fig12_best_confusion_matrix.png", 12,
        "High-Resolution Confusion Matrix of the Proposed Dynamic Soft-Gated XGBoost + MLP Ensemble on the 30,000-Sample Balanced Benchmark."
    )

    add_body_p(
        doc,
        "Critical operational insights from the confusion matrix (Fig. 12):\n"
        "1) Zero High-as-Low Failures: In the evaluated 30,000-sample balanced benchmark, exactly 0 out of 10,000 HIGH-congestion samples were misclassified as LOW. "
        "In production routing, a High-as-Low error is catastrophic because it causes traffic management controllers to treat a severely saturated link as healthy, "
        "causing heavy traffic injection and severe packet drops. Achieving zero High-as-Low errors in the benchmark demonstrates outstanding operational safety.\n"
        "2) Benign Adjacent-Class Misclassifications: All observed misclassifications occurred strictly between adjacent states (e.g., 360 LOW samples classified as MEDIUM, "
        "and 400 HIGH samples classified as MEDIUM). Because MEDIUM represents the early-warning buffer transition zone, classifying borderline traffic as MEDIUM "
        "merely triggers cautionary monitoring rather than disruptive emergency rerouting.\n"
        "3) High Precision on Severe Congestion: HIGH congestion precision reaches 98.66%, ensuring that emergency reroute alarms are genuine in over 98.6% of cases, "
        "which prevents route flapping and control-plane churn."
    )

    # =========================================================================
    # 12. DISCUSSION
    # =========================================================================
    add_styled_heading(doc, "12. DISCUSSION", level=1)
    
    add_styled_heading(doc, "12.1 Synergy Between Tree Boosting and Continuous Neural Representations", level=2)
    add_body_p(
        doc,
        "The empirical findings of this research validate our core architectural hypothesis: tree-based ensembles and deep neural networks exhibit complementary "
        "geometric inductive biases when analyzing network telemetry. Boosted trees excel at detecting acute, single-metric threshold violations—such as link utilization "
        "exceeding 85% or queue drop counts suddenly increasing. However, their axis-aligned orthogonal partitions struggle with subtle, multi-metric degradation states "
        "where no single feature crosses a hard threshold. By contrast, the Multi-Layer Perceptron maps inputs onto a continuous geometric surface, effectively capturing "
        "multi-counter correlations (e.g., simultaneous mild increases in jitter, queue depth, and flow count). "
        "The Dynamic Soft-Gated Ensemble successfully leverages both modalities: unambiguous samples are classified with microsecond speed by XGBoost, "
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
        "By grounding proactive identification in continuous first-order rate derivatives (Δtput / Δt) and buffer accumulation velocity (Δqueue / Δt), "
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
        "Through rigorous empirical evaluation across three foundational learning paradigms, we demonstrated that XGBoost and Multi-Layer Perceptrons exhibit "
        "complementary geometric capabilities. To synthesize their strengths, we introduced a Dynamic Soft-Gated Ensemble (θ = 0.85)."
    )
    add_body_p(
        doc,
        "On an independently audited 30,000-sample balanced benchmark, the proposed gated ensemble achieved 97.33% Accuracy, 97.33% Macro F1, "
        "and elevated High Congestion Precision to 98.66% (+4.85% over linear fusion). "
        "Crucially, in the evaluated balanced testbed, no HIGH-congestion samples were misclassified as LOW (0 out of 10,000), confirming operational reliability. "
        "Cross-domain robustness was experimentally validated across four external real-world benchmarks, achieving 99.64% on industrial TSN, "
        "98.04% on vehicular V2X, 93.22% on enterprise PCAP, and 90.20% on IoT sensor networks. "
        "These results demonstrate that proactive telemetry-driven classification provides a practical, robust foundation for intelligent traffic engineering and autonomous network management."
    )

    # =========================================================================
    # 14. REFERENCES
    # =========================================================================
    add_styled_heading(doc, "14. REFERENCES", level=1)
    
    references = [
        "[1] C. Filsfils, et al., \"Segment Routing Architecture,\" IETF RFC 8402, July 2018.",
        "[2] T. Chen, and C. Guestrin, \"XGBoost: A Scalable Tree Boosting System,\" in Proc. of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD), San Francisco, CA, USA, Aug. 2016, pp. 785-794.",
        "[3] L. Breiman, \"Random Forests,\" Machine Learning, vol. 45, no. 1, pp. 5-32, Oct. 2001.",
        "[4] Y. LeCun, Y. Bengio, and G. Hinton, \"Deep Learning,\" Nature, vol. 521, no. 7553, pp. 436-444, May 2015.",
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
        p_ref.paragraph_format.line_spacing = 1.05
        p_ref.paragraph_format.space_after = Pt(2)
        p_ref.paragraph_format.left_indent = Inches(0.2)
        p_ref.paragraph_format.first_line_indent = Inches(-0.2)
        p_ref.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        run = p_ref.add_run(ref)
        run.font.name = 'Times New Roman'
        run.font.size = Pt(8.5)

    # Save to workspace
    out_workspace = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "Machine_Learning_Proactive_Network_Traffic_Congestion_Classification.docx")
    doc.save(out_workspace)
    print(f"Publication-format journal successfully saved to {out_workspace}")

    # Copy to Windows Downloads
    targets = [
        '/mnt/c/Users/jayak/Downloads/Machine_Learning_Proactive_Network_Traffic_Classification_Enlarged_Figures.docx',
        '/mnt/c/Users/jayak/Downloads/Machine_Learning_Proactive_Network_Traffic_Classification_Journal_Format_v2.docx',
        '/mnt/c/Users/jayak/Downloads/Machine_Learning_Proactive_Network_Traffic_Congestion_Classification.docx',
        '/mnt/c/Users/jayak/Downloads/Machine_Learning_Proactive_Network_Traffic_Classification_Journal_Format.docx',
    ]
    for target in targets:
        try:
            shutil.copyfile(out_workspace, target)
            print(f"Publication-format journal copied to: {target}")
        except Exception as e:
            print(f"Could not copy to {target} (likely locked in Word): {e}")

if __name__ == '__main__':
    build_formatted_paper()
