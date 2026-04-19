import React, { useState } from 'react';
import { UploadCloud, FileText, ChevronRight, X, Sparkles, Image as ImageIcon, CheckCircle2, SlidersHorizontal, Settings2, Target, MonitorSmartphone, Boxes } from 'lucide-react';
import { AnalysisContext } from '../types';

interface WorkspaceSetupProps {
  onComplete: (context: AnalysisContext) => void;
}

export function WorkspaceSetup({ onComplete }: WorkspaceSetupProps) {
  const [uploadedFiles, setUploadedFiles] = useState<{ id: string; name: string; size: string; type: string }[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [description, setDescription] = useState('');

  // AI Cognitive Background States
  const [bgTestTypes, setBgTestTypes] = useState<string[]>(['功能测试', 'UI测试']);
  const [bgPlatforms, setBgPlatforms] = useState<string[]>(['Web端', '微信小程序']);
  const [bgModules, setBgModules] = useState<string[]>(['用户中心', '支付结算']);

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') setIsDragging(true);
    else if (e.type === 'dragleave') setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    const id = `f-${Date.now()}`;
    const isImage = Math.random() > 0.5;
    setUploadedFiles(prev => [...prev, { 
      id, 
      name: isImage ? '结算页面_高保真图.png' : '电商结算重构PRD_v1.2.pdf', 
      size: isImage ? '1.2 MB' : '2.4 MB',
      type: isImage ? 'image' : 'doc'
    }]);
  };

  const toggleArray = (setter: React.Dispatch<React.SetStateAction<string[]>>, item: string) => {
    setter(prev => prev.includes(item) ? prev.filter(i => i !== item) : [...prev, item]);
  };

  const handleConfirm = () => {
    onComplete({ 
      description: description.trim(), 
      files: uploadedFiles,
      aiBackground: { testTypes: bgTestTypes, platforms: bgPlatforms, modules: bgModules }
    });
  };

  const OptionBadge = ({ active, label, onClick }: { active: boolean; label: string; onClick: () => void }) => (
    <button 
      onClick={onClick}
      className={`px-3 py-1.5 rounded-lg text-[13px] font-medium transition-all border flex items-center gap-1.5 ${
        active 
          ? 'bg-blue-50 border-blue-200 text-blue-700 shadow-[inset_0_1px_2px_rgba(255,255,255,0.5)]' 
          : 'bg-slate-50 border-slate-200/60 text-slate-600 hover:bg-slate-100 hover:border-slate-300'
      }`}
    >
      {active && <CheckCircle2 className="w-3.5 h-3.5" />}
      {label}
    </button>
  );

  return (
    <div className="w-full h-full flex flex-col items-center py-12 px-6 overflow-y-auto bg-[#FBFBFC]">
      <div className="max-w-[1000px] w-full">
        <div className="mb-10 text-center space-y-4">
          <div className="w-12 h-12 bg-white rounded-2xl mx-auto flex items-center justify-center border border-slate-200 shadow-sm text-blue-600">
            <Sparkles className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-semibold text-slate-800 tracking-tight">
            创建智能分析任务
          </h1>
          <p className="text-slate-500 text-[14px] font-light max-w-lg mx-auto leading-relaxed">
            输入需求描述并补充测试上下文，AI 将为您提供极高可用性的测试点大纲与测试用例文档。
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-[1fr_360px] gap-6 items-start">
          {/* Main Input Area */}
          <div className="bg-white rounded-2xl border border-slate-200/80 shadow-[0_4px_24px_rgba(0,0,0,0.02)] p-7 space-y-7">
            <div className="space-y-3">
              <label className="text-[14px] font-semibold text-slate-800 flex items-center gap-2">
                 主核心分析对象 <span className="text-rose-500">*</span>
              </label>
              <textarea 
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="例如：本次迭代主要重构了微信扫码支付与余额支付的混合扣款流程，需要重点验证异常网络断开的退款状态，以及多次扫码的并发拦截..."
                className="w-full bg-slate-50/50 border border-slate-200/80 rounded-xl p-4 text-[14px] text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all placeholder:text-slate-400 shadow-inner resize-none h-32 leading-relaxed"
              />
            </div>

            <div className="space-y-3">
               <label className="text-[14px] font-semibold text-slate-800 flex items-center gap-2">
                 参考材料上传 <span className="text-slate-400 font-normal text-[12px]">(选填)</span>
              </label>
              <div 
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
                className={`relative rounded-xl border-2 border-dashed transition-all duration-200 flex flex-col items-center justify-center py-10 bg-slate-50/50 group hover:border-blue-400 hover:bg-blue-50/30 ${
                  isDragging ? 'border-blue-500 bg-blue-50/50 scale-[1.01] shadow-sm' : 'border-slate-200'
                }`}
              >
                <div className={`w-10 h-10 rounded-full mb-3 flex items-center justify-center transition-colors ${isDragging ? 'bg-blue-100 text-blue-600' : 'bg-white border border-slate-200 text-slate-400 shadow-sm group-hover:bg-blue-50 group-hover:text-blue-500 group-hover:border-blue-100'}`}>
                  <UploadCloud className="w-5 h-5" />
                </div>
                <h4 className="text-[14px] font-medium text-slate-700 mb-1">拖拽 PRD、原型图或设计规范至此处</h4>
                <p className="text-[12px] text-slate-400">支持 PDF, Word, Markdown, PNG, JPG (最大 50MB)</p>
              </div>

              {/* Uploaded Files */}
              {uploadedFiles.length > 0 && (
                <div className="grid grid-cols-2 gap-3 mt-4">
                  {uploadedFiles.map(file => (
                    <div key={file.id} className="flex items-center gap-3 p-2.5 rounded-xl bg-white border border-slate-200 shadow-sm group hover:border-blue-300 transition-colors">
                      <div className="w-8 h-8 rounded-lg bg-slate-50 flex items-center justify-center text-slate-500 shrink-0 border border-slate-100">
                         {file.type === 'image' ? <ImageIcon className="w-4 h-4 text-emerald-500" /> : <FileText className="w-4 h-4 text-blue-500" />}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-[13px] font-medium text-slate-700 truncate">{file.name}</p>
                        <p className="text-[11px] text-slate-400 mt-0.5">{file.size}</p>
                      </div>
                      <button 
                        onClick={() => setUploadedFiles(prev => prev.filter(f => f.id !== file.id))}
                        className="w-6 h-6 rounded-full flex items-center justify-center text-slate-400 hover:bg-slate-100 hover:text-red-500 transition-all opacity-0 group-hover:opacity-100"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* AI Cognitive Background Area (Enhanced Navigation Equivalent) */}
          <div className="bg-gradient-to-b from-slate-50 to-white rounded-2xl border border-slate-200/80 shadow-[0_4px_24px_rgba(0,0,0,0.02)] p-6 space-y-6 sticky top-6">
             <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                <h3 className="text-[14px] font-semibold text-slate-800 flex items-center gap-2">
                   <Settings2 className="w-4 h-4 text-blue-500" />
                   AI 认知背景增强
                </h3>
                <span className="text-[11px] text-slate-400 font-medium bg-slate-100 px-2 py-0.5 rounded-md">选填</span>
             </div>
             
             <div className="space-y-4">
                <div className="space-y-2.5">
                   <label className="text-[13px] font-medium text-slate-600 flex items-center gap-1.5">
                      <Target className="w-3.5 h-3.5" /> 期望测试类型 (可多选)
                   </label>
                   <div className="flex flex-wrap gap-2">
                     {['功能测试', 'UI测试', '接口测试', '性能测试', '安全测试'].map(t => (
                       <OptionBadge key={t} active={bgTestTypes.includes(t)} label={t} onClick={() => toggleArray(setBgTestTypes, t)} />
                     ))}
                   </div>
                </div>

                <div className="space-y-2.5">
                   <label className="text-[13px] font-medium text-slate-600 flex items-center gap-1.5">
                      <MonitorSmartphone className="w-3.5 h-3.5" /> 目标环境/平台
                   </label>
                   <div className="flex flex-wrap gap-2">
                     {['Web端', 'H5/Mobile', '微信小程序', 'iOS', 'Android'].map(t => (
                       <OptionBadge key={t} active={bgPlatforms.includes(t)} label={t} onClick={() => toggleArray(setBgPlatforms, t)} />
                     ))}
                   </div>
                </div>

                <div className="space-y-2.5">
                   <label className="text-[13px] font-medium text-slate-600 flex items-center gap-1.5">
                      <Boxes className="w-3.5 h-3.5" /> 关联系统域与模块
                   </label>
                   <div className="flex flex-wrap gap-2">
                     {['用户中心', '支付结算', '营销系统', '库存模块', '客服域'].map(t => (
                       <OptionBadge key={t} active={bgModules.includes(t)} label={t} onClick={() => toggleArray(setBgModules, t)} />
                     ))}
                   </div>
                </div>
             </div>

             <div className="pt-4 border-t border-slate-100">
                <button 
                  onClick={handleConfirm}
                  disabled={!description.trim()}
                  className="w-full flex items-center justify-center gap-2 bg-blue-600 text-white py-3 rounded-xl text-[14px] font-medium shadow-[0_2px_10px_rgba(37,99,235,0.25)] hover:bg-blue-700 active:scale-[0.98] transition-all disabled:opacity-50 disabled:pointer-events-none group"
                >
                  <Sparkles className="w-4 h-4 text-blue-200 group-hover:text-white transition-colors" />
                  <span>{description.trim() ? '提交配置并生成分析' : '请先输入主核心分析对象'}</span>
                </button>
             </div>
          </div>
        </div>
      </div>
    </div>
  );
}
