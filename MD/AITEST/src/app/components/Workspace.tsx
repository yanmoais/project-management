import React, { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Play, ChevronRight, Layers, LayoutList, DatabaseZap, Loader2, Sparkles, FileText, Bot } from 'lucide-react';
import { AppPhase, TestModule, AnalysisContext } from '../types';
import { TestPointsTree } from './TestPointsTree';
import { TestCaseDocument } from './TestCaseDocument';
import { WorkspaceSetup } from './WorkspaceSetup';

interface WorkspaceProps {
  phase: AppPhase;
  modules: TestModule[];
  onUpdateModule: (moduleId: string, m: TestModule) => void;
  onGenerateCases: () => void;
  onContextComplete: (ctx: AnalysisContext) => void;
  isRegenerating?: boolean;
}

export function Workspace({ phase, modules, onUpdateModule, onGenerateCases, onContextComplete, isRegenerating }: WorkspaceProps) {
  const isGenerating = phase === 'generating_points' || phase === 'generating_cases' || isRegenerating;
  const showPoints = phase === 'reviewing_points';
  const showCases = phase === 'reviewing_cases';

  // Extract selected counts
  const totalPoints = modules.reduce((acc, m) => acc + m.points.length, 0);
  const selectedPoints = modules.reduce((acc, m) => acc + m.points.filter(p => p.selected).length, 0);
  
  // Check if any point or case was edited manually
  const hasEdits = modules.some(m => m.isEdited || m.points.some(p => p.isEdited || p.cases?.some(c => c.isEdited)));

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden bg-[#FBFBFC] relative">
      <header className="px-6 py-[18px] flex flex-col justify-center border-b border-slate-200/80 bg-white/90 backdrop-blur-md z-10 sticky top-0 shadow-[0_1px_4px_rgba(0,0,0,0.02)]">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 text-slate-500 font-medium text-[14px]">
              <Layers className="w-[16px] h-[16px] text-slate-400" />
              <span>智能知识工作台</span>
              <ChevronRight className="w-[14px] h-[14px] text-slate-300 mx-1" />
              <span className={`transition-colors ${showPoints || showCases ? 'text-slate-800 font-semibold' : 'text-slate-500'}`}>
                {showCases ? '测试用例文档' : showPoints ? '测试点大纲树' : phase === 'idle' ? '新建分析任务' : '分析中'}
              </span>
            </div>
            
            {/* Version/Status Badge */}
            {hasEdits && !isGenerating && (showPoints || showCases) && (
               <div className="flex items-center gap-1.5 ml-3 px-2 py-0.5 bg-amber-100/50 border border-amber-200 text-amber-700 rounded text-[11px] font-medium shadow-sm">
                  <Sparkles className="w-3 h-3" />
                  发现手动修改：左侧已同步上下文
               </div>
            )}
          </div>

          <div className="flex items-center gap-3">
            {showPoints && (
              <motion.div initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }}>
                <button 
                  onClick={onGenerateCases}
                  disabled={selectedPoints === 0 || isGenerating}
                  className="flex items-center gap-2 px-5 py-2 bg-blue-600 text-white rounded-xl text-[14px] font-medium shadow-[0_2px_8px_rgba(37,99,235,0.2)] hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all active:scale-[0.98]"
                >
                  <DatabaseZap className="w-[16px] h-[16px]" />
                  生成选中用例 ({selectedPoints}/{totalPoints})
                </button>
              </motion.div>
            )}
            {showCases && (
              <div className="flex items-center gap-3">
                 <button className="flex items-center gap-2 px-4 py-2 bg-white border border-slate-200 text-slate-700 rounded-xl text-[14px] font-medium hover:bg-slate-50 hover:border-slate-300 transition-colors shadow-sm">
                    <LayoutList className="w-[16px] h-[16px] text-slate-500" />
                    导出报表
                 </button>
                 <button className="flex items-center gap-2 px-5 py-2 bg-slate-900 text-white rounded-xl text-[14px] font-medium shadow-[0_2px_8px_rgba(15,23,42,0.2)] hover:bg-slate-800 transition-colors active:scale-[0.98]">
                    <Play className="w-[16px] h-[16px]" />
                    执行测试
                 </button>
              </div>
            )}
          </div>
        </div>

        {/* Sync Indicator Banner */}
        <AnimatePresence>
          {hasEdits && !isGenerating && (showPoints || showCases) && (
            <motion.div 
               initial={{ opacity: 0, height: 0, marginTop: 0 }}
               animate={{ opacity: 1, height: 'auto', marginTop: 12 }}
               exit={{ opacity: 0, height: 0, marginTop: 0 }}
               className="bg-blue-50/50 border border-blue-100 rounded-lg p-2.5 flex items-center justify-between overflow-hidden"
            >
               <p className="text-[12px] text-blue-800 flex items-center gap-2">
                 <Bot className="w-4 h-4 text-blue-500" />
                 您已手动调整了右侧内容。您可以随时在左侧指令中心发送消息，AI 将基于您的<strong>最新修改</strong>进行补全或重构。
               </p>
            </motion.div>
          )}
        </AnimatePresence>
      </header>

      <div className="flex-1 overflow-y-auto relative">
        <AnimatePresence mode="wait">
          {phase === 'idle' && (
             <motion.div key="idle" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="absolute inset-0">
               <WorkspaceSetup onComplete={onContextComplete} />
             </motion.div>
          )}

          {isGenerating && (
             <motion.div key="generating" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="absolute inset-0 flex flex-col items-center justify-center text-slate-500 bg-white/70 backdrop-blur-sm z-50">
                <Loader2 className="w-10 h-10 text-blue-600 animate-spin mb-5 shadow-sm rounded-full" />
                <p className="text-[16px] font-semibold text-slate-800 tracking-tight">
                  {isRegenerating ? '正在基于您的修改重新生成内容...' : phase === 'generating_points' ? '正在智能提取测试点大纲...' : '正在为您编排标准测试用例...'}
                </p>
                <p className="text-[13px] text-slate-400 mt-2">预计需要几秒钟，请稍候</p>
             </motion.div>
          )}

          {showPoints && !isGenerating && (
            <motion.div key="points" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} className="p-8 max-w-4xl mx-auto min-h-full">
               <TestPointsTree modules={modules} onUpdateModule={onUpdateModule} />
            </motion.div>
          )}

          {showCases && !isGenerating && (
            <motion.div key="cases" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} className="p-8 max-w-5xl mx-auto min-h-full">
               <TestCaseDocument modules={modules} onUpdateModule={onUpdateModule} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
