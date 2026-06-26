import { Loader2, CheckCircle, Video, Type, Sparkles, Scissors } from "lucide-react";

export default function StatusIndicator({ currentStatus }: { currentStatus: string }) {
  const steps = [
    { id: "downloading", label: "Downloading stream", icon: Video },
    { id: "transcribing", label: "Transcribing audio", icon: Type },
    { id: "analyzing", label: "Analyzing hooks", icon: Sparkles },
    { id: "generating", label: "Generating clips", icon: Scissors },
  ];

  const currentIndex = steps.findIndex(s => s.id === currentStatus);

  return (
    <div className="w-full max-w-md bg-[#111] border border-white/10 rounded-2xl p-8 shadow-2xl">
      <h2 className="text-2xl font-bold mb-8 text-center">Processing Video</h2>
      
      <div className="space-y-6">
        {steps.map((step, index) => {
          const isActive = index === currentIndex;
          const isDone = index < currentIndex || currentStatus === "done";
          const Icon = step.icon;

          return (
            <div key={step.id} className={`flex items-center gap-4 ${isDone ? "text-green-400" : isActive ? "text-blue-400" : "text-gray-600"}`}>
              <div className="w-10 h-10 rounded-full flex items-center justify-center bg-current/10">
                {isDone ? (
                  <CheckCircle className="w-5 h-5 text-current" />
                ) : isActive ? (
                  <Loader2 className="w-5 h-5 text-current animate-spin" />
                ) : (
                  <Icon className="w-5 h-5 text-current" />
                )}
              </div>
              <div className="flex-1">
                <p className={`font-medium ${isActive ? "text-white" : ""}`}>{step.label}</p>
                {isActive && <p className="text-sm text-blue-400/80">This may take a minute...</p>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
