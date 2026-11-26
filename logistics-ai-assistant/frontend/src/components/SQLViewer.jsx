import React, { useState } from 'react';
import {
  Check,
  ChevronDown,
  ChevronRight,
  Clock,
  Code2,
  Copy,
  Rows3,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';

const SQL_KEYWORDS = new Set([
  'SELECT', 'FROM', 'WHERE', 'JOIN', 'INNER', 'LEFT', 'RIGHT', 'OUTER', 'ON',
  'GROUP', 'BY', 'HAVING', 'ORDER', 'ASC', 'DESC', 'LIMIT', 'AS', 'WITH',
  'AND', 'OR', 'NOT', 'IN', 'IS', 'NULL', 'CASE', 'WHEN', 'THEN', 'ELSE',
  'END', 'DISTINCT', 'COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'COALESCE',
  'ROUND', 'OVER', 'PARTITION', 'ROW_NUMBER', 'STRFTIME', 'DATE', 'LIKE',
  'UNION', 'ALL', 'CAST', 'BETWEEN',
]);

function highlightSql(sql) {
  if (!sql) return null;
  const tokens = sql.split(/(\s+|,|\(|\)|'[^']*'|\b\d+(?:\.\d+)?\b)/g);
  return tokens.map((tok, i) => {
    if (!tok) return null;
    if (tok.startsWith("'") && tok.endsWith("'")) {
      return (
        <span key={i} className="text-amber-300">
          {tok}
        </span>
      );
    }
    if (/^\d+(?:\.\d+)?$/.test(tok)) {
      return (
        <span key={i} className="text-purple-300">
          {tok}
        </span>
      );
    }
    if (SQL_KEYWORDS.has(tok.toUpperCase())) {
      return (
        <span key={i} className="text-sky-400 font-semibold">
          {tok}
        </span>
      );
    }
    return <span key={i}>{tok}</span>;
  });
}

export default function SQLViewer({
  sqlQuery,
  validationStatus,
  executionStatus,
  executionTime,
  rowCount,
}) {
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);

  if (!sqlQuery) return null;

  const isApproved = validationStatus === 'approved';
  const isSuccess = executionStatus === 'success';

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(sqlQuery);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 overflow-hidden">
      <div className="px-3 py-2 flex flex-wrap items-center justify-between gap-2 bg-white border-b border-slate-200">
        <button
          onClick={() => setExpanded((e) => !e)}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700 hover:text-blue-600 transition-colors"
        >
          {expanded ? (
            <ChevronDown className="w-4 h-4" />
          ) : (
            <ChevronRight className="w-4 h-4" />
          )}
          <Code2 className="w-3.5 h-3.5 text-blue-600" />
          <span>Generated SQL</span>
        </button>

        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-medium ${
              isApproved
                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                : 'bg-rose-50 text-rose-700 border border-rose-200'
            }`}
          >
            {isApproved ? (
              <ShieldCheck className="w-3 h-3" />
            ) : (
              <ShieldAlert className="w-3 h-3" />
            )}
            {validationStatus || 'unknown'}
          </span>

          <span
            className={`px-2 py-0.5 rounded-full font-medium ${
              isSuccess
                ? 'bg-blue-50 text-blue-700 border border-blue-200'
                : 'bg-amber-50 text-amber-700 border border-amber-200'
            }`}
          >
            {executionStatus || 'pending'}
          </span>

          <span className="inline-flex items-center gap-1 text-slate-500">
            <Clock className="w-3 h-3" />
            {Number(executionTime || 0).toFixed(3)}s
          </span>

          <span className="inline-flex items-center gap-1 text-slate-500">
            <Rows3 className="w-3 h-3" />
            {rowCount ?? 0} rows
          </span>

          <button
            onClick={handleCopy}
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded border border-slate-200 bg-white hover:bg-slate-100 text-slate-600 transition-colors"
            title="Copy SQL"
          >
            {copied ? (
              <>
                <Check className="w-3 h-3 text-emerald-600" />
                <span>Copied</span>
              </>
            ) : (
              <>
                <Copy className="w-3 h-3" />
                <span>Copy</span>
              </>
            )}
          </button>
        </div>
      </div>

      {expanded && (
        <pre className="p-3.5 bg-slate-900 text-slate-100 text-xs font-mono overflow-x-auto leading-relaxed">
          <code>{highlightSql(sqlQuery)}</code>
        </pre>
      )}
    </div>
  );
}
