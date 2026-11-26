import React, { useEffect, useState } from 'react';
import { Database, Key, Link2, Table2 } from 'lucide-react';
import { fetchSchema } from '../services/api';

export default function DatabaseExplorer() {
  const [schema, setSchema] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetchSchema()
      .then((res) => setSchema(res))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-base font-semibold text-slate-900">
          Database Schema Explorer
        </h2>
        <p className="text-xs text-slate-500">
          Live SQLite tables, columns, primary keys, foreign keys, and relationships discovered by the agent
        </p>
      </div>

      {loading ? (
        <div className="text-sm text-slate-500">Inspecting live schema...</div>
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {(schema?.tables || []).map((table) => (
              <div
                key={table.name}
                className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden"
              >
                <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Table2 className="w-4 h-4 text-blue-600" />
                    <span className="text-sm font-semibold text-slate-900">
                      {table.name}
                    </span>
                  </div>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 font-medium">
                    {table.row_count} rows
                  </span>
                </div>

                <div className="divide-y divide-slate-100 text-xs">
                  {table.columns.map((col) => {
                    const fk = (table.foreign_keys || []).find(
                      (f) => f.from_column === col.name
                    );
                    return (
                      <div
                        key={col.name}
                        className="px-4 py-2 flex items-center justify-between gap-2"
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="font-mono font-medium text-slate-800 truncate">
                            {col.name}
                          </span>
                          {col.primary_key && (
                            <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200 text-[10px] font-semibold">
                              <Key className="w-2.5 h-2.5" /> PK
                            </span>
                          )}
                          {fk && (
                            <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200 text-[10px] font-semibold">
                              <Link2 className="w-2.5 h-2.5" /> {fk.to_table}.{fk.to_column}
                            </span>
                          )}
                        </div>
                        <span className="font-mono text-[11px] text-slate-500">
                          {col.type}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex items-center gap-2 mb-3">
              <Database className="w-4 h-4 text-blue-600" />
              <h3 className="text-sm font-semibold text-slate-900">
                Foreign Key Relationships
              </h3>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs">
              {(schema?.relationships || []).map((rel, i) => (
                <div
                  key={i}
                  className="px-3 py-2 rounded-lg bg-slate-50 border border-slate-200 font-mono text-slate-700"
                >
                  <span className="font-semibold text-blue-700">
                    {rel.from_table}
                  </span>
                  .{rel.from_column} →{' '}
                  <span className="font-semibold text-indigo-700">
                    {rel.to_table}
                  </span>
                  .{rel.to_column}
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
