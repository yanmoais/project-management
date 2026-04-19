import React, { useState } from 'react';
import { 
  CheckSquare, FileText, Search, Filter, 
  Check, X, Eye, Clock, AlertCircle
} from 'lucide-react';
import { Card, CardContent, Button, Badge, cn } from '../components/ui';

const drafts = [
  { id: 'DRF-2041', title: 'Q3 Product Strategy Update', author: 'Alice Chen', type: 'Strategy', status: 'pending', date: '2 hours ago', priority: 'high' },
  { id: 'DRF-2040', title: 'API Documentation v2.1', author: 'Bob Smith', type: 'Docs', status: 'approved', date: 'Yesterday', priority: 'medium' },
  { id: 'DRF-2039', title: 'Security Incident Report', author: 'Charlie Davis', type: 'Report', status: 'rejected', date: '2 days ago', priority: 'high' },
  { id: 'DRF-2038', title: 'New Onboarding Flow', author: 'Diana Evans', type: 'Design', status: 'pending', date: '3 days ago', priority: 'low' },
  { id: 'DRF-2037', title: 'Quarterly OKRs Review', author: 'Eve Foster', type: 'Review', status: 'pending', date: '5 days ago', priority: 'medium' },
];

export function Approval() {
  const [selectedDraft, setSelectedDraft] = useState<string | null>(null);

  return (
    <div className="flex h-[calc(100vh-3.5rem)] overflow-hidden">
      {/* Main List Area */}
      <div className={cn("flex-1 flex flex-col transition-all duration-300", selectedDraft ? "w-2/3 border-r border-border/50" : "w-full")}>
        {/* Header & Stats */}
        <div className="p-8 pb-4 space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-2">
                <CheckSquare size={24} className="text-primary" />
                审批工作台
              </h1>
              <p className="text-muted-foreground mt-1 text-sm">
                管理知识草稿的流转，审查内容并进行决策。
              </p>
            </div>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" className="gap-2">
                <Clock size={14} /> 批量审批
              </Button>
            </div>
          </div>

          <div className="grid grid-cols-4 gap-4">
            {[
              { label: '待审批', count: 12, color: 'text-warning' },
              { label: '今日新增', count: 5, color: 'text-info' },
              { label: '已通过', count: 148, color: 'text-success' },
              { label: '已驳回', count: 23, color: 'text-error' },
            ].map((stat, i) => (
              <Card key={i} className="bg-card shadow-sm border-border/60">
                <CardContent className="p-4 flex items-center justify-between">
                  <span className="text-sm font-medium text-muted-foreground">{stat.label}</span>
                  <span className={cn("text-xl font-bold", stat.color)}>{stat.count}</span>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Filters */}
          <div className="flex items-center gap-4 pt-4 border-t border-border/50">
            <div className="relative flex-1 max-w-md">
              <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <input 
                type="text" 
                placeholder="搜索标题、作者或 ID..." 
                className="w-full pl-9 pr-4 py-2 bg-secondary/30 border border-border/50 rounded-md text-sm focus:outline-none focus:ring-1 focus:ring-primary transition-all"
              />
            </div>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" className="h-9 gap-2">
                <Filter size={14} /> 状态: 待审批
              </Button>
              <Button variant="outline" size="sm" className="h-9 gap-2">
                类型: 全部
              </Button>
            </div>
          </div>
        </div>

        {/* Table Area */}
        <div className="flex-1 overflow-auto px-8 pb-8">
          <table className="w-full text-sm text-left relative border-collapse">
            <thead className="text-xs text-muted-foreground bg-secondary border-y border-border/60 sticky top-0 z-10">
              <tr>
                <th className="px-4 py-3 font-medium">草稿 ID</th>
                <th className="px-4 py-3 font-medium">标题与类型</th>
                <th className="px-4 py-3 font-medium">作者</th>
                <th className="px-4 py-3 font-medium">状态</th>
                <th className="px-4 py-3 font-medium">提交时间</th>
                <th className="px-4 py-3 font-medium text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/40">
              {drafts.map((draft, i) => (
                <tr 
                  key={i} 
                  className={cn(
                    "hover:bg-secondary/40 transition-colors group cursor-pointer",
                    selectedDraft === draft.id ? "bg-secondary/60" : ""
                  )}
                  onClick={() => setSelectedDraft(draft.id)}
                >
                  <td className="px-4 py-4 font-mono text-muted-foreground group-hover:text-primary transition-colors">
                    {draft.id}
                  </td>
                  <td className="px-4 py-4">
                    <div className="font-medium text-foreground">{draft.title}</div>
                    <div className="flex items-center gap-2 mt-1">
                      <Badge variant="outline" className="text-[10px] h-4 py-0 px-1 border-border/60">
                        {draft.type}
                      </Badge>
                      {draft.priority === 'high' && <Badge variant="error" className="text-[10px] h-4 py-0 px-1">High Priority</Badge>}
                    </div>
                  </td>
                  <td className="px-4 py-4 text-muted-foreground flex items-center gap-2">
                    <div className="w-6 h-6 rounded-full bg-secondary flex items-center justify-center text-[10px] font-bold">
                      {draft.author.charAt(0)}
                    </div>
                    {draft.author}
                  </td>
                  <td className="px-4 py-4">
                    <Badge variant={draft.status === 'approved' ? 'success' : draft.status === 'rejected' ? 'error' : 'warning'} className="capitalize">
                      {draft.status}
                    </Badge>
                  </td>
                  <td className="px-4 py-4 text-muted-foreground">{draft.date}</td>
                  <td className="px-4 py-4 text-right">
                    <div className="flex justify-end gap-2 transition-opacity">
                      {draft.status === 'pending' && (
                        <>
                          <Button size="icon" variant="ghost" className="h-8 w-8 text-success hover:text-success hover:bg-success/10 rounded-full" onClick={(e) => { e.stopPropagation(); }}>
                            <Check size={16} />
                          </Button>
                          <Button size="icon" variant="ghost" className="h-8 w-8 text-error hover:text-error hover:bg-error/10 rounded-full" onClick={(e) => { e.stopPropagation(); }}>
                            <X size={16} />
                          </Button>
                        </>
                      )}
                      <Button size="icon" variant="ghost" className="h-8 w-8 text-muted-foreground hover:text-primary rounded-full" onClick={(e) => { e.stopPropagation(); setSelectedDraft(draft.id); }}>
                        <Eye size={16} />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Details Drawer (Right Panel) */}
      {selectedDraft && (
        <div className="w-1/3 bg-card border-l border-border/60 flex flex-col h-full animate-in slide-in-from-right relative z-20 shadow-lg overflow-hidden">
          <div className="p-4 border-b border-border/60 flex items-center justify-between sticky top-0 bg-card z-10">
            <div className="flex items-center gap-2">
              <FileText size={18} className="text-muted-foreground" />
              <h2 className="font-medium text-sm text-foreground">草稿详情</h2>
            </div>
            <Button variant="ghost" size="icon" className="h-8 w-8 rounded-full" onClick={() => setSelectedDraft(null)}>
              <X size={16} />
            </Button>
          </div>
          
          <div className="flex-1 overflow-auto p-6">
            <div className="space-y-6">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <Badge variant="warning">Pending Approval</Badge>
                  <span className="text-xs font-mono text-muted-foreground">{selectedDraft}</span>
                </div>
                <h3 className="text-xl font-semibold mb-1 text-foreground">Q3 Product Strategy Update</h3>
                <p className="text-sm text-muted-foreground flex items-center gap-2">
                  <span className="w-5 h-5 rounded-full bg-secondary flex items-center justify-center text-[10px] font-bold text-foreground">A</span>
                  Alice Chen • 提交于 2小时前
                </p>
              </div>

              <div className="bg-warning-bg/30 p-4 rounded-md border border-warning/30">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-warning mb-3 flex items-center gap-2">
                  <AlertCircle size={14} /> 风险提示
                </h4>
                <p className="text-sm text-foreground/80">
                  此文档包含未公开的 Q3 财务预测数据，请确保审批人具有相应权限层级。建议抄送法务团队审核。
                </p>
              </div>

              <div>
                <h4 className="text-sm font-semibold mb-2 border-b border-border/60 pb-2 text-foreground">内容预览</h4>
                <div className="prose prose-sm max-w-none text-muted-foreground">
                  <p>In Q3, our primary focus shifts towards consolidating the enterprise features introduced in Q2, while simultaneously opening up the API platform for third-party developers.</p>
                  <ul className="list-disc pl-5 my-2 space-y-1">
                    <li>Launch Developer Portal (Target: Aug 15)</li>
                    <li>Deprecate v1 API Endpoints</li>
                    <li>Introduce Tiered Pricing for API access</li>
                  </ul>
                  <p>Financial projections indicate a potential 15% ARR growth directly attributable to these ecosystem initiatives...</p>
                </div>
              </div>

              <div>
                <h4 className="text-sm font-semibold mb-2 border-b border-border/60 pb-2 text-foreground">审批历史</h4>
                <div className="space-y-4 pt-2">
                  <div className="flex gap-3">
                    <div className="w-8 flex flex-col items-center">
                      <div className="w-2 h-2 rounded-full bg-success ring-4 ring-success/20"></div>
                      <div className="w-px h-full bg-border/60 my-1"></div>
                    </div>
                    <div className="pb-4">
                      <p className="text-sm font-medium text-foreground">部门主管初审通过</p>
                      <p className="text-xs text-muted-foreground mt-0.5">David Lee • 1小时前</p>
                      <p className="text-xs mt-1 p-2 bg-secondary rounded border border-border/60 text-foreground">"Looks good to proceed."</p>
                    </div>
                  </div>
                  <div className="flex gap-3">
                    <div className="w-8 flex flex-col items-center">
                      <div className="w-2 h-2 rounded-full bg-warning ring-4 ring-warning/20 animate-pulse"></div>
                    </div>
                    <div>
                      <p className="text-sm font-medium text-foreground">等待法务审核</p>
                      <p className="text-xs text-muted-foreground mt-0.5">Assigned to Legal Team</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="p-4 border-t border-border/60 bg-card sticky bottom-0 flex gap-3 z-10">
            <Button variant="outline" className="flex-1 border-error/50 text-error hover:bg-error-bg hover:text-error bg-background">
              驳回
            </Button>
            <Button className="flex-1 bg-success text-white hover:bg-success/90">
              批准发布
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
