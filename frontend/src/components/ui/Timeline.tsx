import { ReactNode } from "react";

interface TimelineItem {
  id: string | number;
  timestamp: string;
  title: string;
  description?: string;
  icon?: ReactNode;
  variant?: "default" | "success" | "warning" | "danger" | "info";
}

interface TimelineProps {
  items: TimelineItem[];
}

const dotColors: Record<string, string> = {
  default: "bg-gray-400",
  success: "bg-emerald-500",
  warning: "bg-amber-500",
  danger: "bg-red-500",
  info: "bg-blue-500",
};

export default function Timeline({ items }: TimelineProps) {
  if (items.length === 0) {
    return (
      <p className="py-4 text-center text-sm text-gray-400">
        No timeline events
      </p>
    );
  }

  return (
    <div className="relative space-y-0">
      {items.map((item, idx) => (
        <div key={item.id} className="relative flex gap-4 pb-6 last:pb-0">
          {idx < items.length - 1 && (
            <div className="absolute left-[7px] top-5 h-full w-px bg-gray-200" />
          )}
          <div className="relative z-10 mt-1.5 flex-shrink-0">
            {item.icon ? (
              <div className="flex h-4 w-4 items-center justify-center">
                {item.icon}
              </div>
            ) : (
              <div
                className={`h-[15px] w-[15px] rounded-full border-2 border-white shadow-sm ${dotColors[item.variant || "default"]}`}
              />
            )}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-baseline gap-2">
              <p className="text-sm font-medium text-gray-800">
                {item.title}
              </p>
              <time className="shrink-0 text-xs text-gray-400">
                {item.timestamp}
              </time>
            </div>
            {item.description && (
              <p className="mt-0.5 text-sm text-gray-500">
                {item.description}
              </p>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

export type { TimelineItem };
