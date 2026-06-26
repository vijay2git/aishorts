"use client";

import { useState, useEffect } from "react";
import { Upload, Link, Play, CheckCircle } from "lucide-react";
import { useRouter } from "next/navigation";
import StatusIndicator from "@/components/StatusIndicator";

export default function InputPage() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [duration, setDuration] = useState("<30s");
  const [template, setTemplate] = useState("dynamic");
  const [isProcessing, setIsProcessing] = useState(false);
  const [status, setStatus] = useState("idle");
  const [projectId, setProjectId] = useState<string | null>(null);

  useEffect(() => {
    let intervalId: NodeJS.Timeout;

    if (isProcessing && projectId) {
      intervalId = setInterval(async () => {
        try {
          const res = await fetch(`http://localhost:8000/api/generate-shorts/${projectId}/status`);
          if (!res.ok) throw new Error("Failed to fetch status");
          const data = await res.json();
          
          if (data.status === "failed") {
            clearInterval(intervalId);
            setIsProcessing(false);
            setStatus("idle");
            setProjectId(null);
            alert(`Error generating shorts: ${data.error}`);
          } else if (data.status === "completed") {
            clearInterval(intervalId);
            sessionStorage.setItem("generatedClips", JSON.stringify(data.clips));
            setStatus("done");
            router.push("/dashboard");
          } else {
            // Processing
            if (data.current_stage && data.current_stage !== "starting") {
              setStatus(data.current_stage);
            }
          }
        } catch (err) {
          console.error("Polling error:", err);
        }
      }, 3000);
    }

    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [isProcessing, projectId, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url) return;
    
    setIsProcessing(true);
    setStatus("downloading");
    
    try {
      const formData = new FormData();
      formData.append("url", url);
      formData.append("duration", duration);

      // Start the request
      const response = await fetch("http://localhost:8000/api/generate-shorts", {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || "Failed to generate shorts");
      }

      const data = await response.json();
      setProjectId(data.project_id);
    } catch (error) {
      console.error(error);
      alert(`Error generating shorts: ${error instanceof Error ? error.message : String(error)}`);
      setIsProcessing(false);
      setStatus("idle");
    }
  };

  if (isProcessing) {
    return (
      <div className="min-h-screen bg-[#0A0A0A] text-white flex flex-col items-center justify-center p-6">
        <StatusIndicator currentStatus={status} />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white selection:bg-blue-500/30">
      {/* Top Nav */}
      <nav className="h-16 border-b border-white/10 flex items-center px-6">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-blue-600 to-purple-600 flex items-center justify-center">
            <Play className="w-4 h-4 text-white fill-current" />
          </div>
          <span className="text-xl font-bold tracking-tight">ShortsAI</span>
        </div>
      </nav>

      {/* Main Content */}
      <main className="max-w-4xl mx-auto mt-20 px-6">
        <div className="text-center mb-12">
          <h1 className="text-4xl md:text-5xl font-bold mb-4 tracking-tight">
            Turn videos into <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-purple-500">viral shorts</span>
          </h1>
          <p className="text-gray-400 text-lg">Paste a YouTube link and let AI do the rest.</p>
        </div>

        <form onSubmit={handleSubmit} className="bg-white/5 border border-white/10 rounded-2xl p-6 md:p-8 backdrop-blur-sm">
          {/* URL Input */}
          <div className="mb-8 relative group">
            <div className="absolute inset-y-0 left-4 flex items-center pointer-events-none">
              <Link className="w-5 h-5 text-gray-500 group-focus-within:text-blue-500 transition-colors" />
            </div>
            <input
              type="url"
              placeholder="Paste YouTube URL here..."
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              className="w-full bg-black/50 border border-white/10 rounded-xl py-4 pl-12 pr-4 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500/50 transition-all text-lg"
              required
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-8 mb-8">
            {/* Duration Selector */}
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-3 uppercase tracking-wider">Target Duration</label>
              <div className="grid grid-cols-3 gap-2">
                {["<30s", "30-60s", "60-90s"].map((dur) => (
                  <button
                    key={dur}
                    type="button"
                    onClick={() => setDuration(dur)}
                    className={`py-2 rounded-lg text-sm font-medium transition-all ${
                      duration === dur 
                        ? "bg-blue-500 text-white" 
                        : "bg-white/5 text-gray-400 hover:bg-white/10"
                    }`}
                  >
                    {dur}
                  </button>
                ))}
              </div>
            </div>

            {/* Template Selector */}
            <div>
              <label className="block text-sm font-medium text-gray-400 mb-3 uppercase tracking-wider">Caption Style</label>
              <div className="grid grid-cols-2 gap-2">
                {["dynamic", "minimal"].map((style) => (
                  <button
                    key={style}
                    type="button"
                    onClick={() => setTemplate(style)}
                    className={`py-2 px-4 rounded-lg text-sm font-medium transition-all flex items-center justify-between ${
                      template === style 
                        ? "bg-purple-500/20 border border-purple-500/50 text-purple-300" 
                        : "bg-white/5 border border-transparent text-gray-400 hover:bg-white/10"
                    }`}
                  >
                    <span className="capitalize">{style}</span>
                    {template === style && <CheckCircle className="w-4 h-4" />}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <button
            type="submit"
            className="w-full py-4 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-500 hover:to-purple-500 text-white rounded-xl font-bold text-lg shadow-[0_0_20px_rgba(59,130,246,0.3)] hover:shadow-[0_0_30px_rgba(59,130,246,0.5)] transition-all flex items-center justify-center gap-2 group"
          >
            Get Shorts
            <Upload className="w-5 h-5 group-hover:-translate-y-1 transition-transform" />
          </button>
        </form>
      </main>
    </div>
  );
}
