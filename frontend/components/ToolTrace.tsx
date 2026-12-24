"use client";

import React, { useState } from "react";
import { ChevronDown, ChevronRight, Wrench, CheckCircle2 } from "lucide-react";
import type { ToolTraceStep } from "@/types";

export function ToolTrace({ steps }: { steps: ToolTraceStep[] }) {
  const [expanded, setExpanded] = useState(false);

  if (!steps || steps.length === 0) return null;

  return (
    <div className="mt-2.5 rounded-xl border border-orange-100 bg-orange-50/40 text-xs overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="w-full flex items-center justify-between px-3 py-2 text-slate-700 hover:bg-orange-50 transition"
      >
        <span className="flex items-center gap-1.5 font-medium">
          <Wrench className="h-3.5 w-3.5 text-orange-500" />
          Genie Tool Trace ({steps.length} {steps.length === 1 ? "step" : "steps"})
        </span>
        {expanded ? (
          <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
        )}
      </button>

      {expanded && (
        <div className="px-3 pb-2.5 pt-1 space-y-1.5 border-t border-orange-100/80">
          {steps.map((step, idx) => (
            <div
              key={`${step.tool}-${idx}`}
              className="flex items-start gap-2 bg-white rounded-lg p-2 border border-orange-100/60"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 mt-0.5 shrink-0" />
              <div className="min-w-0 flex-1">
                <div className="font-mono font-semibold text-slate-800">
                  [Tool] {step.tool}
                </div>
                <div className="text-slate-600 mt-0.5">{step.summary}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
