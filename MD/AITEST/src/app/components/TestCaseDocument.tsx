import React, { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { ChevronDown, CheckCircle2, PencilLine, BoxSelect, AlertCircle, FileDigit } from 'lucide-react';
import { TestModule, TestCase } from '../types';

interface TestCaseDocumentProps {
  modules: TestModule[];
  onUpdateModule: (moduleId: string, newModule: TestModule) => void;
}

export function TestCaseDocument({ modules, onUpdateModule }: TestCaseDocumentProps) {
  
  const handleEditCase = (moduleId: string, pointId: string, caseId: string, field: keyof TestCase, value: string) => {
    const module = modules.find(m => m.id === moduleId);
    if (!module) return;

    onUpdateModule(moduleId, {
      ...module,
      points: module.points.map(p => p.id === pointId ? {
        ...p,
        cases: p.cases.map(c => c.id === caseId ? { ...c, [field]: value, isEdited: true } : c)
      } : p)
    });
  };

  const allCases = modules.flatMap(m => m.points.flatMap(p => p.cases));
  
  return (
    <div className="w-full space-y-6 pb-20">
      {modules.map((module) => (
         <div key={module.id} className="space-y-6">
            <h2 className="text-xl font-bold text-slate-800 border-b border-slate-200 pb-3 flex items-center gap-2">
               <BoxSelect className="w-5 h-5 text-blue-500" />
               {module.title}
            </h2>

            {module.points.filter(p => p.selected).map(point => (
               <div key={point.id} className="space-y-4 pl-4">
                  <h3 className="text-[15px] font-semibold text-slate-700 flex items-center gap-2">
                     <span className="w-1.5 h-1.5 rounded-full bg-slate-400 shrink-0" />
                     {point.title}
                  </h3>

                  <div className="space-y-4 pl-3.5">
                     {point.cases.map(tc => (
                        <div key={tc.id} className="bg-white rounded-2xl border border-slate-200/80 shadow-[0_4px_12px_rgba(0,0,0,0.02)] overflow-hidden group hover:border-slate-300 transition-colors">
                           {/* Case Header */}
                           <div className="px-5 py-3 border-b border-slate-100 bg-slate-50/50 flex flex-wrap items-center justify-between gap-4">
                              <div className="flex items-center gap-2 flex-1 min-w-0">
                                 <FileDigit className="w-4 h-4 text-slate-400 shrink-0" />
                                 <input 
                                    type="text" 
                                    value={tc.title} 
                                    onChange={(e) => handleEditCase(module.id, point.id, tc.id, 'title', e.target.value)}
                                    className="bg-transparent border-none text-[14px] font-semibold text-slate-800 focus:outline-none focus:ring-0 w-full"
                                 />
                              </div>
                              {tc.isEdited && (
                                <span className="text-[10px] font-medium bg-amber-100 text-amber-700 px-1.5 py-0.5 rounded border border-amber-200 flex items-center gap-1 shadow-sm shrink-0">
                                   <PencilLine className="w-3 h-3" />
                                   已手动修改
                                </span>
                              )}
                           </div>

                           {/* Case Body Block Style */}
                           <div className="p-5 space-y-5">
                              {/* Preconditions */}
                              <div className="space-y-1.5">
                                 <label className="text-[12px] font-semibold text-slate-500 uppercase tracking-wider flex items-center gap-1">
                                    <AlertCircle className="w-3 h-3 text-amber-500" />
                                    前置条件
                                 </label>
                                 <textarea 
                                    value={tc.preconditions}
                                    onChange={(e) => handleEditCase(module.id, point.id, tc.id, 'preconditions', e.target.value)}
                                    className="w-full bg-slate-50/50 border border-slate-100 rounded-lg p-3 text-[14px] text-slate-700 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500 transition-all resize-none min-h-[60px]"
                                 />
                              </div>

                              {/* Grid for Steps and Expected */}
                              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                                 <div className="space-y-1.5">
                                    <label className="text-[12px] font-semibold text-slate-500 uppercase tracking-wider flex items-center gap-1">
                                       <CheckCircle2 className="w-3 h-3 text-blue-500" />
                                       执行步骤
                                    </label>
                                    <textarea 
                                       value={tc.steps}
                                       onChange={(e) => handleEditCase(module.id, point.id, tc.id, 'steps', e.target.value)}
                                       className="w-full bg-slate-50/50 border border-slate-100 rounded-lg p-3 text-[14px] text-slate-700 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500 transition-all resize-none min-h-[100px]"
                                    />
                                 </div>
                                 <div className="space-y-1.5">
                                    <label className="text-[12px] font-semibold text-slate-500 uppercase tracking-wider flex items-center gap-1">
                                       <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                                       预期结果
                                    </label>
                                    <textarea 
                                       value={tc.expected}
                                       onChange={(e) => handleEditCase(module.id, point.id, tc.id, 'expected', e.target.value)}
                                       className="w-full bg-emerald-50/20 border border-emerald-100 rounded-lg p-3 text-[14px] text-slate-700 focus:bg-white focus:outline-none focus:ring-1 focus:ring-emerald-500 focus:border-emerald-500 transition-all resize-none min-h-[100px]"
                                    />
                                 </div>
                              </div>
                           </div>
                        </div>
                     ))}
                  </div>
               </div>
            ))}
         </div>
      ))}
    </div>
  );
}
