/**
 * 流水线状态面板 HTML 片段生成器。
 *
 * 生成嵌入到现有 AgentChatView Webview 的流水线状态区域 HTML，
 * 包含节点进度条、供应商配额指示器和编排模式切换控件。
 *
 * 设计原则：
 * - 完全使用 VS Code 主题变量，自适应深/浅色主题
 * - 纯 CSS 动画，不依赖外部库
 * - 通过 postMessage 与扩展通信
 */

/* ------------------------------------------------------------------ */
/*  CSS 样式片段                                                       */
/* ------------------------------------------------------------------ */

/**
 * 生成流水线状态面板的 CSS 样式。
 *
 * 返回：
 *   string: CSS 样式字符串。
 */
export function buildPipelineStatusStyles(): string {
  return /* css */ `
    /* ====== 流水线状态面板 ====== */
    .pipeline-status-panel {
      padding: 8px 12px;
      border-bottom: 1px solid var(--vscode-panel-border, #333);
      background: var(--vscode-sideBar-background);
    }

    .pipeline-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 6px;
    }

    .pipeline-header-left {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      font-weight: 600;
      color: var(--vscode-foreground);
    }

    .pipeline-mode-badge {
      font-size: 10px;
      padding: 1px 6px;
      border-radius: 8px;
      font-weight: 500;
    }

    .pipeline-mode-badge.manual {
      background: var(--vscode-badge-background, #4d4d4d);
      color: var(--vscode-badge-foreground, #fff);
    }

    .pipeline-mode-badge.ai-manager {
      background: var(--vscode-textLink-foreground, #3794ff);
      color: #fff;
    }

    .pipeline-progress-bar {
      height: 4px;
      border-radius: 2px;
      background: var(--vscode-progressBar-background, #0e70c0);
      overflow: hidden;
      margin-bottom: 6px;
    }

    .pipeline-progress-fill {
      height: 100%;
      border-radius: 2px;
      background: var(--vscode-textLink-foreground, #3794ff);
      transition: width 0.3s ease;
    }

    .pipeline-progress-fill.completed {
      background: #2f8f5b;
    }

    .pipeline-progress-fill.failed {
      background: #c74343;
    }

    /* 节点列表 */
    .pipeline-nodes {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-bottom: 8px;
    }

    .pipeline-node-dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      border: 1px solid var(--vscode-panel-border, #555);
      position: relative;
      cursor: pointer;
    }

    .pipeline-node-dot[data-status="pending"] {
      background: var(--vscode-input-background, #3c3c3c);
    }

    .pipeline-node-dot[data-status="running"] {
      background: var(--vscode-textLink-foreground, #3794ff);
      animation: pulse-dot 1.2s ease-in-out infinite;
    }

    .pipeline-node-dot[data-status="completed"] {
      background: #2f8f5b;
    }

    .pipeline-node-dot[data-status="failed"] {
      background: #c74343;
    }

    .pipeline-node-dot[data-status="skipped"] {
      background: #888;
      opacity: 0.5;
    }

    .pipeline-node-dot[data-status="waiting"] {
      background: #b87915;
      animation: pulse-dot 1.5s ease-in-out infinite;
    }

    .pipeline-node-tooltip {
      display: none;
      position: absolute;
      bottom: 16px;
      left: 50%;
      transform: translateX(-50%);
      background: var(--vscode-editorWidget-background, #252526);
      color: var(--vscode-foreground);
      padding: 4px 8px;
      border-radius: 4px;
      font-size: 11px;
      white-space: nowrap;
      z-index: 100;
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.3);
      pointer-events: none;
    }

    .pipeline-node-dot:hover .pipeline-node-tooltip {
      display: block;
    }

    @keyframes pulse-dot {
      0%, 100% { opacity: 1; }
      50% { opacity: 0.5; }
    }

    /* ====== 供应商状态栏 ====== */
    .provider-status-bar {
      display: flex;
      gap: 8px;
      padding: 4px 12px;
      font-size: 11px;
      color: var(--vscode-descriptionForeground);
      border-bottom: 1px solid var(--vscode-panel-border, #333);
    }

    .provider-status-item {
      display: flex;
      align-items: center;
      gap: 4px;
      flex: 1;
    }

    .provider-status-label {
      flex-shrink: 0;
      max-width: 80px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .provider-usage-bar {
      flex: 1;
      height: 6px;
      border-radius: 3px;
      background: var(--vscode-input-background, #3c3c3c);
      overflow: hidden;
    }

    .provider-usage-fill {
      height: 100%;
      border-radius: 3px;
      transition: width 0.3s ease, background-color 0.3s ease;
    }

    .provider-usage-fill.normal {
      background: #2f8f5b;
    }

    .provider-usage-fill.warning {
      background: #b87915;
    }

    .provider-usage-fill.danger {
      background: #c74343;
    }

    .provider-usage-percent {
      flex-shrink: 0;
      min-width: 30px;
      text-align: right;
    }

    /* ====== 模式切换控件 ====== */
    .mode-switch {
      display: flex;
      align-items: center;
      gap: 4px;
      font-size: 11px;
      cursor: pointer;
      padding: 2px 6px;
      border-radius: 4px;
      background: var(--vscode-input-background, #3c3c3c);
      color: var(--vscode-foreground);
      border: 1px solid var(--vscode-panel-border, #555);
      user-select: none;
    }

    .mode-switch:hover {
      background: var(--vscode-list-hoverBackground, #2a2d2e);
    }

    .mode-switch-indicator {
      width: 6px;
      height: 6px;
      border-radius: 50%;
    }

    .mode-switch-indicator.manual {
      background: var(--vscode-badge-background, #4d4d4d);
    }

    .mode-switch-indicator.ai-manager {
      background: var(--vscode-textLink-foreground, #3794ff);
    }
  `;
}

/* ------------------------------------------------------------------ */
/*  HTML 片段                                                          */
/* ------------------------------------------------------------------ */

/**
 * 生成流水线状态面板的 HTML 结构。
 *
 * 初始状态为空，由 JavaScript 动态填充。
 *
 * 返回：
 *   string: HTML 片段字符串。
 */
export function buildPipelineStatusHtml(): string {
  return /* html */ `
    <div id="pipeline-status-panel" class="pipeline-status-panel" style="display: none;">
      <div class="pipeline-header">
        <div class="pipeline-header-left">
          <span>📋 流水线状态</span>
          <span id="pipeline-mode-badge" class="pipeline-mode-badge"></span>
        </div>
        <div id="pipeline-step-counter" style="font-size: 11px; color: var(--vscode-descriptionForeground);"></div>
      </div>
      <div class="pipeline-progress-bar">
        <div id="pipeline-progress-fill" class="pipeline-progress-fill" style="width: 0%;"></div>
      </div>
      <div id="pipeline-nodes" class="pipeline-nodes"></div>
    </div>

    <div id="provider-status-bar" class="provider-status-bar" style="display: none;"></div>
  `;
}

/* ------------------------------------------------------------------ */
/*  JavaScript 逻辑片段                                                */
/* ------------------------------------------------------------------ */

/**
 * 生成流水线状态面板的前端 JavaScript 逻辑。
 *
 * 该脚本在 Webview 内运行，负责：
 * - 接收扩展推送的消息并更新 DOM
 * - 处理用户交互（模式切换、节点点击）
 *
 * 返回：
 *   string: JavaScript 代码字符串。
 */
export function buildPipelineStatusScript(): string {
  return /* javascript */ `
    // ====== 流水线状态面板逻辑 ======

    /** 处理流水线状态更新消息 */
    function handlePipelineStatusUpdate(pipeline) {
      const panel = document.getElementById('pipeline-status-panel');
      if (!panel) return;

      panel.style.display = '';

      // 更新模式徽标
      const badge = document.getElementById('pipeline-mode-badge');
      if (badge) {
        badge.textContent = pipeline.mode === 'ai-manager' ? 'AI 编排' : '手动';
        badge.className = 'pipeline-mode-badge ' + pipeline.mode;
      }

      // 更新步骤计数
      const counter = document.getElementById('pipeline-step-counter');
      if (counter) {
        counter.textContent = pipeline.completedSteps + ' / ' + pipeline.totalSteps;
      }

      // 更新进度条
      const fill = document.getElementById('pipeline-progress-fill');
      if (fill) {
        const percent = pipeline.totalSteps > 0
          ? Math.round((pipeline.completedSteps / pipeline.totalSteps) * 100)
          : 0;
        fill.style.width = percent + '%';
        fill.className = 'pipeline-progress-fill';
        if (pipeline.status === 'completed') fill.classList.add('completed');
        else if (pipeline.status === 'failed') fill.classList.add('failed');
      }

      // 更新节点圆点
      const nodesContainer = document.getElementById('pipeline-nodes');
      if (nodesContainer) {
        nodesContainer.innerHTML = '';
        for (const node of pipeline.nodes) {
          const dot = document.createElement('div');
          dot.className = 'pipeline-node-dot';
          dot.setAttribute('data-status', node.status);
          dot.setAttribute('data-node-id', node.nodeId);

          const tooltip = document.createElement('div');
          tooltip.className = 'pipeline-node-tooltip';
          let tooltipText = node.nodeName;
          if (node.roleName) tooltipText += ' (' + node.roleName + ')';
          if (node.status === 'running') tooltipText += ' 🔄';
          else if (node.status === 'completed') tooltipText += ' ✅';
          else if (node.status === 'failed') tooltipText += ' ❌';
          else if (node.status === 'waiting') tooltipText += ' ⏳';
          tooltip.textContent = tooltipText;

          dot.appendChild(tooltip);
          nodesContainer.appendChild(dot);
        }
      }
    }

    /** 处理单个节点状态变更消息 */
    function handleNodeStatusChange(nodeId, status) {
      const dot = document.querySelector('.pipeline-node-dot[data-node-id="' + nodeId + '"]');
      if (dot) {
        dot.setAttribute('data-status', status);
      }
    }

    /** 处理供应商状态消息 */
    function handleProviderStatus(providers) {
      const bar = document.getElementById('provider-status-bar');
      if (!bar) return;

      if (!providers || providers.length === 0) {
        bar.style.display = 'none';
        return;
      }

      bar.style.display = '';
      bar.innerHTML = '📊 ';

      for (const p of providers) {
        const item = document.createElement('div');
        item.className = 'provider-status-item';

        const label = document.createElement('span');
        label.className = 'provider-status-label';
        label.textContent = p.connectionName;

        const barOuter = document.createElement('div');
        barOuter.className = 'provider-usage-bar';

        const barFill = document.createElement('div');
        barFill.className = 'provider-usage-fill';
        barFill.style.width = Math.min(p.usagePercent, 100) + '%';
        if (p.usagePercent >= 90) barFill.classList.add('danger');
        else if (p.usagePercent >= 70) barFill.classList.add('warning');
        else barFill.classList.add('normal');

        barOuter.appendChild(barFill);

        const percent = document.createElement('span');
        percent.className = 'provider-usage-percent';
        percent.textContent = Math.round(p.usagePercent) + '%';

        item.appendChild(label);
        item.appendChild(barOuter);
        item.appendChild(percent);
        bar.appendChild(item);
      }
    }

    // 注册到消息处理器（假设父域有 vscode acquireApi）
    if (typeof window.__pipelineMessageHandlers === 'undefined') {
      window.__pipelineMessageHandlers = {
        'pipeline:status-update': function(msg) { handlePipelineStatusUpdate(msg.pipeline); },
        'node:status-change': function(msg) { handleNodeStatusChange(msg.nodeId, msg.status); },
        'provider:status': function(msg) { handleProviderStatus(msg.providers); },
      };
    }
  `;
}
