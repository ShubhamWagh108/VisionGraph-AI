import React, { useState } from 'react';
import { Sliders, Database, Save } from 'lucide-react';

export const SettingsPage: React.FC = () => {
  const [textModel, setTextModel] = useState('BAAI/bge-m3');
  const [visualModel, setVisualModel] = useState('jinaai/jina-clip-v2');
  const [wText, setWText] = useState(1.0);
  const [wTable, setWTable] = useState(1.5);
  const [wVisual, setWVisual] = useState(1.2);
  const [saved, setSaved] = useState(false);

  const handleSave = () => {
    setSaved(true);
    setTimeout(() => setSaved(false), 3000);
  };

  return (
    <div className="p-10 max-w-4xl mx-auto w-full space-y-10 select-none">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-foreground">Retrieval Configuration</h1>
        <p className="text-xs text-muted-foreground/80 mt-1">Configure active EmbeddingFactory encoders and wRRF multimodal weights.</p>
      </div>

      {/* Embedding Factory Section */}
      <div className="bg-white/[0.02] p-8 rounded-2xl border border-white/[0.05] shadow-sm space-y-6">
        <div className="flex items-center gap-2.5 border-b border-white/[0.04] pb-4">
          <Database className="w-4 h-4 text-primary opacity-80" />
          <span className="text-xs font-semibold text-foreground tracking-tight">Embedding Encoders</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
          <div>
            <label className="block text-xs font-medium text-muted-foreground/80 mb-2.5">Primary Text Encoder</label>
            <select
              value={textModel}
              onChange={(e) => setTextModel(e.target.value)}
              className="w-full p-3 rounded-xl bg-white/[0.03] hover:bg-white/[0.05] border border-white/[0.06] text-xs text-foreground font-mono focus:outline-none focus:border-primary/50 transition-all"
            >
              <option value="BAAI/bge-m3" className="bg-[#0e1017]">BAAI/bge-m3 (Dense 1024d + Sparse)</option>
              <option value="all-MiniLM-L6-v2" className="bg-[#0e1017]">all-MiniLM-L6-v2 (Lightweight 384d)</option>
              <option value="text-embedding-3-large" className="bg-[#0e1017]">OpenAI text-embedding-3-large</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-muted-foreground/80 mb-2.5">Visual & Diagram Encoder</label>
            <select
              value={visualModel}
              onChange={(e) => setVisualModel(e.target.value)}
              className="w-full p-3 rounded-xl bg-white/[0.03] hover:bg-white/[0.05] border border-white/[0.06] text-xs text-foreground font-mono focus:outline-none focus:border-primary/50 transition-all"
            >
              <option value="jinaai/jina-clip-v2" className="bg-[#0e1017]">jinaai/jina-clip-v2 (Multimodal Alignment)</option>
              <option value="openai/clip-vit-base-patch32" className="bg-[#0e1017]">OpenAI CLIP ViT-B/32</option>
            </select>
          </div>
        </div>
      </div>

      {/* wRRF Weights Section */}
      <div className="bg-white/[0.02] p-8 rounded-2xl border border-white/[0.05] shadow-sm space-y-6">
        <div className="flex items-center gap-2.5 border-b border-white/[0.04] pb-4">
          <Sliders className="w-4 h-4 text-purple-400 opacity-80" />
          <span className="text-xs font-semibold text-foreground tracking-tight">Weighted Reciprocal Rank Fusion (wRRF) Defaults</span>
        </div>

        <div className="space-y-6">
          <div>
            <div className="flex justify-between text-xs mb-2">
              <span className="font-medium text-foreground">Text Modality Weight (w_text)</span>
              <span className="font-mono text-primary font-semibold">{wText.toFixed(1)}x</span>
            </div>
            <input
              type="range" min="0.5" max="3.0" step="0.1" value={wText}
              onChange={(e) => setWText(parseFloat(e.target.value))}
              className="w-full accent-primary bg-white/[0.05] h-1.5 rounded-lg appearance-none cursor-pointer"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs mb-2">
              <span className="font-medium text-foreground">Table Modality Weight (w_table)</span>
              <span className="font-mono text-purple-400 font-semibold">{wTable.toFixed(1)}x</span>
            </div>
            <input
              type="range" min="0.5" max="3.0" step="0.1" value={wTable}
              onChange={(e) => setWTable(parseFloat(e.target.value))}
              className="w-full accent-purple-500 bg-white/[0.05] h-1.5 rounded-lg appearance-none cursor-pointer"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs mb-2">
              <span className="font-medium text-foreground">Visual Diagram Weight (w_visual)</span>
              <span className="font-mono text-emerald-400 font-semibold">{wVisual.toFixed(1)}x</span>
            </div>
            <input
              type="range" min="0.5" max="3.0" step="0.1" value={wVisual}
              onChange={(e) => setWVisual(parseFloat(e.target.value))}
              className="w-full accent-emerald-500 bg-white/[0.05] h-1.5 rounded-lg appearance-none cursor-pointer"
            />
          </div>
        </div>

        <div className="pt-4 flex justify-end items-center gap-4 border-t border-white/[0.04]">
          {saved && <span className="text-xs text-emerald-400 font-mono">Configuration saved!</span>}
          <button
            onClick={handleSave}
            className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-primary text-primary-foreground font-medium text-xs hover:bg-primary/90 transition-all shadow-sm"
          >
            <Save className="w-3.5 h-3.5" />
            <span>Save Settings</span>
          </button>
        </div>
      </div>
    </div>
  );
};
