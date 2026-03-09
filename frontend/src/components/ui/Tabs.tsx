"use client";

import { ReactNode, useRef, useState, useEffect, useCallback } from "react";

interface Tab {
  id: string;
  label: string;
  count?: number;
}

interface TabsProps {
  tabs: Tab[];
  activeTab: string;
  onTabChange: (id: string) => void;
  children?: ReactNode;
}

export default function Tabs({ tabs, activeTab, onTabChange }: TabsProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const tabRefs = useRef<Map<string, HTMLButtonElement>>(new Map());
  const [indicatorStyle, setIndicatorStyle] = useState<{ left: number; width: number } | null>(null);

  const updateIndicator = useCallback(() => {
    const activeEl = tabRefs.current.get(activeTab);
    const container = containerRef.current;
    if (activeEl && container) {
      const containerRect = container.getBoundingClientRect();
      const tabRect = activeEl.getBoundingClientRect();
      setIndicatorStyle({
        left: tabRect.left - containerRect.left,
        width: tabRect.width,
      });
    }
  }, [activeTab]);

  useEffect(() => {
    updateIndicator();
  }, [updateIndicator]);

  useEffect(() => {
    window.addEventListener("resize", updateIndicator);
    return () => window.removeEventListener("resize", updateIndicator);
  }, [updateIndicator]);

  return (
    <div className="relative border-b border-gray-200" ref={containerRef} role="tablist">
      <div className="flex gap-1">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            ref={(el) => {
              if (el) tabRefs.current.set(tab.id, el);
            }}
            role="tab"
            aria-selected={activeTab === tab.id}
            aria-controls={`tabpanel-${tab.id}`}
            tabIndex={activeTab === tab.id ? 0 : -1}
            onClick={() => onTabChange(tab.id)}
            onKeyDown={(e) => {
              const currentIdx = tabs.findIndex((t) => t.id === tab.id);
              if (e.key === "ArrowRight" && currentIdx < tabs.length - 1) {
                e.preventDefault();
                const nextTab = tabs[currentIdx + 1];
                onTabChange(nextTab.id);
                tabRefs.current.get(nextTab.id)?.focus();
              } else if (e.key === "ArrowLeft" && currentIdx > 0) {
                e.preventDefault();
                const prevTab = tabs[currentIdx - 1];
                onTabChange(prevTab.id);
                tabRefs.current.get(prevTab.id)?.focus();
              }
            }}
            className={`relative px-4 py-3 text-sm font-medium transition-colors duration-200 rounded-t-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-500/40 focus-visible:ring-inset ${
              activeTab === tab.id
                ? "text-teal-700 bg-teal-50/60"
                : "text-gray-500 hover:text-gray-700 hover:bg-gray-50"
            }`}
          >
            {tab.label}
            {tab.count !== undefined && (
              <span
                className={`ml-2 inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium transition-colors duration-200 ${
                  activeTab === tab.id
                    ? "bg-teal-100 text-teal-700"
                    : "bg-gray-100 text-gray-500"
                }`}
              >
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>
      {indicatorStyle && (
        <span
          className="absolute bottom-0 h-0.5 bg-teal-600 transition-all duration-300 ease-out"
          style={{ left: indicatorStyle.left, width: indicatorStyle.width }}
          aria-hidden="true"
        />
      )}
    </div>
  );
}

export type { Tab };
