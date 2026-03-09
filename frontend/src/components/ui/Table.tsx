import { ReactNode } from "react";

interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => ReactNode;
  className?: string;
}

interface TableProps<T> {
  columns: Column<T>[];
  data: T[];
  onRowClick?: (row: T) => void;
  emptyMessage?: string;
  expandedIndex?: number | null;
  renderExpanded?: (row: T) => ReactNode;
}

export default function Table<T extends Record<string, unknown>>({
  columns,
  data,
  onRowClick,
  emptyMessage = "No data available",
  expandedIndex,
  renderExpanded,
}: TableProps<T>) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm" role="grid">
        <thead>
          <tr className="border-b-2 border-gray-200/80 bg-gray-50/50">
            {columns.map((col) => (
              <th
                key={col.key}
                scope="col"
                className={`px-4 py-3 text-[11px] font-bold uppercase tracking-wider text-gray-500 ${col.className || ""}`}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {data.length === 0 ? (
            <tr>
              <td
                colSpan={columns.length}
                className="px-4 py-8 text-center text-sm text-gray-400"
              >
                {emptyMessage}
              </td>
            </tr>
          ) : (
            data.map((row, idx) => (
              <TableRowGroup
                key={idx}
                row={row}
                idx={idx}
                columns={columns}
                onRowClick={onRowClick}
                isExpanded={expandedIndex === idx}
                renderExpanded={renderExpanded}
              />
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}

function TableRowGroup<T extends Record<string, unknown>>({
  row,
  idx,
  columns,
  onRowClick,
  isExpanded,
  renderExpanded,
}: {
  row: T;
  idx: number;
  columns: Column<T>[];
  onRowClick?: (row: T) => void;
  isExpanded: boolean;
  renderExpanded?: (row: T) => ReactNode;
}) {
  return (
    <>
      <tr
        onClick={() => onRowClick?.(row)}
        tabIndex={onRowClick ? 0 : undefined}
        role={onRowClick ? "button" : undefined}
        aria-expanded={renderExpanded ? isExpanded : undefined}
        onKeyDown={(e) => {
          if (onRowClick && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            onRowClick(row);
          }
        }}
        className={`transition-colors duration-150 ${isExpanded ? "bg-teal-50" : idx % 2 === 1 ? "bg-gray-50/60" : "bg-white"} ${onRowClick ? "cursor-pointer hover:bg-teal-50/50 focus:outline-none focus:bg-teal-50/40 focus:ring-1 focus:ring-inset focus:ring-teal-400/30" : ""}`}
      >
        {columns.map((col) => (
          <td
            key={col.key}
            className={`px-4 py-3 text-gray-700 ${col.className || ""}`}
          >
            {col.render
              ? col.render(row)
              : (row[col.key] as ReactNode)}
          </td>
        ))}
      </tr>
      {isExpanded && renderExpanded && (
        <tr>
          <td colSpan={columns.length} className="border-b border-teal-200 bg-teal-50/30 p-0">
            <div className="px-4 py-4 animate-[fadeSlideIn_200ms_ease-out]">
              {renderExpanded(row)}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export type { Column };
