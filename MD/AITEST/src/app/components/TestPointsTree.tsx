import React from 'react';
import { motion } from 'motion/react';
import { ChevronRight, CheckSquare, Square, PencilLine, Plus, Lightbulb } from 'lucide-react';
import { TestModule, TestPoint } from '../types';

interface TestPointsTreeProps {
  modules: TestModule[];
  onUpdateModule: (moduleId: string, newModule: TestModule) => void;
}

export function TestPointsTree({ modules, onUpdateModule }: TestPointsTreeProps) {
  
  const handleToggleModule = (moduleId: string) => {
    const module = modules.find(m => m.id === moduleId);
    if (!module) return;
    const allSelected = module.points.every(p => p.selected);
    onUpdateModule(moduleId, {
      ...module,
      points: module.points.map(p => ({ ...p, selected: !allSelected }))
    });
  };

  const handleTogglePoint = (moduleId: string, pointId: string) => {
    const module = modules.find(m => m.id === moduleId);
    if (!module) return;
    onUpdateModule(moduleId, {
      ...module,
      points: module.points.map(p => p.id === pointId ? { ...p, selected: !p.selected } : p)
    });
  };

  const handleEditPoint = (moduleId: string, pointId: string, newTitle: string) => {
    const module = modules.find(m => m.id === moduleId);
    if (!module) return;
    onUpdateModule(moduleId, {
      ...module,
      points: module.points.map(p => p.id === pointId ? { ...p, title: newTitle, isEdited: true } : p)
    });
  };

  return (
    <div className="w-full bg-white rounded-3xl border border-slate-200/80 shadow-[0_8px_30px_rgba(0,0,0,0.03)] overflow-hidden">
      <div className="px-6 py-5 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between">
        <h3 className="font-semibold text-slate-800 text-[16px] flex items-center gap-2">
           测试点大纲结构
           <span className="text-[12px] font-normal text-slate-400 bg-white px-2 py-0.5 rounded-full border border-slate-200 shadow-sm ml-2">
             可直接编辑文本或取消勾选
           </span>
        </h3>
        <div className="text-[13px] text-slate-500 font-medium flex items-center gap-1.5">
           共 {modules.reduce((acc, m) => acc + m.points.length, 0)} 个测试点
        </div>
      </div>

      <div className="p-6 space-y-8">
        {modules.map((module) => {
           const allSelected = module.points.length > 0 && module.points.every(p => p.selected);
           const someSelected = module.points.some(p => p.selected);
           
           return (
             <div key={module.id} className="space-y-4">
               {/* Module Header */}
               <div className="flex items-center gap-3">
                 <button 
                   onClick={() => handleToggleModule(module.id)}
                   className="flex items-center justify-center w-5 h-5 rounded border text-white transition-colors"
                   style={{
                     backgroundColor: allSelected ? '#2563eb' : someSelected ? '#3b82f6' : 'transparent',
                     borderColor: allSelected || someSelected ? 'transparent' : '#cbd5e1'
                   }}
                 >
                   {(allSelected || someSelected) && <CheckSquare className="w-4 h-4" />}
                 </button>
                 <h4 className="text-[15px] font-semibold text-slate-800 tracking-tight">{module.title}</h4>
               </div>

               {/* Points List */}
               <div className="pl-7 space-y-2 relative">
                 {/* Tree connecting line */}
                 <div className="absolute left-[9px] top-2 bottom-4 w-px bg-slate-200" />
                 
                 {module.points.map((point) => (
                   <motion.div 
                     layout
                     key={point.id} 
                     className={`flex items-center gap-3 p-2.5 rounded-xl border relative group transition-all ${
                       point.selected ? 'bg-blue-50/30 border-blue-100 hover:border-blue-300' : 'bg-white border-transparent hover:bg-slate-50'
                     }`}
                   >
                     {/* Tree branch line */}
                     <div className="absolute left-[-22px] top-1/2 w-4 h-px bg-slate-200" />
                     
                     <button 
                       onClick={() => handleTogglePoint(module.id, point.id)}
                       className={`w-4 h-4 rounded border flex flex-shrink-0 items-center justify-center transition-colors ${
                         point.selected ? 'bg-blue-600 border-blue-600 text-white' : 'border-slate-300 text-transparent hover:border-blue-400'
                       }`}
                     >
                       <CheckSquare className="w-3 h-3" />
                     </button>

                     <input 
                       type="text" 
                       value={point.title}
                       onChange={(e) => handleEditPoint(module.id, point.id, e.target.value)}
                       className={`flex-1 bg-transparent border-none text-[14px] focus:outline-none focus:ring-0 ${
                         point.selected ? 'text-slate-700' : 'text-slate-400'
                       }`}
                     />

                     {point.isEdited && (
                       <span className="text-[10px] font-medium bg-amber-100 text-amber-700 px-1.5 py-0.5 rounded border border-amber-200 shadow-sm shrink-0 flex items-center gap-1">
                          <PencilLine className="w-3 h-3" />
                          手动修改
                       </span>
                     )}
                     
                     <button className="opacity-0 group-hover:opacity-100 w-6 h-6 rounded flex items-center justify-center text-slate-400 hover:bg-white hover:text-blue-600 hover:shadow-sm border border-transparent hover:border-slate-200 transition-all shrink-0">
                        <Lightbulb className="w-3.5 h-3.5" title="让AI扩写此点" />
                     </button>
                   </motion.div>
                 ))}
                 
                 <div className="flex items-center gap-3 p-1.5 pl-[30px] relative group mt-1 cursor-pointer hover:text-blue-600 text-slate-400 transition-colors">
                    <div className="absolute left-[-22px] top-1/2 w-4 h-px bg-slate-200" />
                    <Plus className="w-3.5 h-3.5" />
                    <span className="text-[13px] font-medium">添加分支节点...</span>
                 </div>
               </div>
             </div>
           );
        })}
      </div>
    </div>
  );
}
