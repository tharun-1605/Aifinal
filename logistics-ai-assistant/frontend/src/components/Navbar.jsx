// import React from 'react';
// import { Activity, Bot, Database, Truck } from 'lucide-react';

// export default function Navbar({ activeTab, onSelectTab, health }) {
//   const isHealthy = health?.status === 'healthy';

//   return (
//     <header className="h-16 bg-white border-b border-slate-200 px-6 flex items-center justify-between gap-4 shrink-0">
//       <div className="flex items-center gap-6">
//         <div className="flex items-center gap-2.5">
//           <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center shadow-sm">
//             <Truck className="w-4 h-4 text-white" />
//           </div>
//           <div>
//             <span className="font-bold text-base tracking-tight text-slate-900">
//               LogiAI
//             </span>
//             <span className="hidden sm:inline ml-2 text-xs text-slate-400">
//               Dynamic SQL Agent
//             </span>
//           </div>
//         </div>

//         <nav className="flex items-center gap-1 bg-slate-100 p-1 rounded-lg">
//           <button
//             onClick={() => onSelectTab('assistant')}
//             className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
//               activeTab === 'assistant'
//                 ? 'bg-white text-blue-600 shadow-sm'
//                 : 'text-slate-600 hover:text-slate-900'
//             }`}
//           >
//             <Bot className="w-3.5 h-3.5" />
//             <span>AI SQL Assistant</span>
//           </button>
//           <button
//             onClick={() => onSelectTab('schema')}
//             className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
//               activeTab === 'schema'
//                 ? 'bg-white text-blue-600 shadow-sm'
//                 : 'text-slate-600 hover:text-slate-900'
//             }`}
//           >
//             <Database className="w-3.5 h-3.5" />
//             <span>Database Schema</span>
//           </button>
//         </nav>
//       </div>

//       <div className="flex items-center gap-3">
//         <div className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-slate-100 text-slate-700 text-xs font-medium">
//           <Database className="w-3.5 h-3.5 text-blue-600" />
//           <span>SQLite (Read-Only)</span>
//         </div>

//         <div
//           className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium ${
//             isHealthy
//               ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
//               : 'bg-amber-50 text-amber-700 border border-amber-200'
//           }`}
//         >
//           <Activity className="w-3.5 h-3.5" />
//           <span>{isHealthy ? 'API & DB Online' : 'Checking...'}</span>
//         </div>
//       </div>
//     </header>
//   );
// }
