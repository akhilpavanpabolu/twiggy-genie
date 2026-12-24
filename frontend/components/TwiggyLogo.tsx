"use client";

import React from "react";

interface TwiggyLogoProps {
  size?: "sm" | "md" | "lg";
  subtitle?: string;
  lightText?: boolean;
}

export function TwiggyLogo({
  size = "md",
  subtitle,
  lightText = false,
}: TwiggyLogoProps) {
  const boxSize =
    size === "sm" ? "h-9 w-9" : size === "lg" ? "h-13 w-13" : "h-11 w-11";
  const titleSize =
    size === "sm" ? "text-base" : size === "lg" ? "text-2xl" : "text-lg";

  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <img
        src="/images/twiggy-logo.jpg"
        alt="Twiggy Genie Logo"
        className={`${boxSize} rounded-2xl object-cover shadow-md border border-slate-800/20 shrink-0`}
      />
      <div className="leading-tight">
        <div
          className={`${titleSize} font-extrabold tracking-tight ${
            lightText ? "text-white" : "text-slate-900"
          }`}
        >
          Twiggy{" "}
          <span className={lightText ? "text-orange-400" : "text-[#FF5E1A]"}>
            Genie
          </span>
        </div>
        {subtitle && (
          <div
            className={`text-[11px] font-medium ${
              lightText ? "text-orange-100" : "text-slate-500"
            }`}
          >
            {subtitle}
          </div>
        )}
      </div>
    </div>
  );
}
