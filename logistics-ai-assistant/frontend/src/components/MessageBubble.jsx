import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Bot, User } from 'lucide-react';
import SQLViewer from './SQLViewer';
import ResultsTable from './ResultsTable';

export default function MessageBubble({ message }) {
  const isUser = message.role === 'user';

  if (isUser) {
    return (
      <div className="flex justify-end gap-3">
        <div className="max-w-2xl rounded-2xl rounded-tr-sm bg-blue-600 text-white px-4 py-3 text-sm shadow-sm">
          {message.content}
        </div>
        <div className="w-8 h-8 rounded-full bg-slate-200 flex items-center justify-center shrink-0 mt-0.5">
          <User className="w-4 h-4 text-slate-600" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex justify-start gap-3">
      <div className="w-8 h-8 rounded-full bg-blue-100 border border-blue-200 flex items-center justify-center shrink-0 mt-0.5">
        <Bot className="w-4 h-4 text-blue-600" />
      </div>

      <div className="flex-1 min-w-0 max-w-4xl">
        <div className="rounded-2xl rounded-tl-sm bg-white border border-slate-200 px-5 py-4 shadow-sm">
          {message.standalone_question && message.sql_query && (
            <div className="mb-2 text-[11px] text-slate-400 italic">
              Interpreted query: "{message.standalone_question}"
            </div>
          )}

          <div className="prose prose-sm prose-slate max-w-none leading-relaxed">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content || ''}
            </ReactMarkdown>
          </div>

          <SQLViewer
            sqlQuery={message.sql_query}
            validationStatus={message.validation_status}
            executionStatus={message.execution_status}
            executionTime={message.execution_time}
            rowCount={message.row_count}
          />

          <ResultsTable
            columns={message.columns}
            results={message.results}
          />
        </div>
      </div>
    </div>
  );
}
