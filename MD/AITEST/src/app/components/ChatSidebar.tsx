import React, { useState, useRef, useEffect } from "react";
import { motion } from "motion/react";
import {
  Send,
  Bot,
  User,
  Sparkles,
  Loader2,
  FolderTree,
  FileText,
  X,
  Clock,
  MessageSquare,
  Plus,
  ChevronLeft,
} from "lucide-react";
import { ChatMessage, AnalysisContext } from "../types";

interface ChatSidebarProps {
  messages: ChatMessage[];
  onSendMessage: (msg: string) => void;
  isGenerating: boolean;
  context: AnalysisContext | null;
  onClearContext: () => void;
  showHistory: boolean;
  onStartNewSession: () => void;
}

export function ChatSidebar({
  messages,
  onSendMessage,
  isGenerating,
  context,
  onClearContext,
  showHistory,
  onStartNewSession,
}: ChatSidebarProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!showHistory) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isGenerating, context, showHistory]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isGenerating) return;
    onSendMessage(input);
    setInput("");
  };

  // Mock History Data
  const historySessions = [
    {
      id: "1",
      title: "登录模块重构测试",
      date: "2小时前",
      active: false,
    },
    {
      id: "2",
      title: "拼团支付流程验证",
      date: "昨天",
      active: false,
    },
    {
      id: "3",
      title: "V3.0 大促活动页",
      date: "3天前",
      active: false,
    },
  ];

  if (showHistory) {
    return (
      <div className="w-[380px] flex-shrink-0 bg-white border-r border-slate-200/80 flex flex-col z-10 h-full relative shadow-[1px_0_10px_rgba(0,0,0,0.02)]">
        <header className="px-6 py-[22px] border-b border-slate-100 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <div className="bg-blue-600 p-2 rounded-xl text-white shadow-sm">
              <Sparkles className="w-5 h-5" />
            </div>
            <h1 className="font-semibold text-slate-800 tracking-tight text-[17px]">
              AI指令中心
            </h1>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto p-4 space-y-2 bg-[#FBFBFC]">
          <div className="px-2 py-3">
            <div className="flex items-center justify-between mb-4">
              <span className="text-[12px] font-semibold text-slate-400 uppercase tracking-wider">
                近期历史会话
              </span>
            </div>
            <div className="space-y-1.5">
              {historySessions.map((session) => (
                <button
                  key={session.id}
                  className="w-full flex items-start gap-3 p-3.5 rounded-xl hover:bg-white border border-transparent hover:border-slate-200 hover:shadow-sm transition-all text-left group"
                >
                  <MessageSquare className="w-[18px] h-[18px] text-slate-400 group-hover:text-blue-500 mt-0.5 shrink-0 transition-colors" />
                  <div className="flex-1 min-w-0">
                    <p className="text-[14px] font-medium text-slate-700 truncate group-hover:text-blue-700 transition-colors">
                      {session.title}
                    </p>
                    <p className="text-[11px] text-slate-400 mt-1 flex items-center gap-1.5">
                      <Clock className="w-3 h-3" />{" "}
                      {session.date}
                    </p>
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="p-5 bg-white border-t border-slate-100 shadow-[0_-4px_24px_rgba(0,0,0,0.02)]">
          <button
            onClick={onStartNewSession}
            className="w-full flex items-center justify-center gap-2 bg-slate-900 text-white rounded-xl py-3.5 text-[14px] font-medium hover:bg-slate-800 active:scale-[0.98] transition-all shadow-sm group"
          >
            <Plus className="w-4 h-4 group-hover:rotate-90 transition-transform" />
            开启新分析会话
          </button>
          <p className="text-center text-[12px] text-slate-400 mt-4 leading-relaxed font-light px-2">
            您可以在右侧配置上下文
            <br />
            或直接开启空白会话与 Agent 对话。
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="w-[380px] flex-shrink-0 bg-slate-900 border-r border-slate-800/80 flex flex-col z-10 h-full relative shadow-[4px_0_24px_rgba(0,0,0,0.2)]">
      <header className="px-5 py-4 border-b border-slate-800/60 flex items-center justify-between bg-slate-900/90 backdrop-blur-md sticky top-0 z-20">
        <div className="flex items-center gap-3">
          <button
            onClick={onClearContext}
            className="w-8 h-8 rounded-lg flex items-center justify-center text-slate-400 hover:text-white hover:bg-slate-800 border border-transparent hover:border-slate-700 transition-all group"
            title="返回历史列表"
          >
            <ChevronLeft className="w-4 h-4 group-hover:-translate-x-0.5 transition-transform" />
          </button>
          <div className="flex flex-col">
            <h1 className="font-semibold text-slate-100 tracking-tight text-[14px]">
              当前会话
            </h1>
            <span className="text-[11px] text-blue-400 flex items-center gap-1.5 font-medium">
              <div className="w-1.5 h-1.5 bg-blue-500 rounded-full animate-pulse shadow-[0_0_8px_rgba(59,130,246,0.8)]" />{" "}
              分析中
            </span>
          </div>
        </div>
      </header>

      {/* Main chat log - pure dark theme */}
      <div className="flex-1 overflow-y-auto p-5 space-y-6 scrollbar-thin scrollbar-thumb-slate-700 bg-slate-900">
        {messages.map((msg) => (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            key={msg.id}
            className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
          >
            <div
              className={`flex items-start max-w-[92%] gap-3 ${msg.role === "user" ? "flex-row-reverse" : ""}`}
            >
              <div
                className={`shrink-0 rounded-full w-8 h-8 flex items-center justify-center border shadow-sm ${msg.role === "user" ? "bg-white text-slate-900 border-transparent" : "bg-slate-800 text-blue-400 border-slate-700"}`}
              >
                {msg.role === "user" ? (
                  <User className="w-[18px] h-[18px]" />
                ) : (
                  <Bot className="w-[18px] h-[18px]" />
                )}
              </div>
              <div
                className={`rounded-2xl px-4 py-3 text-[14px] leading-relaxed shadow-sm
                ${msg.role === "user" ? "bg-white border border-transparent text-slate-900 rounded-tr-sm font-medium" : "bg-slate-800/80 text-slate-200 rounded-tl-sm border border-slate-700/80 font-light"}`}
              >
                {msg.content}
                {msg.action && (
                  <div className="mt-3 pt-3 border-t border-slate-700/60 flex justify-end">
                    <span className="text-[12px] font-medium text-blue-400 flex items-center gap-1.5">
                      {msg.action === "view_points"
                        ? "工作区更新：测试点大纲"
                        : "工作区更新：测试用例文档"}
                      <div className="w-1.5 h-1.5 bg-blue-500 rounded-full shadow-[0_0_6px_rgba(59,130,246,0.6)]" />
                    </span>
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        ))}
        {isGenerating && (
          <div className="flex flex-col items-start">
            <div className="flex items-start max-w-[92%] gap-3">
              <div className="shrink-0 rounded-full w-8 h-8 flex items-center justify-center border bg-slate-800 text-blue-400 border-slate-700 shadow-sm">
                <Bot className="w-[18px] h-[18px]" />
              </div>
              <div className="rounded-2xl px-5 py-3.5 text-[14px] shadow-sm bg-slate-800/80 border border-slate-700/80 text-slate-300 rounded-tl-sm flex items-center gap-2.5">
                <div className="flex items-center gap-1.5">
                  <div
                    className="w-1.5 h-1.5 bg-blue-400 rounded-full animate-bounce"
                    style={{ animationDelay: "0ms" }}
                  />
                  <div
                    className="w-1.5 h-1.5 bg-blue-400 rounded-full animate-bounce"
                    style={{ animationDelay: "150ms" }}
                  />
                  <div
                    className="w-1.5 h-1.5 bg-blue-400 rounded-full animate-bounce"
                    style={{ animationDelay: "300ms" }}
                  />
                </div>
              </div>
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="p-4 bg-slate-900 border-t border-slate-800 shadow-[0_-4px_24px_rgba(0,0,0,0.2)]">
        {/* Context Pills Area */}
        {context &&
          (context.description || context.files.length > 0) && (
            <div className="mb-3 flex flex-wrap gap-2 items-center">
              <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider mr-1">
                当前上下文:
              </div>
              {context.description && (
                <div className="flex items-center gap-1.5 bg-slate-800 border border-slate-700 text-slate-300 px-2 py-1 rounded text-[12px]">
                  <FolderTree className="w-3 h-3 text-blue-400" />
                  <span
                    className="max-w-[100px] truncate"
                    title={context.description}
                  >
                    {context.description}
                  </span>
                </div>
              )}
              {context.files.length > 0 && (
                <div className="flex items-center gap-1.5 bg-slate-800 border border-slate-700 text-slate-300 px-2 py-1 rounded text-[12px]">
                  <FileText className="w-3 h-3 text-purple-400" />
                  <span>{context.files.length} 份文档</span>
                </div>
              )}
            </div>
          )}

        <form
          onSubmit={handleSubmit}
          className="relative group"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isGenerating}
            placeholder="输入分析指令..."
            className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-[14px] rounded-xl py-3.5 pl-4 pr-12 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-all placeholder:text-slate-500 disabled:opacity-60 disabled:cursor-not-allowed shadow-inner"
          />
          <button
            type="submit"
            disabled={!input.trim() || isGenerating}
            className="absolute right-2 top-2 bottom-2 w-10 flex items-center justify-center bg-blue-600 text-white rounded-lg hover:bg-blue-500 disabled:opacity-40 disabled:hover:bg-blue-600 transition-colors shadow-sm group-focus-within:bg-blue-500 group-focus-within:hover:bg-blue-400"
          >
            <Send className="w-4 h-4 ml-0.5" />
          </button>
        </form>
        <div className="text-center mt-3">
          <span className="text-[11px] text-slate-500 font-medium">
            支持多轮对话与增量生成 • Shift+Enter 换行
          </span>
        </div>
      </div>
    </div>
  );
}