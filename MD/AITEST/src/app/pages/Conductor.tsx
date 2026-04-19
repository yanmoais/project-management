import React, { useState } from 'react';
import { 
  Terminal, Search, Zap, Play, RotateCcw, Copy, 
  ChevronRight, ArrowRight, AlertTriangle, Server,
  ChevronDown
} from 'lucide-react';
import { Card, CardContent, Button, Badge, cn } from '../components/ui';
import * as DropdownMenu from '@radix-ui/react-dropdown-menu';

const connectedHermes = [
  { id: 'h1', name: 'Dev_Hermes', status: 'online', tags: ['v2.1', 'Development'] },
  { id: 'h2', name: 'Ops_Hermes', status: 'online', tags: ['v2.1', 'Production'] },
  { id: 'h3', name: 'Test_Hermes', status: 'offline', tags: ['v2.0', 'QA'] },
];

export function Conductor() {
  const [input, setInput] = useState('');
  const [activeHermes, setActiveHermes] = useState(connectedHermes[0]);
  
  return (
    <div className="flex flex-col h-[calc(100vh-3.5rem)]">
      {/* Hero Input Area */}
      <div className="flex-none p-8 pb-6 border-b border-border/60 bg-card shadow-sm z-10">
        <div className="max-w-4xl mx-auto space-y-6">
          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-foreground flex items-center gap-2">
                <Terminal size={24} className="text-info" />
                指令中心
              </h1>
              <p className="text-muted-foreground mt-2 text-sm">
                选择 Hermes 实例执行工作流编排，管理快速指令与查看实时运行日志。
              </p>
            </div>
            
            {/* Hermes Instance Selector */}
            <DropdownMenu.Root>
              <DropdownMenu.Trigger asChild>
                <Button variant="outline" className="h-10 gap-2 font-mono text-xs border-border/60 hover:bg-secondary/50">
                  <div className={cn("w-2 h-2 rounded-full", activeHermes.status === 'online' ? 'bg-success' : 'bg-muted-foreground')} />
                  {activeHermes.name}
                  <ChevronDown size={14} className="text-muted-foreground ml-1" />
                </Button>
              </DropdownMenu.Trigger>
              <DropdownMenu.Portal>
                <DropdownMenu.Content className="w-56 bg-card border border-border shadow-lg rounded-md p-1 mt-2 z-50 text-sm font-sans animate-in fade-in-80 zoom-in-95">
                  <DropdownMenu.Label className="px-2 py-2 text-xs font-semibold text-muted-foreground">Connected Instances</DropdownMenu.Label>
                  <DropdownMenu.Separator className="h-px bg-border/50 my-1" />
                  {connectedHermes.map(inst => (
                    <DropdownMenu.Item 
                      key={inst.id}
                      onClick={() => setActiveHermes(inst)}
                      disabled={inst.status === 'offline'}
                      className={cn(
                        "flex items-center justify-between px-2 py-2 rounded-sm cursor-pointer outline-none transition-colors",
                        inst.status === 'offline' ? "opacity-50 cursor-not-allowed" : "hover:bg-secondary focus:bg-secondary"
                      )}
                    >
                      <div className="flex items-center gap-2 font-mono text-xs">
                        <div className={cn("w-1.5 h-1.5 rounded-full", inst.status === 'online' ? 'bg-success' : 'bg-muted-foreground')} />
                        <span className={activeHermes.id === inst.id ? "font-semibold text-primary" : ""}>{inst.name}</span>
                      </div>
                      {activeHermes.id === inst.id && <ChevronRight size={14} className="text-info" />}
                    </DropdownMenu.Item>
                  ))}
                </DropdownMenu.Content>
              </DropdownMenu.Portal>
            </DropdownMenu.Root>
          </div>

          <div className="relative group">
            <div className="absolute inset-0 bg-info/10 rounded-lg blur-md opacity-0 group-focus-within:opacity-100 transition-opacity" />
            <div className="relative flex flex-col bg-background border border-border/80 rounded-lg shadow-sm focus-within:border-info focus-within:ring-1 focus-within:ring-info transition-all overflow-hidden">
              <div className="flex items-center px-4 pt-3 pb-1 border-b border-border/60 bg-secondary/30">
                <span className="text-[10px] font-medium text-muted-foreground uppercase tracking-wider flex items-center gap-1.5">
                  <Server size={12} /> Target: <strong className="text-foreground">{activeHermes.name}</strong>
                </span>
              </div>
              <div className="flex items-center">
                <div className="pl-4 text-muted-foreground">
                  <ChevronRight size={18} className="text-info" />
                </div>
                <input 
                  type="text" 
                  value={input}
                  onChange={e => setInput(e.target.value)}
                  placeholder={`输入斜杠指令, 目标实例 ${activeHermes.name} e.g. /run workflow --env prod`} 
                  className="w-full bg-transparent border-none outline-none py-4 px-3 text-sm font-mono placeholder:font-sans placeholder:text-muted-foreground/60 text-foreground"
                  autoFocus
                />
                <div className="pr-2">
                  <Button size="sm" className="h-8 gap-1 bg-primary text-primary-foreground" disabled={!input || activeHermes.status !== 'online'}>
                    <Play size={14} /> 执行 <kbd className="hidden sm:inline-flex ml-1 text-[10px] bg-background/20 px-1 rounded">Enter</kbd>
                  </Button>
                </div>
              </div>
            </div>
          </div>
          
          {/* Quick Commands */}
          <div className="flex gap-2 overflow-x-auto pb-2 -mx-2 px-2 snap-x scrollbar-hide">
            {[
              { cmd: '/deploy prod', desc: '部署生产环境', icon: Zap, color: 'text-warning' },
              { cmd: '/sync db', desc: '同步数据库', icon: RotateCcw, color: 'text-info' },
              { cmd: '/restart workers', desc: '重启节点', icon: Terminal, color: 'text-error' }
            ].map((q, i) => (
              <button key={i} className="flex-none snap-start flex items-center gap-2.5 px-3 py-2 bg-secondary/30 hover:bg-secondary border border-border/40 rounded-md transition-colors group whitespace-nowrap">
                <q.icon size={14} className={q.color} />
                <div className="flex flex-col items-start text-left">
                  <span className="font-mono text-xs text-primary">{q.cmd}</span>
                  <span className="text-[10px] text-muted-foreground group-hover:text-foreground/80 transition-colors">{q.desc}</span>
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Main Content Area: Split View for History and Logs */}
      <div className="flex-1 flex min-h-0 bg-background">
        {/* History Sidebar */}
        <div className="w-80 border-r border-border/60 flex flex-col bg-card shadow-sm z-0">
          <div className="p-4 border-b border-border/60 flex items-center justify-between">
            <h3 className="text-sm font-medium">执行历史</h3>
            <Badge variant="outline" className="text-[10px] h-5">Today</Badge>
          </div>
          <div className="flex-1 overflow-auto">
            {[
              { id: 'run-7f8a9b', cmd: '/deploy prod', time: '10:45 AM', status: 'running', user: 'Admin', instance: 'Dev_Hermes' },
              { id: 'run-2c3d4e', cmd: '/sync db --dry-run', time: '09:20 AM', status: 'failed', user: 'System', instance: 'Ops_Hermes' },
              { id: 'run-5f6g7h', cmd: '/restart workers', time: 'Yesterday', status: 'success', user: 'Dev', instance: 'Dev_Hermes' },
            ].map((run, i) => (
              <div key={i} className={cn("p-4 border-b border-border/30 cursor-pointer hover:bg-secondary/40 transition-colors", i === 0 ? "bg-secondary/20 border-l-2 border-l-info" : "")}>
                <div className="flex justify-between items-start mb-2">
                  <span className="font-mono text-xs text-primary group-hover:text-info transition-colors">{run.cmd}</span>
                  <span className="text-[10px] text-muted-foreground">{run.time}</span>
                </div>
                <div className="flex justify-between items-center text-xs">
                  <div className="flex flex-col">
                    <span className="text-muted-foreground font-mono text-[10px]">ID: {run.id}</span>
                    <span className="text-muted-foreground text-[10px]">tgt: {run.instance}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {run.status === 'running' && <div className="w-1.5 h-1.5 rounded-full bg-warning animate-ping" />}
                    {run.status === 'success' && <div className="w-1.5 h-1.5 rounded-full bg-success" />}
                    {run.status === 'failed' && <div className="w-1.5 h-1.5 rounded-full bg-error" />}
                    <span className={cn("capitalize font-medium", run.status === 'running' && 'text-warning')}>{run.status}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Live Logs Panel */}
        <div className="flex-1 flex flex-col min-w-0 bg-[#09090b] text-[#fafafa] relative z-10 border-l border-border/60">
          <div className="h-12 border-b border-border/20 flex items-center justify-between px-4 bg-background/50 backdrop-blur-sm z-20">
            <div className="flex items-center gap-3">
              <Badge variant="warning" className="animate-pulse bg-warning-bg/20 text-warning border-warning/30 shadow-none">Running</Badge>
              <span className="font-mono text-xs text-muted-foreground">run-7f8a9b @ {activeHermes.name}</span>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="ghost" size="sm" className="h-7 text-xs gap-1.5 text-muted-foreground hover:text-foreground">
                <Copy size={12} /> Copy
              </Button>
              <Button variant="outline" size="sm" className="h-7 text-xs text-error border-error/20 hover:bg-error/10 hover:text-error bg-transparent">
                Stop
              </Button>
            </div>
          </div>
          
          <div className="flex-1 p-4 font-mono text-xs overflow-auto relative">
            <div className="absolute top-4 right-4 max-w-xs bg-warning-bg/10 border border-warning/20 p-3 rounded-md flex gap-2 items-start text-warning shadow-lg backdrop-blur-md">
              <AlertTriangle size={14} className="shrink-0 mt-0.5" />
              <div className="text-[11px] font-sans leading-tight">
                <strong>同步冲突提示</strong><br/>
                本地缓存与服务器不一致，这可能导致执行结果有延迟。
              </div>
            </div>

            <div className="space-y-1.5 text-[#a1a1aa]">
              <div className="flex gap-4">
                <span className="text-[#a1a1aa]/60 w-16 shrink-0">10:45:01</span>
                <span className="text-info">[INFO]</span>
                <span className="text-[#fafafa]">Starting workflow deployment for env: prod...</span>
              </div>
              <div className="flex gap-4">
                <span className="text-[#a1a1aa]/60 w-16 shrink-0">10:45:02</span>
                <span className="text-info">[INFO]</span>
                <span>Connecting to remote cluster...</span>
              </div>
              <div className="flex gap-4">
                <span className="text-[#a1a1aa]/60 w-16 shrink-0">10:45:03</span>
                <span className="text-success">[SUCCESS]</span>
                <span className="text-success">Connected. Authenticating via token...</span>
              </div>
              <div className="flex gap-4">
                <span className="text-[#a1a1aa]/60 w-16 shrink-0">10:45:05</span>
                <span className="text-info">[INFO]</span>
                <span>Pulling latest images from registry (hash: 8f92bd3)</span>
              </div>
              <div className="flex gap-4">
                <span className="text-[#a1a1aa]/60 w-16 shrink-0">10:45:12</span>
                <span className="text-warning">[WARN]</span>
                <span className="text-warning">Image size exceeds 500MB, deployment may take longer.</span>
              </div>
              <div className="flex gap-4 animate-pulse mt-4">
                <span className="text-[#a1a1aa]/60 w-16 shrink-0">10:45:14</span>
                <span className="text-info">[INFO]</span>
                <span className="text-[#fafafa]">Extracting layers... [========  ] 80%</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
