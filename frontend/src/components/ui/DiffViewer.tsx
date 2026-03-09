interface DiffLine {
  type: "added" | "removed" | "unchanged";
  content: string;
}

interface DiffViewerProps {
  title?: string;
  before: string;
  after: string;
}

function computeDiff(before: string, after: string): DiffLine[] {
  const beforeLines = before.split("\n");
  const afterLines = after.split("\n");
  const lines: DiffLine[] = [];

  const maxLen = Math.max(beforeLines.length, afterLines.length);
  for (let i = 0; i < maxLen; i++) {
    const bLine = beforeLines[i];
    const aLine = afterLines[i];

    if (bLine === undefined && aLine !== undefined) {
      lines.push({ type: "added", content: aLine });
    } else if (bLine !== undefined && aLine === undefined) {
      lines.push({ type: "removed", content: bLine });
    } else if (bLine !== aLine) {
      lines.push({ type: "removed", content: bLine });
      lines.push({ type: "added", content: aLine });
    } else {
      lines.push({ type: "unchanged", content: bLine });
    }
  }

  return lines;
}

const lineStyles: Record<string, string> = {
  added: "bg-emerald-50 text-emerald-800 border-l-2 border-emerald-400",
  removed: "bg-red-50 text-red-800 border-l-2 border-red-400",
  unchanged: "text-gray-600 border-l-2 border-transparent",
};

const prefixes: Record<string, string> = {
  added: "+ ",
  removed: "- ",
  unchanged: "  ",
};

export default function DiffViewer({ title, before, after }: DiffViewerProps) {
  const lines = computeDiff(before, after);

  return (
    <div className="overflow-hidden rounded-lg border border-gray-200">
      {title && (
        <div className="border-b border-gray-200 bg-gray-50 px-4 py-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">
            {title}
          </p>
        </div>
      )}
      <div className="overflow-x-auto">
        <pre className="text-xs leading-6">
          {lines.map((line, idx) => (
            <div key={idx} className={`px-4 ${lineStyles[line.type]}`}>
              <span className="select-none text-gray-400">
                {prefixes[line.type]}
              </span>
              {line.content}
            </div>
          ))}
        </pre>
      </div>
    </div>
  );
}
