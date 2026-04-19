import React from 'react';
import { 
  AlertCircle, AlertTriangle, Info, ShieldAlert,
  Filter, Search, Check, BellOff, VolumeX, ShieldCheck,
  MoreHorizontal
} from 'lucide-react';
import { Card, CardContent, Button, Badge, cn } from '../components/ui';

const alerts = [
  { id: 'ALT-1092', severity: 'critical', message: 'Database Connection Pool Exhausted', service: 'db-primary', time: '2 mins ago', status: 'firing' },
  { id: 'ALT-1091', severity: 'high', message: 'High Memory Usage (>90%)', service: 'worker-a', time: '15 mins ago', status: 'acknowledged' },
  { id: 'ALT-1090', severity: 'medium', message: 'API Latency Spikes Detected', service: 'api-gateway', time: '1 hour ago', status: 'firing' },
  { id: 'ALT-1089', severity: 'low', message: 'Daily Backup Completed with Warnings', service: 'backup-job', time: '3 hours ago', status: 'resolved' },
  { id: 'ALT-1088', severity: 'critical', message: 'Payment Gateway Timeout', service: 'payment-svc', time: '4 hours ago', status: 'resolved' },
];

export function Alerts() {
  return (
    <div className="p-8 space-y-6 max-w-[1600px] mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-2">
            <ShieldAlert size={24} className="text-error" />
            告警中心
          </h1>
          <p className="text-muted-foreground mt-1 text-sm">
            监控系统异常事件，管理告警生命周期并追踪处置记录。
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" className="gap-2">
            <VolumeX size={16} /> 全局静默 (2h)
          </Button>
          <Button className="gap-2 bg-primary">
            <Check size={16} /> 批量确认
          </Button>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {[
          { label: 'Critical', count: 2, icon: AlertCircle, color: 'text-error', bg: 'bg-error-bg/30 border-error/30' },
          { label: 'High', count: 5, icon: AlertTriangle, color: 'text-warning', bg: 'bg-warning-bg/30 border-warning/30' },
          { label: 'Medium', count: 12, icon: AlertTriangle, color: 'text-info', bg: 'bg-info-bg/30 border-info/30' },
          { label: 'Low', count: 34, icon: Info, color: 'text-muted-foreground', bg: 'bg-secondary/50 border-border/60' },
        ].map((stat, i) => (
          <Card key={i} className={cn("shadow-sm", stat.bg)}>
            <CardContent className="p-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <stat.icon size={20} className={stat.color} />
                <span className="font-medium text-foreground uppercase tracking-wider text-xs">{stat.label}</span>
              </div>
              <span className="text-2xl font-bold">{stat.count}</span>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Filters & Actions */}
      <Card className="border-border/60 bg-card shadow-sm">
        <div className="p-4 border-b border-border/60 flex flex-wrap gap-4 items-center justify-between bg-secondary/30">
          <div className="flex items-center gap-4 flex-1">
            <div className="relative flex-1 max-w-md">
              <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <input 
                type="text" 
                placeholder="Search alerts by ID, service, or message..." 
                className="w-full pl-9 pr-4 py-2 bg-background border border-border rounded-md text-sm focus:outline-none focus:ring-1 focus:ring-primary transition-all shadow-sm"
              />
            </div>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" className="h-9 gap-2">
                <Filter size={14} /> Severity: All
              </Button>
              <Button variant="outline" size="sm" className="h-9 gap-2">
                Status: Firing & Ack
              </Button>
              <Button variant="outline" size="sm" className="h-9 gap-2">
                Service: All
              </Button>
            </div>
          </div>
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <span className="flex items-center gap-1.5"><ShieldCheck size={14} className="text-success" /> 24h P99 解决时间: 45m</span>
          </div>
        </div>

        {/* Alerts Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-muted-foreground uppercase bg-secondary/30 border-b border-border">
              <tr>
                <th className="w-12 px-4 py-3 text-center">
                  <input type="checkbox" className="rounded border-border/50 bg-background accent-primary" />
                </th>
                <th className="px-4 py-3 font-medium">Severity</th>
                <th className="px-4 py-3 font-medium">Alert ID & Message</th>
                <th className="px-4 py-3 font-medium">Service</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Time</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/30">
              {alerts.map((alert, i) => (
                <tr key={i} className="hover:bg-secondary/20 transition-colors group">
                  <td className="px-4 py-4 text-center">
                    <input type="checkbox" className="rounded border-border/50 bg-background accent-primary" />
                  </td>
                  <td className="px-4 py-4">
                    <div className="flex items-center gap-2">
                      {alert.severity === 'critical' && <AlertCircle size={16} className="text-error" />}
                      {alert.severity === 'high' && <AlertTriangle size={16} className="text-warning" />}
                      {alert.severity === 'medium' && <AlertTriangle size={16} className="text-info" />}
                      {alert.severity === 'low' && <Info size={16} className="text-muted-foreground" />}
                      <span className="capitalize font-medium text-foreground">{alert.severity}</span>
                    </div>
                  </td>
                  <td className="px-4 py-4">
                    <div className="font-mono text-xs text-muted-foreground mb-1">{alert.id}</div>
                    <div className="font-medium text-foreground hover:text-primary cursor-pointer transition-colors">{alert.message}</div>
                  </td>
                  <td className="px-4 py-4">
                    <Badge variant="outline" className="font-mono text-xs bg-secondary/30">
                      {alert.service}
                    </Badge>
                  </td>
                  <td className="px-4 py-4">
                    <Badge variant={alert.status === 'firing' ? 'error' : alert.status === 'acknowledged' ? 'warning' : 'success'} className="capitalize border-none shadow-sm">
                      {alert.status}
                    </Badge>
                  </td>
                  <td className="px-4 py-4 text-muted-foreground whitespace-nowrap">{alert.time}</td>
                  <td className="px-4 py-4 text-right">
                    <div className="flex items-center justify-end gap-2 transition-opacity">
                      {alert.status === 'firing' && (
                        <Button size="sm" variant="outline" className="h-8 px-2 text-xs hover:bg-success hover:text-success-foreground hover:border-success">
                          Acknowledge
                        </Button>
                      )}
                      <Button size="icon" variant="ghost" className="h-8 w-8 text-muted-foreground hover:text-foreground">
                        <BellOff size={16} />
                      </Button>
                      <Button size="icon" variant="ghost" className="h-8 w-8 text-muted-foreground hover:text-foreground">
                        <MoreHorizontal size={16} />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        
        <div className="p-4 border-t border-border/50 flex items-center justify-between text-sm text-muted-foreground bg-secondary/10">
          <span>Showing 1 to 5 of 5 entries</span>
          <div className="flex gap-1">
            <Button variant="outline" size="sm" disabled className="h-8 w-8 p-0">&lt;</Button>
            <Button variant="outline" size="sm" className="h-8 w-8 p-0 bg-secondary">1</Button>
            <Button variant="outline" size="sm" disabled className="h-8 w-8 p-0">&gt;</Button>
          </div>
        </div>
      </Card>
    </div>
  );
}
