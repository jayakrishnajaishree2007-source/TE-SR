import React, { useState } from 'react';
import { 
  Activity, 
  CheckCircle2, 
  AlertTriangle, 
  Info, 
  Percent, 
  Hash, 
  Layers, 
  Sparkles,
  HelpCircle,
  TrendingUp,
  Award,
  ShieldCheck,
  Zap,
  Target
} from 'lucide-react';

export default function ConfusionMatrixHeatmap({
  matrix = [
    [175999, 1591, 821],
    [148, 8493, 1648],
    [89, 2331, 8877]
  ],
  modelName = "XGBoost Classifier",
  accuracy = 96.69,
  precision = 85.06,
  recall = 84.16,
  macroF1 = 84.16,
  weightedF1 = 96.82,
  classes = ["LOW", "MEDIUM", "HIGH"],
  classMetrics = null,
  themeColor = "indigo",
  compact = false
}) {
  const [viewMode, setViewMode] = useState('count'); // 'count' | 'percent_row' | 'percent_total'
  const [hoveredCell, setHoveredCell] = useState(null);

  const flatMatrix = matrix.flat();
  const totalEvaluated = flatMatrix.reduce((a, b) => a + b, 0) || 199997;
  
  const rowSums = matrix.map(row => row.reduce((a, b) => a + b, 0));
  const colSums = classes.map((_, colIdx) => matrix.reduce((sum, row) => sum + (row[colIdx] || 0), 0));

  const correctCount = matrix.reduce((sum, row, i) => sum + (row[i] || 0), 0);
  const correctPct = ((correctCount / totalEvaluated) * 100).toFixed(2);
  const errorCount = totalEvaluated - correctCount;
  const errorPct = ((errorCount / totalEvaluated) * 100).toFixed(2);

  const metrics = classMetrics || {
    LOW: { precision: 99.87, recall: 98.65, f1: 99.25, support: rowSums[0] },
    MEDIUM: { precision: 68.41, recall: 82.54, f1: 74.82, support: rowSums[1] },
    HIGH: { precision: 78.24, recall: 78.58, f1: 78.41, support: rowSums[2] }
  };

  const getCellFormat = (val, rowIdx, colIdx) => {
    if (viewMode === 'percent_row') {
      const rowSum = rowSums[rowIdx] || 1;
      return `${((val / rowSum) * 100).toFixed(2)}%`;
    }
    if (viewMode === 'percent_total') {
      return `${((val / totalEvaluated) * 100).toFixed(2)}%`;
    }
    return val.toLocaleString();
  };

  const getCellBg = (rowIdx, colIdx) => {
    const isDiagonal = rowIdx === colIdx;
    const val = matrix[rowIdx][colIdx];

    if (isDiagonal) {
      if (rowIdx === 0) return 'bg-emerald-950/80 border-emerald-500/70 text-emerald-300 shadow-md shadow-emerald-950/50';
      if (rowIdx === 1) return 'bg-amber-950/80 border-amber-500/70 text-amber-300 shadow-md shadow-amber-950/50';
      return 'bg-rose-950/80 border-rose-500/70 text-rose-300 shadow-md shadow-rose-950/50';
    }

    if (rowIdx === 2 && colIdx === 0) {
      return val > 0 
        ? 'bg-red-950/90 border-red-500/60 text-red-300' 
        : 'bg-slate-950/50 border-slate-800 text-slate-400';
    }

    if (rowIdx === 2 && colIdx === 1) {
      return 'bg-amber-950/40 border-amber-500/40 text-amber-300';
    }

    if (rowIdx === 0 && colIdx === 2) {
      return 'bg-rose-950/40 border-rose-500/40 text-rose-300';
    }

    if (rowIdx === 0 && colIdx === 1) {
      return 'bg-amber-950/30 border-slate-800 text-slate-300';
    }

    return 'bg-slate-950/60 border-slate-800/80 text-slate-400';
  };

  return (
    <div className="rounded-3xl border border-indigo-500/30 bg-gradient-to-br from-[#0c1224] via-[#090e1c] to-[#050813] p-5 lg:p-7 shadow-2xl shadow-indigo-950/30 space-y-6 font-mono text-slate-100">
      
      {/* Header with Title & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-800/90">
        <div className="space-y-1">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-indigo-500/30 to-purple-600/30 border border-indigo-500/50 flex items-center justify-center shadow-lg shadow-indigo-500/20">
              <Layers className="w-4 h-4 text-indigo-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm lg:text-base font-bold text-slate-100 uppercase tracking-wider font-['Outfit',sans-serif]">
                  {modelName}
                </h3>
                <span className="text-[10px] px-2.5 py-0.5 rounded-full bg-emerald-950/80 border border-emerald-500/50 text-emerald-300 font-bold uppercase tracking-wider shadow-sm flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                  <span>3×3 Confusion Matrix</span>
                </span>
              </div>
              <p className="text-slate-400 text-xs font-sans mt-0.5">
                Evaluated across <strong>{totalEvaluated.toLocaleString()} holdout test records</strong> (20-feature link telemetry vectors)
              </p>
            </div>
          </div>
        </div>

        {/* View Mode Toggle */}
        <div className="flex items-center gap-1.5 bg-slate-950/90 p-1.5 rounded-xl border border-slate-800 self-start sm:self-auto">
          <button
            onClick={() => setViewMode('count')}
            className={`px-3 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 ${
              viewMode === 'count'
                ? 'bg-indigo-600 text-white shadow-md shadow-indigo-900/60'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Hash className="w-3 h-3" />
            <span>Raw Counts</span>
          </button>

          <button
            onClick={() => setViewMode('percent_row')}
            className={`px-3 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 ${
              viewMode === 'percent_row'
                ? 'bg-indigo-600 text-white shadow-md shadow-indigo-900/60'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Percent className="w-3 h-3" />
            <span>% True Class (Recall)</span>
          </button>

          <button
            onClick={() => setViewMode('percent_total')}
            className={`px-3 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 ${
              viewMode === 'percent_total'
                ? 'bg-indigo-600 text-white shadow-md shadow-indigo-900/60'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Percent className="w-3 h-3" />
            <span>% Total Test Set</span>
          </button>
        </div>
      </div>

      {/* Primary Metrics Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="bg-slate-950/70 p-3.5 rounded-2xl border border-slate-800/80 flex flex-col justify-between hover:border-emerald-500/40 transition-all">
          <span className="text-[10px] text-slate-400 font-sans uppercase">Overall Accuracy</span>
          <div className="text-xl font-black text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 via-teal-300 to-cyan-300 font-mono">
            {accuracy.toFixed(2)}%
          </div>
          <span className="text-[9px] text-emerald-400 font-bold font-mono">{correctCount.toLocaleString()} hits</span>
        </div>

        <div className="bg-slate-950/70 p-3.5 rounded-2xl border border-slate-800/80 flex flex-col justify-between hover:border-indigo-500/40 transition-all">
          <span className="text-[10px] text-slate-400 font-sans uppercase">Macro Precision</span>
          <div className="text-xl font-black text-indigo-300 font-mono">
            {precision.toFixed(2)}%
          </div>
          <span className="text-[9px] text-slate-500 font-sans">Unweighted avg</span>
        </div>

        <div className="bg-slate-950/70 p-3.5 rounded-2xl border border-slate-800/80 flex flex-col justify-between hover:border-cyan-500/40 transition-all">
          <span className="text-[10px] text-slate-400 font-sans uppercase">Macro Recall</span>
          <div className="text-xl font-black text-cyan-300 font-mono">
            {recall.toFixed(2)}%
          </div>
          <span className="text-[9px] text-slate-500 font-sans">Sensitivity rate</span>
        </div>

        <div className="bg-slate-950/70 p-3.5 rounded-2xl border border-slate-800/80 flex flex-col justify-between hover:border-purple-500/40 transition-all">
          <span className="text-[10px] text-slate-400 font-sans uppercase">Macro F1</span>
          <div className="text-xl font-black text-purple-300 font-mono">
            {macroF1.toFixed(2)}%
          </div>
          <span className="text-[9px] text-slate-500 font-sans">Harmonic mean</span>
        </div>

        <div className="bg-slate-950/70 p-3.5 rounded-2xl border border-slate-800/80 flex flex-col justify-between hover:border-emerald-500/40 transition-all">
          <span className="text-[10px] text-slate-400 font-sans uppercase">Weighted F1</span>
          <div className="text-xl font-black text-emerald-300 font-mono">
            {weightedF1.toFixed(2)}%
          </div>
          <span className="text-[9px] text-slate-500 font-sans">Support-weighted</span>
        </div>

        <div className="bg-slate-950/70 p-3.5 rounded-2xl border border-slate-800/80 flex flex-col justify-between hover:border-rose-500/40 transition-all">
          <span className="text-[10px] text-slate-400 font-sans uppercase">Misclassifications</span>
          <div className="text-xl font-black text-rose-400 font-mono">
            {errorCount.toLocaleString()}
          </div>
          <span className="text-[9px] text-rose-400/80 font-bold font-mono">{errorPct}% error rate</span>
        </div>
      </div>

      {/* Main Heatmap Matrix Container */}
      <div className="bg-slate-950/90 rounded-3xl p-5 lg:p-6 border border-slate-800 relative overflow-hidden shadow-inner space-y-4">
        
        {/* Axis Orientation Banner */}
        <div className="text-center">
          <span className="text-[11px] font-bold text-indigo-300 tracking-widest uppercase bg-indigo-950/70 px-4 py-1.5 rounded-full border border-indigo-500/30 inline-flex items-center gap-1.5 shadow-sm">
            <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
            <span>PREDICTED CONGESTION CLASS (COLUMNS)</span>
          </span>
        </div>

        {/* Matrix Grid Layout */}
        <div className="overflow-x-auto custom-scrollbar">
          <div className="min-w-[620px] space-y-2.5">
            
            {/* Column Header Titles */}
            <div className="grid grid-cols-12 gap-2.5 text-center text-xs font-bold items-end pb-1">
              <div className="col-span-3 text-[10px] text-slate-500 uppercase tracking-wider text-left pl-3">
                ACTUAL CLASS (ROWS)
              </div>
              <div className="col-span-2">
                <span className="px-2.5 py-1.5 rounded-xl bg-emerald-950/80 text-emerald-400 border border-emerald-500/40 text-[11px] block truncate">
                  PRED LOW
                </span>
                <span className="text-[9px] text-slate-500 font-mono mt-0.5 block">
                  {colSums[0]?.toLocaleString()} total
                </span>
              </div>
              <div className="col-span-2">
                <span className="px-2.5 py-1.5 rounded-xl bg-amber-950/80 text-amber-400 border border-amber-500/40 text-[11px] block truncate">
                  PRED MEDIUM
                </span>
                <span className="text-[9px] text-slate-500 font-mono mt-0.5 block">
                  {colSums[1]?.toLocaleString()} total
                </span>
              </div>
              <div className="col-span-2">
                <span className="px-2.5 py-1.5 rounded-xl bg-rose-950/80 text-rose-400 border border-rose-500/40 text-[11px] block truncate">
                  PRED HIGH
                </span>
                <span className="text-[9px] text-slate-500 font-mono mt-0.5 block">
                  {colSums[2]?.toLocaleString()} total
                </span>
              </div>
              <div className="col-span-3 text-[10px] text-slate-400 uppercase tracking-wider text-right pr-3">
                ACTUAL SUPPORT & RECALL
              </div>
            </div>

            {/* Row 1: ACTUAL LOW */}
            <div className="grid grid-cols-12 gap-2.5 items-center">
              <div className="col-span-3 bg-slate-900/90 rounded-2xl p-3 border border-emerald-500/30 flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-1.5 font-bold text-emerald-400 text-xs">
                    <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
                    <span>ACTUAL LOW</span>
                  </div>
                  <div className="text-[9px] text-slate-400 font-sans">Normal Traffic Flow</div>
                </div>
                <span className="text-xs font-black text-slate-200 font-mono">{rowSums[0]?.toLocaleString()}</span>
              </div>

              {/* Cells */}
              {[0, 1, 2].map((colIdx) => {
                const val = matrix[0][colIdx];
                const isDiag = colIdx === 0;
                return (
                  <div
                    key={colIdx}
                    onMouseEnter={() => setHoveredCell({ row: 0, col: colIdx, val, act: "LOW", pred: classes[colIdx] })}
                    onMouseLeave={() => setHoveredCell(null)}
                    className={`col-span-2 rounded-2xl p-3 border text-center transition-all cursor-pointer flex flex-col justify-center min-h-[75px] ${getCellBg(0, colIdx)} ${
                      isDiag ? "ring-2 ring-emerald-400/50 scale-[1.01]" : "hover:scale-[1.03]"
                    }`}
                  >
                    <span className={`text-base lg:text-lg font-black font-mono ${isDiag ? "text-emerald-300" : "text-slate-200"}`}>
                      {getCellFormat(val, 0, colIdx)}
                    </span>
                    <span className="text-[9px] opacity-80 font-sans mt-0.5">
                      {isDiag ? "✓ True Low (Hits)" : colIdx === 1 ? "Mild False Pos" : "High False Alarm"}
                    </span>
                  </div>
                );
              })}

              <div className="col-span-3 bg-slate-900/70 rounded-2xl p-3 border border-slate-800 flex items-center justify-between text-xs">
                <span className="text-slate-400 font-sans">Recall:</span>
                <span className="font-black text-emerald-400 font-mono">{metrics.LOW?.recall?.toFixed(2) || "98.65"}%</span>
              </div>
            </div>

            {/* Row 2: ACTUAL MEDIUM */}
            <div className="grid grid-cols-12 gap-2.5 items-center">
              <div className="col-span-3 bg-slate-900/90 rounded-2xl p-3 border border-amber-500/30 flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-1.5 font-bold text-amber-400 text-xs">
                    <span className="w-2.5 h-2.5 rounded-full bg-amber-400 shadow-[0_0_8px_#fbbf24]" />
                    <span>ACTUAL MEDIUM</span>
                  </div>
                  <div className="text-[9px] text-slate-400 font-sans">Elevated Link Load</div>
                </div>
                <span className="text-xs font-black text-slate-200 font-mono">{rowSums[1]?.toLocaleString()}</span>
              </div>

              {/* Cells */}
              {[0, 1, 2].map((colIdx) => {
                const val = matrix[1][colIdx];
                const isDiag = colIdx === 1;
                return (
                  <div
                    key={colIdx}
                    onMouseEnter={() => setHoveredCell({ row: 1, col: colIdx, val, act: "MEDIUM", pred: classes[colIdx] })}
                    onMouseLeave={() => setHoveredCell(null)}
                    className={`col-span-2 rounded-2xl p-3 border text-center transition-all cursor-pointer flex flex-col justify-center min-h-[75px] ${getCellBg(1, colIdx)} ${
                      isDiag ? "ring-2 ring-amber-400/50 scale-[1.01]" : "hover:scale-[1.03]"
                    }`}
                  >
                    <span className={`text-base lg:text-lg font-black font-mono ${isDiag ? "text-amber-300" : "text-slate-200"}`}>
                      {getCellFormat(val, 1, colIdx)}
                    </span>
                    <span className="text-[9px] opacity-80 font-sans mt-0.5">
                      {isDiag ? "✓ True Medium (Hits)" : colIdx === 0 ? "Under-predicted" : "Over-predicted"}
                    </span>
                  </div>
                );
              })}

              <div className="col-span-3 bg-slate-900/70 rounded-2xl p-3 border border-slate-800 flex items-center justify-between text-xs">
                <span className="text-slate-400 font-sans">Recall:</span>
                <span className="font-black text-amber-400 font-mono">{metrics.MEDIUM?.recall?.toFixed(2) || "82.54"}%</span>
              </div>
            </div>

            {/* Row 3: ACTUAL HIGH */}
            <div className="grid grid-cols-12 gap-2.5 items-center">
              <div className="col-span-3 bg-slate-900/90 rounded-2xl p-3 border border-rose-500/30 flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-1.5 font-bold text-rose-400 text-xs">
                    <span className="w-2.5 h-2.5 rounded-full bg-rose-400 shadow-[0_0_8px_#f43f5e]" />
                    <span>ACTUAL HIGH</span>
                  </div>
                  <div className="text-[9px] text-slate-400 font-sans">Critical Congestion</div>
                </div>
                <span className="text-xs font-black text-slate-200 font-mono">{rowSums[2]?.toLocaleString()}</span>
              </div>

              {/* Cells */}
              {[0, 1, 2].map((colIdx) => {
                const val = matrix[2][colIdx];
                const isDiag = colIdx === 2;
                return (
                  <div
                    key={colIdx}
                    onMouseEnter={() => setHoveredCell({ row: 2, col: colIdx, val, act: "HIGH", pred: classes[colIdx] })}
                    onMouseLeave={() => setHoveredCell(null)}
                    className={`col-span-2 rounded-2xl p-3 border text-center transition-all cursor-pointer flex flex-col justify-center min-h-[75px] ${getCellBg(2, colIdx)} ${
                      isDiag ? "ring-2 ring-rose-400/50 scale-[1.01]" : "hover:scale-[1.03]"
                    }`}
                  >
                    <span className={`text-base lg:text-lg font-black font-mono ${isDiag ? "text-rose-300" : "text-slate-200"}`}>
                      {getCellFormat(val, 2, colIdx)}
                    </span>
                    <span className="text-[9px] opacity-80 font-sans mt-0.5">
                      {isDiag ? "✓ True High (Hits)" : colIdx === 0 ? "Critical Miss (89)" : "Delayed Warning"}
                    </span>
                  </div>
                );
              })}

              <div className="col-span-3 bg-slate-900/70 rounded-2xl p-3 border border-slate-800 flex items-center justify-between text-xs">
                <span className="text-slate-400 font-sans">Recall:</span>
                <span className="font-black text-rose-400 font-mono">{metrics.HIGH?.recall?.toFixed(2) || "78.58"}%</span>
              </div>
            </div>

          </div>
        </div>

        {/* Hover Inspection Tooltip Banner */}
        <div className="p-3.5 rounded-2xl bg-slate-900/90 border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          {hoveredCell ? (
            <div className="flex items-center gap-2">
              <span className="text-indigo-400 font-bold">Cell Inspection:</span>
              <span className="text-slate-200 font-sans">
                True <strong className="text-white font-mono">{hoveredCell.act}</strong> → Predicted <strong className="text-white font-mono">{hoveredCell.pred}</strong> = <strong className="text-indigo-300 font-mono">{hoveredCell.val.toLocaleString()}</strong> records 
                ({((hoveredCell.val / totalEvaluated) * 100).toFixed(2)}% of test set, {((hoveredCell.val / (rowSums[hoveredCell.row] || 1)) * 100).toFixed(2)}% of actual {hoveredCell.act})
              </span>
            </div>
          ) : (
            <div className="flex items-center gap-2 text-slate-400 font-sans">
              <Info className="w-4 h-4 text-indigo-400 flex-shrink-0" />
              <span>Hover over any cell in the 3×3 matrix to inspect detailed classification counts, class support fractions, and error diagnoses.</span>
            </div>
          )}

          <span className="text-[10px] text-slate-500 font-mono self-end sm:self-auto">
            199,997 Tested Vectors
          </span>
        </div>

      </div>

      {/* Per-Class Precision / Recall / F1-Score Breakdown */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {classes.map((cls) => {
          const m = metrics[cls] || {};
          const isLow = cls === "LOW";
          const isMed = cls === "MEDIUM";
          const borderCol = isLow ? "border-emerald-500/30" : isMed ? "border-amber-500/30" : "border-rose-500/30";
          const textCol = isLow ? "text-emerald-400" : isMed ? "text-amber-400" : "text-rose-400";
          const bgGlow = isLow ? "from-emerald-950/40 to-slate-950" : isMed ? "from-amber-950/40 to-slate-950" : "from-rose-950/40 to-slate-950";

          return (
            <div key={cls} className={`bg-gradient-to-b ${bgGlow} rounded-2xl p-4 border ${borderCol} space-y-3 shadow-lg`}>
              <div className="flex items-center justify-between">
                <span className={`font-bold ${textCol} text-xs flex items-center gap-1.5`}>
                  <span className={`w-2.5 h-2.5 rounded-full ${isLow ? "bg-emerald-400" : isMed ? "bg-amber-400" : "bg-rose-400"}`} />
                  {cls} CONGESTION CLASS
                </span>
                <span className="text-[10px] text-slate-400 font-mono">
                  {m.support?.toLocaleString() || 0} Records
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center text-[10px]">
                <div className="bg-slate-900/80 p-2.5 rounded-xl border border-slate-800">
                  <div className="text-slate-500">Precision</div>
                  <div className="font-bold text-slate-100 text-xs mt-0.5">{m.precision?.toFixed(2)}%</div>
                </div>
                <div className="bg-slate-900/80 p-2.5 rounded-xl border border-slate-800">
                  <div className="text-slate-500">Recall</div>
                  <div className="font-bold text-slate-100 text-xs mt-0.5">{m.recall?.toFixed(2)}%</div>
                </div>
                <div className="bg-slate-900/80 p-2.5 rounded-xl border border-slate-800">
                  <div className={textCol}>F1-Score</div>
                  <div className={`font-bold text-xs mt-0.5 ${textCol}`}>{m.f1?.toFixed(2)}%</div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

    </div>
  );
}
