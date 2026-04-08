import * as vscode from 'vscode';
import { RuntimeLogService } from '../runtime/runtimeLogService.js';
import type { RuntimeEvent } from '../runtime/runtimeEvents.js';
import type { TaskCenterMcpStatus } from './taskCenterTreeProvider.js';

/**
 * 单次运行摘要定义。
 */
interface RuntimeRunSummary {
  runId: string;
  workflowName: string;
  workflowId: string;
  goal: string;
  status: 'planned' | 'running' | 'waiting' | 'completed' | 'failed' | 'idle';
  startedAt: string;
  updatedAt: string;
  eventCount: number;
}

/**
 * Webview 消息定义。
 */
interface RuntimeLogViewMessage {
  type: 'ready' | 'refresh' | 'clear';
}

/**
 * 运行日志面板提供器。
 *
 * 以时间线形式展示工作流推进、等待审批和补丁桥接事件。
 */
export class RuntimeLogViewProvider
  implements vscode.WebviewViewProvider, vscode.Disposable
{
  static readonly viewType = 'devTeam.runtimeLogs';

  private readonly disposables: vscode.Disposable[] = [];
  private view: vscode.WebviewView | undefined;

  /**
   * 初始化运行日志视图提供器。
   *
   * Args:
   * runtimeLogService: 运行日志服务。
   * getMcpStatus: 获取 MCP 状态的回调。
   */
  constructor(
    private readonly runtimeLogService: RuntimeLogService,
    private readonly getMcpStatus: () => TaskCenterMcpStatus,
  ) {
    this.disposables.push(
      this.runtimeLogService.onDidChange(() => {
        void this.postState();
      }),
    );
  }

  /**
   * 解析并渲染 Webview 视图。
   *
   * Args:
   * webviewView: 当前视图实例。
   *
   * Returns:
   * 返回解析完成后的 Promise。
   */
  async resolveWebviewView(webviewView: vscode.WebviewView): Promise<void> {
    this.view = webviewView;
    webviewView.webview.options = {
      enableScripts: true,
    };
    webviewView.webview.html = this.buildHtml();

    webviewView.webview.onDidReceiveMessage(
      async (message: RuntimeLogViewMessage) => {
        if (message.type === 'clear') {
          await this.runtimeLogService.clear();
          return;
        }

        await this.postState();
      },
      undefined,
      this.disposables,
    );

    webviewView.onDidDispose(() => {
      this.view = undefined;
    }, undefined, this.disposables);

    await this.postState();
  }

  /**
   * 主动刷新视图状态。
   *
   * Returns:
   * 返回刷新完成后的 Promise。
   */
  async refresh(): Promise<void> {
    await this.postState();
  }

  /**
   * 释放视图资源。
   *
   * Returns:
   * 无返回值。
   */
  dispose(): void {
    while (this.disposables.length > 0) {
      this.disposables.pop()?.dispose();
    }
  }

  /**
   * 向前端推送最新状态。
   *
   * Returns:
   * 返回推送完成后的 Promise。
   */
  private async postState(): Promise<void> {
    if (!this.view) {
      return;
    }

    const events = await this.runtimeLogService.readEvents(500);
    const runs = this.buildRunSummaries(events);
    const globalEvents = events.filter((item) => !item.runId).slice(-40);

    await this.view.webview.postMessage({
      type: 'state',
      state: {
        events,
        runs,
        globalEvents,
        logFilePath: this.runtimeLogService.getLogFilePath(),
        mcpStatus: this.getMcpStatus(),
      },
    });
  }

  /**
   * 构造运行摘要列表。
   *
   * Args:
   * events: 运行态事件列表。
   *
   * Returns:
   * 返回按最近更新时间倒序排列的运行摘要。
   */
  private buildRunSummaries(events: RuntimeEvent[]): RuntimeRunSummary[] {
    const grouped = new Map<string, RuntimeEvent[]>();

    for (const event of events) {
      if (!event.runId) {
        continue;
      }

      const current = grouped.get(event.runId) ?? [];
      current.push(event);
      grouped.set(event.runId, current);
    }

    return Array.from(grouped.entries())
      .map(([runId, runEvents]) => {
        const orderedEvents = [...runEvents].sort((left, right) =>
          left.timestamp.localeCompare(right.timestamp),
        );
        const first = orderedEvents[0];
        const last = orderedEvents[orderedEvents.length - 1];

        return {
          runId,
          workflowName: first.workflowName ?? first.workflowId ?? '未命名工作流',
          workflowId: first.workflowId ?? '',
          goal: first.goal ?? last.goal ?? '未记录目标',
          status: this.resolveRunStatus(orderedEvents),
          startedAt: first.timestamp,
          updatedAt: last.timestamp,
          eventCount: orderedEvents.length,
        };
      })
      .sort((left, right) => right.updatedAt.localeCompare(left.updatedAt));
  }

  /**
   * 推导单次运行状态。
   *
   * Args:
   * events: 某次运行的事件数组。
   *
   * Returns:
   * 返回推导后的运行状态。
   */
  private resolveRunStatus(
    events: RuntimeEvent[],
  ): RuntimeRunSummary['status'] {
    const lastEvent = events.at(-1);
    const currentNodeId = this.resolveCurrentNodeId(events);

    if (!lastEvent) {
      return 'idle';
    }

    if (
      lastEvent.type === 'workflow-failed'
      || lastEvent.type === 'mcp-tool-failed'
    ) {
      return 'failed';
    }

    if (lastEvent.type === 'workflow-waiting') {
      return 'waiting';
    }

    if (
      lastEvent.type === 'workflow-completed'
      || lastEvent.type === 'mcp-tool-completed'
    ) {
      return 'completed';
    }

    if (lastEvent.type === 'workflow-planned') {
      return 'planned';
    }

    if (currentNodeId) {
      return 'running';
    }

    if (
      lastEvent.type === 'workflow-started'
      || lastEvent.type === 'workflow-resumed'
      || lastEvent.type === 'node-started'
      || lastEvent.type === 'model-call-started'
      || lastEvent.type === 'model-call-prompt'
      || lastEvent.type === 'model-call-delta'
      || lastEvent.type === 'mcp-tool-invoked'
    ) {
      return 'running';
    }

    if (
      lastEvent.type === 'node-completed'
      || lastEvent.type === 'model-call-completed'
    ) {
      return 'completed';
    }

    return 'planned';
  }

  /**
   * 解析当前仍处于执行态的节点标识。
   *
   * Args:
   * events: 某次运行的事件数组。
   *
   * Returns:
   * 返回当前仍未结束的节点标识；若不存在则返回 undefined。
   */
  private resolveCurrentNodeId(events: RuntimeEvent[]): string | undefined {
    let currentNodeId: string | undefined;

    for (const event of events) {
      if (event.type === 'node-started' && event.nodeId) {
        currentNodeId = event.nodeId;
        continue;
      }

      if (
        event.type === 'node-completed'
        && event.nodeId
        && event.nodeId === currentNodeId
      ) {
        currentNodeId = undefined;
      }
    }

    return currentNodeId;
  }

  /**
   * 构造 Webview HTML。
   *
   * Returns:
   * 返回 HTML 字符串。
   */
  private buildHtml(): string {
    return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>运行日志</title>
  <style>
    :root {
      color-scheme: light dark;
      --panel-bg: var(--vscode-sideBar-background);
      --surface: color-mix(in srgb, var(--vscode-sideBar-background) 88%, var(--vscode-editor-background));
      --surface-strong: color-mix(in srgb, var(--vscode-sideBar-background) 76%, var(--vscode-editor-background));
      --border: color-mix(in srgb, var(--vscode-panel-border) 88%, transparent);
      --text: var(--vscode-foreground);
      --muted: var(--vscode-descriptionForeground);
      --accent: var(--vscode-textLink-foreground);
      --success: #2f8f5b;
      --warning: #b87915;
      --danger: #c74343;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; height: 100%; background: var(--panel-bg); color: var(--text); font-family: var(--vscode-font-family, sans-serif); font-size: var(--vscode-font-size, 13px); }
    body { overflow: hidden; }
    button, select, summary { font: inherit; color: inherit; }
    [hidden] { display: none !important; }

    .shell { height: 100vh; display: flex; flex-direction: column; }
    .topbar { display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; flex-shrink: 0; }
    .topbar-title { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); }
    .icon-toolbar { display: flex; align-items: center; gap: 4px; }
    .icon-btn { width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center; border: none; border-radius: 5px; background: transparent; color: var(--muted); cursor: pointer; padding: 0; font-size: 12px; }
    .icon-btn:hover { background: var(--surface); color: var(--text); }
    .icon-btn.danger:hover { color: var(--danger); background: color-mix(in srgb, var(--danger) 12%, var(--surface)); }

    .meta-bar { padding: 0 12px 6px; display: flex; flex-wrap: wrap; gap: 6px; font-size: 11px; color: var(--muted); flex-shrink: 0; }
    .meta-tag { padding: 1px 6px; border-radius: 3px; background: var(--surface); }

    .tab-bar { display: flex; gap: 2px; padding: 0 12px 6px; flex-shrink: 0; }
    .tab-btn { padding: 3px 10px; border: none; border-radius: 4px; background: transparent; color: var(--muted); cursor: pointer; font-size: 12px; }
    .tab-btn:hover { background: var(--surface); }
    .tab-btn.active { background: var(--surface); color: var(--text); font-weight: 600; }

    .content-area { flex: 1; min-height: 0; overflow-y: auto; }

    .section-label { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); padding: 6px 12px 4px; }
    .run-list { display: flex; flex-direction: column; }
    .run-item { display: flex; align-items: flex-start; gap: 8px; padding: 5px 12px; cursor: pointer; border: none; background: transparent; text-align: left; color: var(--text); border-left: 2px solid transparent; width: 100%; }
    .run-item:hover { background: var(--surface); }
    .run-item.active { border-left-color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, var(--surface)); }
    .run-dot { font-size: 6px; line-height: 20px; flex-shrink: 0; margin-top: 1px; }
    .run-dot.completed { color: var(--success); }
    .run-dot.running { color: var(--accent); }
    .run-dot.waiting { color: var(--warning); }
    .run-dot.failed { color: var(--danger); }
    .run-dot.planned, .run-dot.idle { color: var(--muted); }
    .run-info { min-width: 0; flex: 1; }
    .run-title { font-size: 12px; line-height: 18px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .run-meta { font-size: 11px; color: var(--muted); line-height: 16px; }

    .status-badge { display: inline-flex; align-items: center; height: 18px; padding: 0 6px; border-radius: 9px; font-size: 10px; font-weight: 500; flex-shrink: 0; }
    .tone-muted { background: color-mix(in srgb, var(--surface-strong) 88%, transparent); color: var(--muted); }
    .tone-success { background: color-mix(in srgb, var(--success) 18%, var(--surface)); color: var(--success); }
    .tone-warning { background: color-mix(in srgb, var(--warning) 18%, var(--surface)); color: var(--warning); }
    .tone-danger { background: color-mix(in srgb, var(--danger) 18%, var(--surface)); color: var(--danger); }
    .tone-info { background: color-mix(in srgb, var(--accent) 14%, var(--surface)); color: var(--accent); }

    .detail-section { padding: 8px 12px; display: flex; flex-direction: column; gap: 6px; }
    .summary-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 6px 10px; background: var(--surface); border-radius: 6px; border: 1px solid var(--border); }
    .summary-label { font-size: 11px; color: var(--muted); }
    .summary-value { font-size: 12px; font-weight: 600; }

    .event-list { display: flex; flex-direction: column; gap: 4px; }
    .event-card { padding: 6px 10px; border-radius: 6px; border: 1px solid var(--border); background: var(--surface); }
    .event-card.info { border-left: 3px solid var(--accent); }
    .event-card.success { border-left: 3px solid var(--success); }
    .event-card.warning { border-left: 3px solid var(--warning); }
    .event-card.error { border-left: 3px solid var(--danger); }
    .event-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
    .event-title { font-size: 12px; font-weight: 600; line-height: 1.4; }
    .event-time { font-size: 10px; color: var(--muted); }
    .event-detail { font-size: 11px; color: var(--muted); white-space: pre-wrap; word-break: break-word; line-height: 1.5; margin-top: 3px; }
    .event-kv { font-size: 10px; color: var(--muted); margin-top: 3px; padding-top: 3px; border-top: 1px dashed var(--border); line-height: 1.5; }
    .empty-hint { padding: 12px; color: var(--muted); font-size: 12px; text-align: center; }

    .divider { border-top: 1px solid var(--border); margin: 0 12px; }
  </style>
</head>
<body>
  <div class="shell">
    <header class="topbar">
      <span class="topbar-title">运行日志</span>
      <div class="icon-toolbar">
        <button class="icon-btn" id="refreshButton" title="刷新">⟳</button>
        <button class="icon-btn danger" id="clearButton" title="清空日志">✕</button>
      </div>
    </header>

    <div class="meta-bar">
      <span class="meta-tag" id="mcpStatusText">MCP：未开启</span>
      <span class="meta-tag">运行 <span id="runCount">0</span></span>
      <span class="meta-tag" id="logPath" title="" style="max-width:160px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"></span>
    </div>

    <div class="tab-bar" role="tablist">
      <button class="tab-btn active" role="tab" data-event-tab="timeline">当前运行</button>
      <button class="tab-btn" role="tab" data-event-tab="global">环境事件</button>
    </div>

    <div class="content-area">
      <div class="section-label">最近运行</div>
      <div class="run-list" id="runList"></div>

      <div class="divider"></div>

      <div id="detailArea">
        <div class="detail-section" id="summary"></div>
        <div class="detail-section" id="timelineSection" data-event-panel="timeline">
          <div class="section-label" style="padding:0">运行事件</div>
          <div class="event-list" id="timeline"></div>
        </div>
        <div class="detail-section" id="globalSection" data-event-panel="global" hidden>
          <div class="section-label" style="padding:0">环境事件</div>
          <div class="event-list" id="globalEvents"></div>
        </div>
      </div>
    </div>
  </div>
  <script>
    var vscode = acquireVsCodeApi();
    var state = {
      runs: [],
      events: [],
      globalEvents: [],
      selectedRunId: '',
      logFilePath: '',
      mcpStatus: { enabled: false, available: false, phase: 'disabled', message: '' },
      activeEventTab: 'timeline'
    };

    function escapeHtml(v) {
      return String(v == null ? '' : v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
    }
    function formatTime(v) {
      if (!v) { return '--'; }
      var d = new Date(v);
      if (isNaN(d.getTime())) { return v; }
      return d.toLocaleString('zh-CN', { hour12: false });
    }
    function getMcpPhaseLabel(phase) {
      var m = { 'definition-resolved': '可调用', 'definitions-provided': '等待解析', 'definitions-refresh-requested': '等待发现', 'registered': '已注册', 'api-unavailable': '不可用', 'disabled': '未开启' };
      return m[phase] || '未开启';
    }
    function getStatusLabel(s) {
      var m = { planned: '已规划', running: '执行中', waiting: '等待中', completed: '已完成', failed: '已失败', idle: '空闲' };
      return m[s] || s;
    }
    function statusToneClass(s) {
      return s === 'completed' ? 'tone-success' : s === 'running' ? 'tone-info' : s === 'waiting' ? 'tone-warning' : s === 'failed' ? 'tone-danger' : 'tone-muted';
    }

    function ensureRunSelection() {
      if (!state.runs.length) { state.selectedRunId = ''; return; }
      var exists = state.runs.some(function(r) { return r.runId === state.selectedRunId; });
      if (!exists) { state.selectedRunId = state.runs[0].runId; }
    }

    function applyEventTabState() {
      var active = state.activeEventTab || 'timeline';
      document.querySelectorAll('[data-event-tab]').forEach(function(btn) {
        var isActive = btn.getAttribute('data-event-tab') === active;
        btn.classList.toggle('active', isActive);
      });
      document.querySelectorAll('[data-event-panel]').forEach(function(panel) {
        panel.hidden = panel.getAttribute('data-event-panel') !== active;
      });
    }

    function renderRunList() {
      var el = document.getElementById('runList');
      if (!state.runs.length) {
        el.innerHTML = '<div class="empty-hint">暂无运行记录</div>';
        return;
      }
      el.innerHTML = state.runs.map(function(run) {
        return '<button class="run-item' + (run.runId === state.selectedRunId ? ' active' : '') + '" data-run-id="' + escapeHtml(run.runId) + '">' +
          '<span class="run-dot ' + escapeHtml(run.status) + '">●</span>' +
          '<div class="run-info">' +
            '<div class="run-title">' + escapeHtml(run.workflowName || run.runId) + '</div>' +
            '<div class="run-meta">' + escapeHtml(getStatusLabel(run.status)) + ' · ' + run.eventCount + ' 事件</div>' +
          '</div>' +
          '<span class="status-badge ' + statusToneClass(run.status) + '">' + escapeHtml(getStatusLabel(run.status)) + '</span>' +
        '</button>';
      }).join('');
    }

    function renderSummary() {
      var el = document.getElementById('summary');
      var run = state.runs.find(function(r) { return r.runId === state.selectedRunId; });
      if (!run) { el.innerHTML = '<div class="empty-hint">选择一个运行查看详情</div>'; return; }
      el.innerHTML =
        '<div class="summary-row"><span class="summary-label">工作流</span><span class="summary-value">' + escapeHtml(run.workflowName) + '</span></div>' +
        '<div class="summary-row"><span class="summary-label">状态</span><span class="status-badge ' + statusToneClass(run.status) + '">' + escapeHtml(getStatusLabel(run.status)) + '</span></div>' +
        '<div class="summary-row"><span class="summary-label">目标</span><span class="summary-value" style="font-weight:400;font-size:11px">' + escapeHtml(run.goal) + '</span></div>' +
        '<div class="summary-row"><span class="summary-label">开始</span><span class="summary-value" style="font-weight:400;font-size:11px">' + escapeHtml(formatTime(run.startedAt)) + '</span></div>' +
        '<div class="summary-row"><span class="summary-label">更新</span><span class="summary-value" style="font-weight:400;font-size:11px">' + escapeHtml(formatTime(run.updatedAt)) + '</span></div>';
    }

    function renderEventCards(target, events, emptyText) {
      if (!events.length) { target.innerHTML = '<div class="empty-hint">' + escapeHtml(emptyText) + '</div>'; return; }
      target.innerHTML = events.map(function(ev) {
        var kvEntries = Object.entries(ev.metadata || {});
        return '<article class="event-card ' + escapeHtml(ev.level || 'info') + '">' +
          '<div class="event-head">' +
            '<span class="event-title">' + escapeHtml(ev.title) + '</span>' +
            '<span class="event-time">' + escapeHtml(formatTime(ev.timestamp)) + '</span>' +
          '</div>' +
          (ev.detail ? '<div class="event-detail">' + escapeHtml(ev.detail) + '</div>' : '') +
          (kvEntries.length ? '<div class="event-kv">' + kvEntries.map(function(e) { return escapeHtml(e[0] + '：' + e[1]); }).join('<br>') + '</div>' : '') +
        '</article>';
      }).join('');
    }

    function renderMeta() {
      document.getElementById('mcpStatusText').textContent = 'MCP：' + getMcpPhaseLabel(state.mcpStatus.phase);
      document.getElementById('runCount').textContent = String(state.runs.length);
      var logEl = document.getElementById('logPath');
      logEl.textContent = state.logFilePath ? state.logFilePath.split(/[\\\\/]/).pop() : '';
      logEl.title = state.logFilePath || '';
    }

    function render() {
      ensureRunSelection();
      renderMeta();
      renderRunList();
      renderSummary();
      var runEvents = state.events.filter(function(ev) { return ev.runId === state.selectedRunId; });
      renderEventCards(document.getElementById('timeline'), runEvents, '暂无运行事件');
      renderEventCards(document.getElementById('globalEvents'), state.globalEvents, '暂无环境事件');
      applyEventTabState();
    }

    document.getElementById('runList').addEventListener('click', function(e) {
      var card = e.target.closest('[data-run-id]');
      if (!card) { return; }
      state.selectedRunId = card.getAttribute('data-run-id') || '';
      render();
    });

    document.getElementById('refreshButton').addEventListener('click', function() {
      vscode.postMessage({ type: 'refresh' });
    });

    document.getElementById('clearButton').addEventListener('click', function() {
      if (confirm('确认清空运行日志吗？')) {
        vscode.postMessage({ type: 'clear' });
      }
    });

    document.querySelectorAll('[data-event-tab]').forEach(function(btn) {
      btn.addEventListener('click', function() {
        state.activeEventTab = btn.getAttribute('data-event-tab') || 'timeline';
        applyEventTabState();
      });
    });

    window.addEventListener('message', function(event) {
      var msg = event.data;
      if (!msg || msg.type !== 'state') { return; }
      state.runs = Array.isArray(msg.state.runs) ? msg.state.runs : [];
      state.events = Array.isArray(msg.state.events) ? msg.state.events : [];
      state.globalEvents = Array.isArray(msg.state.globalEvents) ? msg.state.globalEvents : [];
      state.logFilePath = msg.state.logFilePath || '';
      state.mcpStatus = msg.state.mcpStatus || { available: false, message: '' };
      render();
    });

    vscode.postMessage({ type: 'ready' });
  </script>
</body>
</html>`;
  }
}
