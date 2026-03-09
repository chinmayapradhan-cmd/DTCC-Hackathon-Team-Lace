"use client";

import { ReactNode, useState, useRef, useEffect } from "react";

interface MetricTileProps {
  label: string;
  value: string | number;
  change?: string;
  changeType?: "positive" | "negative" | "neutral";
  icon?: ReactNode;
  subtitle?: string;
  info?: string;
}

function TileInfoTooltip({ text }: { text: string }) {
  const [visible, setVisible] = useState(false);
  const [position, setPosition] = useState<"bottom" | "top">("bottom");
  const iconRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (visible && iconRef.current) {
      const rect = iconRef.current.getBoundingClientRect();
      const spaceBelow = window.innerHeight - rect.bottom;
      setPosition(spaceBelow < 120 ? "top" : "bottom");
    }
  }, [visible]);

  return (
    <div
      className="relative inline-flex"
      ref={iconRef}
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
    >
      <div
        role="img"
        aria-label="More information"
        tabIndex={0}
        onFocus={() => setVisible(true)}
        onBlur={() => setVisible(false)}
        className="flex h-4 w-4 cursor-help items-center justify-center rounded-full border border-gray-300 text-[9px] font-semibold text-gray-400 transition-colors hover:border-teal-400 hover:text-teal-600 hover:bg-teal-50 focus:outline-none focus:ring-2 focus:ring-teal-500/40"
      >
        i
      </div>
      {visible && (
        <div
          role="tooltip"
          className={`absolute right-0 z-50 w-56 rounded-lg border border-gray-200 bg-white px-3 py-2 text-[11px] leading-relaxed text-gray-600 shadow-lg ${
            position === "bottom" ? "top-full mt-2" : "bottom-full mb-2"
          }`}
        >
          <div
            className={`absolute right-1.5 h-2 w-2 rotate-45 border bg-white ${
              position === "bottom"
                ? "-top-1 border-l-0 border-b-0 border-gray-200"
                : "-bottom-1 border-r-0 border-t-0 border-gray-200"
            }`}
          />
          {text}
        </div>
      )}
    </div>
  );
}

export default function MetricTile({
  label,
  value,
  change,
  changeType = "neutral",
  icon,
  subtitle,
  info,
}: MetricTileProps) {
  const changeColors = {
    positive: "text-emerald-600",
    negative: "text-red-600",
    neutral: "text-gray-500",
  };

  return (
    <div className="group relative rounded-xl glass-card p-5 transition-all duration-300 hover:border-teal-200/60 hover:shadow-[0_0_0_1px_rgba(13,148,136,0.08),0_4px_16px_-4px_rgba(13,148,136,0.10)]">
      <div className="flex items-start justify-between">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-gray-400 group-hover:text-gray-500 transition-colors duration-300">
          {label}
        </p>
        <div className="flex items-center gap-1.5">
          {icon && <div className="text-gray-400 group-hover:text-teal-500 transition-colors duration-300">{icon}</div>}
          {info && <TileInfoTooltip text={info} />}
        </div>
      </div>
      <div className="mt-3 flex items-baseline gap-2">
        <p className="text-2xl font-bold text-gray-900">{value}</p>
        {change && (
          <span className={`text-xs font-medium ${changeColors[changeType]}`}>
            {change}
          </span>
        )}
      </div>
      {subtitle && (
        <p className="mt-2 text-[11px] text-gray-400">{subtitle}</p>
      )}
    </div>
  );
}
