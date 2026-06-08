import React, { useState, useEffect } from "react";
import { Sparkles, ArrowRight, Activity, TerminalSquare, RefreshCw, Layers, GitMerge, FileCode, CheckCircle2 } from "lucide-react";
import { Hypothesis, SubHypothesis, FeatureDefinition } from "./types";
import { WORKSPACE_PRESETS } from "./data";

export default function App() {
  const [problemStatement, setProblemStatement] = useState<string>(WORKSPACE_PRESETS[0].problemStatement);
  const [isGenerating, setIsGenerating] = useState(false);
  const [apiStatus, setApiStatus] = useState({ status: "sandbox_mode" });

  const [hypotheses, setHypotheses] = useState<Hypothesis[]>([]);
  const [features, setFeatures] = useState<FeatureDefinition[]>([]);

  // Selection states for Cascade
  const [selectedHypId, setSelectedHypId] = useState<string | null>(null);
  const [selectedSubId, setSelectedSubId] = useState<string | null>(null);
  const [selectedSpace, setSelectedSpace] = useState<string | null>(null);
  const [selectedFeatureId, setSelectedFeatureId] = useState<string | null>(null);
  const [codeTab, setCodeTab] = useState<"sql" | "python">("sql");
  const [selectedTables, setSelectedTables] = useState<string[]>([]);

  useEffect(() => {
    fetch("/api/status").then(r => r.json()).then(data => setApiStatus(data)).catch(() => {});
    handleGenerate();
  }, []);

  const handleGenerate = async () => {
    setIsGenerating(true);
    try {
      const response = await fetch("/api/generate-workflow", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ problemStatement }),
      });
      const data = await response.json();
      setHypotheses(data.hypotheses || []);
      setFeatures(data.features || []);
      setSelectedTables(data.selectedTables || []);

      // Auto-select first paths
      const firstHyp = data.hypotheses?.[0];
      if (firstHyp) {
        setSelectedHypId(firstHyp.id);
        const firstSub = firstHyp.subHypotheses?.[0];
        if (firstSub) {
          setSelectedSubId(firstSub.id);
          const featsForSub = data.features?.filter((f: any) => f.subHypothesisId === firstSub.id) || [];
          if (featsForSub.length > 0) {
            setSelectedSpace(featsForSub[0].category);
            setSelectedFeatureId(featsForSub[0].id);
          }
        }
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsGenerating(false);
    }
  };

  // Derived state for the cascade levels
  const activeHyp = hypotheses.find(h => h.id === selectedHypId);
  const subHypotheses = activeHyp?.subHypotheses || [];
  const activeSub = subHypotheses.find(sh => sh.id === selectedSubId);
  
  const allSubFeatures = features.filter(f => f.subHypothesisId === selectedSubId);
  const spaces = Array.from(new Set(allSubFeatures.map(f => f.category)));
  
  const spaceFeatures = allSubFeatures.filter(f => f.category === selectedSpace);
  const activeFeature = features.find(f => f.id === selectedFeatureId);

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col font-sans selection:bg-blue-600 selection:text-white">
      {/* Header bar */}
      <header className="h-16 border-b border-zinc-900 bg-zinc-950 px-8 flex items-center justify-between shrink-0 sticky top-0 z-10">
        <div className="flex items-center gap-6">
          <div className="text-2xl font-black tracking-tighter text-blue-500">
            AGENTIC<span className="text-zinc-500">.FE</span>
          </div>
          <div className="hidden sm:flex border border-zinc-800 bg-zinc-900/50 px-3 py-1 text-[10px] font-bold uppercase tracking-widest rounded text-zinc-400">
            End-to-End Design Workflow
          </div>
        </div>
        <div className="flex items-center gap-2 px-3 py-1.5 rounded bg-zinc-950 border border-zinc-800">
          <span className={`w-2 h-2 rounded-full ${apiStatus.status === "configured" ? "bg-emerald-500" : "bg-amber-500"}`}></span>
          <span className="text-[10px] font-black uppercase text-zinc-500">
            {apiStatus.status === "configured" ? "LIVE MODEL" : "DEMO SANDBOX"}
          </span>
        </div>
      </header>

      {/* Main Cascade Workspace */}
      <main className="flex-1 flex flex-col max-w-7xl mx-auto w-full p-6 lg:p-10 gap-10">
        
        {/* 00. Context Layer */}
        <div className="space-y-4">
          <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-blue-500">Problem Space Input</div>
          <div className="flex gap-4">
            <textarea
              className="flex-1 bg-zinc-900/40 border border-zinc-800 p-4 rounded text-sm sm:text-lg focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 resize-none font-medium leading-relaxed shadow-inner"
              rows={3}
              value={problemStatement}
              onChange={(e) => setProblemStatement(e.target.value)}
            />
            <button
              onClick={handleGenerate}
              disabled={isGenerating}
              className={`px-6 rounded font-black text-xs uppercase tracking-widest flex items-center justify-center gap-2 transition-all shadow-lg ${
                isGenerating ? "bg-zinc-800 text-zinc-500 cursor-not-allowed" : "bg-blue-600 hover:bg-blue-500 text-white"
              }`}
            >
              {isGenerating ? <RefreshCw className="h-5 w-5 animate-spin" /> : "Run Engine"}
            </button>
          </div>
          <div className="text-[10px] uppercase font-bold text-zinc-600 flex gap-4">
            <span>Targetting Tables: {selectedTables.length > 0 ? selectedTables.join(", ").toUpperCase() : "ISO-8583_AUTH_STREAM, VISA_TC40_DISPUTES"}</span>
          </div>
        </div>

        {hypotheses.length > 0 && (
          <div className="flex flex-col gap-10 opacity-100 transition-opacity animate-in fade-in duration-700">
            
            {/* 01. Hypothesis Layer */}
            <div className="space-y-4">
              <div className="flex items-center gap-2 border-b border-zinc-800 pb-2">
                <span className="text-xl font-display font-black text-blue-500 leading-none">01</span>
                <span className="text-sm font-bold uppercase tracking-widest text-zinc-300">Hypotheses Space</span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {hypotheses.map(hyp => (
                  <button
                    key={hyp.id}
                    onClick={() => {
                      setSelectedHypId(hyp.id);
                      setSelectedSubId(hyp.subHypotheses?.[0]?.id || null);
                      setSelectedSpace(null);
                      setSelectedFeatureId(null);
                    }}
                    className={`text-left p-5 rounded border transition-all relative ${
                      selectedHypId === hyp.id
                        ? "bg-blue-950/20 border-blue-500/50 ring-1 ring-blue-500/20 shadow-[0_0_15px_rgba(59,130,246,0.1)]"
                        : "bg-zinc-900/30 border-zinc-800 hover:border-zinc-700"
                    }`}
                  >
                    <div className="flex justify-between items-start mb-2">
                      <div className="font-mono text-xs font-bold text-blue-400">{hyp.id.toUpperCase()}</div>
                      <div className="text-[9px] font-bold border border-zinc-700/[0.8] px-1.5 py-0.5 rounded uppercase text-zinc-400 bg-zinc-950">
                        {hyp.confidenceScore}% Conf
                      </div>
                    </div>
                    <div className="text-sm font-black mb-2 text-zinc-100">{hyp.title}</div>
                    <p className="text-xs text-zinc-500 leading-relaxed font-medium line-clamp-3">
                      {hyp.description}
                    </p>
                  </button>
                ))}
              </div>
            </div>

            {/* 02. Sub-Hypothesis Layer */}
            {subHypotheses.length > 0 && (
              <div className="space-y-4 animate-in fade-in slide-in-from-top-4 duration-500 relative">
                <div className="absolute -top-10 left-[4%] h-10 border-l border-zinc-800 border-dashed"></div>
                <div className="flex items-center gap-2 border-b border-zinc-800 pb-2">
                  <span className="text-xl font-display font-black text-blue-500 leading-none">02</span>
                  <span className="text-sm font-bold uppercase tracking-widest text-zinc-300">Sub-Hypotheses</span>
                  <ArrowRight className="h-4 w-4 text-zinc-600 ml-2" />
                  <span className="text-[10px] font-mono font-bold text-zinc-500">{activeHyp?.id.toUpperCase()}</span>
                </div>
                
                <div className="flex flex-col gap-3">
                  {subHypotheses.map(sh => (
                    <button
                      key={sh.id}
                      onClick={() => {
                        setSelectedSubId(sh.id);
                        const feats = features.filter(f => f.subHypothesisId === sh.id);
                        if (feats.length > 0) {
                          setSelectedSpace(feats[0].category);
                          setSelectedFeatureId(feats[0].id);
                        } else {
                          setSelectedSpace(null);
                          setSelectedFeatureId(null);
                        }
                      }}
                      className={`text-left p-4 rounded border transition-all flex flex-col md:flex-row md:items-center gap-4 ${
                        selectedSubId === sh.id
                          ? "bg-zinc-900 border-zinc-700 shadow-md"
                          : "bg-zinc-950 border-zinc-800 opacity-60 hover:opacity-100"
                      }`}
                    >
                      <div className="flex-1">
                        <div className="text-xs font-bold text-zinc-200 mb-1">{sh.title}</div>
                        <div className="text-[11px] text-zinc-500 italic">"{sh.description}"</div>
                      </div>
                      <div className="hidden md:block w-px h-8 bg-zinc-800"></div>
                      <div className="flex-1 text-[11px] text-zinc-400">
                        <span className="font-bold text-zinc-600 uppercase text-[9px] block mb-1">Structural Rationale</span>
                        {sh.rationale}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* 03 & 04. Feature Spaces & Feature extraction grid */}
            {spaces.length > 0 && selectedSubId && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 animate-in fade-in slide-in-from-top-4 duration-500 relative">
                <div className="absolute -top-10 left-[4%] h-10 border-l border-zinc-800 border-dashed"></div>
                
                {/* 03. Feature Spaces Sidebar */}
                <div className="lg:col-span-3 space-y-4">
                  <div className="flex items-center gap-2 border-b border-zinc-800 pb-2">
                    <span className="text-xl font-display font-black text-blue-500 leading-none">03</span>
                    <span className="text-sm font-bold uppercase tracking-widest text-zinc-300">Feature Space</span>
                  </div>
                  
                  <div className="flex flex-col gap-2">
                    {spaces.map(spaceStr => (
                      <button
                        key={spaceStr}
                        onClick={() => {
                          setSelectedSpace(spaceStr);
                          const feats = allSubFeatures.filter(f => f.category === spaceStr);
                          if (feats.length > 0) setSelectedFeatureId(feats[0].id);
                        }}
                        className={`text-left p-4 rounded border transition-all ${
                          selectedSpace === spaceStr
                            ? "bg-blue-950/30 border-blue-900 ring-1 ring-blue-500/20"
                            : "bg-zinc-950 border-zinc-800 hover:bg-zinc-900"
                        }`}
                      >
                        <div className="font-bold text-sm tracking-tight text-zinc-200 mb-1">{spaceStr}</div>
                        <div className="text-[10px] font-mono text-zinc-500">
                          {allSubFeatures.filter(f => f.category === spaceStr).length} Features extracted
                        </div>
                      </button>
                    ))}
                  </div>
                </div>

                {/* 04. Extracted Features List & Code */}
                <div className="lg:col-span-9 space-y-4">
                  <div className="flex items-center gap-2 border-b border-zinc-800 pb-2">
                    <span className="text-xl font-display font-black text-blue-500 leading-none">04</span>
                    <span className="text-sm font-bold uppercase tracking-widest text-zinc-300">Extracted Features</span>
                    <ArrowRight className="h-4 w-4 text-zinc-600 ml-2" />
                    <span className="text-[10px] font-mono font-bold text-zinc-500">{selectedSpace?.toUpperCase()}</span>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 mb-6">
                    {spaceFeatures.map(feat => (
                      <button
                        key={feat.id}
                        onClick={() => setSelectedFeatureId(feat.id)}
                        className={`text-left p-3 rounded border transition-all ${
                          selectedFeatureId === feat.id
                            ? "bg-zinc-800 border-zinc-600 text-white"
                            : "bg-zinc-900/40 border-zinc-800 text-zinc-400 hover:bg-zinc-900"
                        }`}
                      >
                        <div className="font-mono text-[11px] font-bold mb-1 truncate">{feat.name}</div>
                        <div className="text-[10px] line-clamp-2 leading-relaxed opacity-80">{feat.rationale}</div>
                      </button>
                    ))}
                  </div>

                  {/* Active Feature Deep Dive */}
                  {activeFeature && (
                    <div className="bg-zinc-900/60 rounded border border-zinc-800 overflow-hidden flex flex-col slide-in-from-bottom-2 animate-in duration-300">
                      <div className="flex justify-between items-center bg-zinc-950 px-4 py-3 border-b border-zinc-800">
                        <div className="flex gap-4">
                          <button
                            onClick={() => setCodeTab("sql")}
                            className={`text-xs font-mono font-bold uppercase tracking-widest ${codeTab === "sql" ? "text-blue-400" : "text-zinc-600 hover:text-zinc-400"}`}
                          >
                            SQL Synthesis
                          </button>
                          <button
                            onClick={() => setCodeTab("python")}
                            className={`text-xs font-mono font-bold uppercase tracking-widest ${codeTab === "python" ? "text-emerald-400" : "text-zinc-600 hover:text-zinc-400"}`}
                          >
                            Python Core
                          </button>
                        </div>
                        <div className="hidden sm:flex items-center gap-1.5 text-[9px] uppercase font-black text-zinc-500">
                          <CheckCircle2 className="h-3 w-3 text-emerald-500" /> Validation Passed
                        </div>
                      </div>

                      <div className="p-4 bg-[url('https://www.transparenttextures.com/patterns/cubes.png')] overflow-x-auto">
                        <pre className="font-mono text-xs text-zinc-300 leading-relaxed drop-shadow-md">
                          <code>{codeTab === "sql" ? activeFeature.sqlDefinition : activeFeature.pythonDefinition}</code>
                        </pre>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-3 bg-zinc-950 border-t border-zinc-800 divide-y sm:divide-y-0 sm:divide-x divide-zinc-800 text-[11px]">
                        <div className="p-3">
                          <div className="text-[9px] uppercase font-bold text-zinc-600 mb-1">Leakage Constraint</div>
                          <div className="text-zinc-300">{activeFeature.harnessChecks.leakageCheck}</div>
                        </div>
                        <div className="p-3">
                          <div className="text-[9px] uppercase font-bold text-zinc-600 mb-1">Index Profile</div>
                          <div className="text-zinc-300">{activeFeature.harnessChecks.indexRequired}</div>
                        </div>
                        <div className="p-3">
                          <div className="text-[9px] uppercase font-bold text-zinc-600 mb-1">Computational Load</div>
                          <div className="text-zinc-300">{activeFeature.harnessChecks.computingIntensity}</div>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
