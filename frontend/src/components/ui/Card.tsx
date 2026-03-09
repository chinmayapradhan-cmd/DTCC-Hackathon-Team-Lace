"use client";

import { ReactNode, useState, useRef, useEffect } from "react";

interface CardProps {
  children: ReactNode;
  className?: string;
  title?: string;
  subtitle?: string;
  actions?: ReactNode;
  noPadding?: boolean;
  info?: string;
}

function InfoTooltip({ text }: { text: string }) {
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
        className="flex h-5 w-5 cursor-help items-center justify-center rounded-full border border-gray-300 text-[11px] font-semibold text-gray-400 transition-colors hover:border-teal-400 hover:text-teal-600 hover:bg-teal-50 focus:outline-none focus:ring-2 focus:ring-teal-500/40"
      >
        i
      </div>
      {visible && (
        <div
          role="tooltip"
          className={`absolute right-0 z-50 w-64 rounded-lg border border-gray-200 bg-white px-3 py-2.5 text-xs leading-relaxed text-gray-600 shadow-lg ${
            position === "bottom" ? "top-full mt-2" : "bottom-full mb-2"
          }`}
        >
          <div
            className={`absolute right-2 h-2 w-2 rotate-45 border bg-white ${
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

export { InfoTooltip };

export default function Card({
  children,
  className = "",
  title,
  subtitle,
  actions,
  noPadding = false,
  info,
}: CardProps) {
  return (
    <div
      className={`rounded-2xl glass-card transition-shadow duration-500 ease-out hover:shadow-[0_8px_24px_-6px_rgba(0,0,0,0.07),0_2px_6px_-2px_rgba(0,0,0,0.04)] ${className}`}
    >
      {(title || actions || info) && (
        <div className="flex items-center justify-between border-b border-gray-100 px-6 py-4">
          <div className="flex items-baseline gap-3">
            {title && (
              <h3 className="text-base font-semibold text-gray-800">{title}</h3>
            )}
            {subtitle && (
              <p className="text-sm text-gray-400">{subtitle}</p>
            )}
          </div>
          <div className="flex items-center gap-2">
            {actions}
            {info && <InfoTooltip text={info} />}
          </div>
        </div>
      )}
      <div className={noPadding ? "" : "p-6"}>{children}</div>
    </div>
  );
}
