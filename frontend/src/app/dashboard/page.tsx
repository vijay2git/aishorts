"use client";

import { useEffect, useState } from "react";
import { Download, Play, Share2 } from "lucide-react";
import Link from "next/navigation";

export default function DashboardPage() {
  const [clips, setClips] = useState<any[]>([]);
  const [activeClip, setActiveClip] = useState<any>(null);

  useEffect(() => {
    const stored = sessionStorage.getItem("generatedClips");
    if (stored) {
      const parsed = JSON.parse(stored);
      setClips(parsed);
      if (parsed.length > 0) setActiveClip(parsed[0]);
    }
  }, []);

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white">
      {/* Top Nav */}
      <nav className="h-16 border-b border-white/10 flex items-center justify-between px-6 bg-[#0A0A0A]/80 backdrop-blur-md sticky top-0 z-50">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-blue-600 to-purple-600 flex items-center justify-center">
            <Play className="w-4 h-4 text-white fill-current" />
          </div>
          <span className="text-xl font-bold tracking-tight">ShortsAI</span>
        </div>
        <button 
          onClick={() => window.location.href = '/'}
          className="text-sm font-medium text-gray-400 hover:text-white transition-colors"
        >
          Create New
        </button>
      </nav>

      <main className="max-w-7xl mx-auto px-6 py-12 flex flex-col lg:flex-row gap-12">
        {/* Left Col: Clips List */}
        <div className="lg:w-1/3">
          <h1 className="text-3xl font-bold mb-8">Generated Clips</h1>
          <div className="space-y-4">
            {clips.map((clip, i) => (
              <div 
                key={clip.id} 
                onClick={() => setActiveClip(clip)}
                className={`p-4 rounded-xl border cursor-pointer transition-all ${
                  activeClip?.id === clip.id 
                    ? "bg-blue-500/10 border-blue-500/50" 
                    : "bg-white/5 border-white/10 hover:bg-white/10"
                }`}
              >
                <div className="flex justify-between items-start mb-2">
                  <h3 className="font-semibold text-lg">{clip.title}</h3>
                  <span className="text-xs font-bold px-2 py-1 bg-green-500/20 text-green-400 rounded-md">
                    {clip.score} Viral Score
                  </span>
                </div>
                <div className="flex items-center gap-4 text-sm text-gray-400">
                  <span>{clip.duration}</span>
                  <span>•</span>
                  <span>Clip #{clip.id}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right Col: Video Preview */}
        <div className="lg:w-2/3 flex flex-col items-center">
          <div className="w-full max-w-[400px] aspect-[9/16] bg-black border border-white/10 rounded-3xl overflow-hidden relative shadow-2xl flex flex-col items-center justify-center group">
            {/* Real Video Player */}
            {activeClip ? (
              <video 
                key={activeClip.url}
                className="w-full h-full object-cover"
                autoPlay 
                loop 
                controls
                playsInline
                src={`http://localhost:8000${activeClip.url}`}
              />
            ) : (
              <div className="text-gray-500">No clip selected</div>
            )}
            
            {/* Simulated Captions Overlay */}
            <div className="absolute top-1/2 left-0 w-full text-center -translate-y-1/2 p-8 pointer-events-none">
              <span className="text-4xl font-extrabold text-white drop-shadow-[0_4px_4px_rgba(0,0,0,0.8)] uppercase leading-tight tracking-tight block">
                {activeClip?.title.split(" ").slice(0, 2).join(" ")} <span className="text-yellow-400">Hooks</span>
              </span>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="flex items-center gap-4 mt-8 w-full max-w-[400px]">
            {activeClip && (
              <a 
                href={`http://localhost:8000${activeClip.url}`}
                download
                className="flex-1 py-4 bg-white text-black hover:bg-gray-200 rounded-xl font-bold flex items-center justify-center gap-2 transition-colors"
              >
                <Download className="w-5 h-5" />
                Download HD
              </a>
            )}
            <button className="p-4 bg-white/10 hover:bg-white/20 text-white rounded-xl transition-colors">
              <Share2 className="w-5 h-5" />
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
