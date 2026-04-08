import re
import sys

def main():
    file_path = 'dev-team-agent/src/ui/taskCenterTreeProvider.ts'
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # We want to replace everything from `private buildHtml(): string {` to the end of the file
    # or to the closing brace of the class. Wait, buildHtml is the last method of the class.
    # Let's find `private buildHtml(): string {`
    
    start_index = content.find('private buildHtml(): string {')
    if start_index == -1:
        print("Could not find buildHtml")
        return
    
    prefix = content[:start_index]
    
    new_html_method = """private buildHtml(): string {
    return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DevTeam Agent</title>
  <style>
    :root { color-scheme: light dark; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 0;
      font-family: var(--vscode-font-family);
      color: var(--vscode-foreground);
      background: var(--vscode-sideBar-background);
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }
    
    /* 顶部导航条 */
    .top-nav {
      flex: 0 0 auto;
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 8px 12px;
      background: var(--vscode-editor-background);
      border-bottom: 1px solid var(--vscode-panel-border);
    }
    .nav-title { font-weight: 600; font-size: 13px; }
    .nav-actions { display: flex; gap: 4px; }
    .icon-btn {
      background: transparent;
      border: 1px solid transparent;
      color: var(--vscode-icon-foreground);
      padding: 4px 8px;
      border-radius: 4px;
      cursor: pointer;
      font-size: 12px;
    }
    .icon-btn:hover {
      background: var(--vscode-toolbar-hoverBackground);
    }
    
    /* 动态工作流状态展示区 */
    .workflow-section {
      flex: 0 0 auto;
      padding: 12px;
      border-bottom: 1px solid var(--vscode-panel-border);
      background: var(--vscode-sideBar-background);
    }
    .section-title {
      font-size: 11px;
      text-transform: uppercase;
      color: var(--vscode-descriptionForeground);
      margin-bottom: 8px;
      letter-spacing: 0.05em;
    }
    .nodes-container {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }
    .wf-node {
      display: inline-flex;
      align-items: center;
      padding: 4px 8px;
      border-radius: 4px;
      font-size: 11px;
      font-weight: 500;
      border: 1px solid var(--vscode-widget-border);
      background: var(--vscode-editorWidget-background);
    }
    .wf-node.status-idle { border-color: #888888; color: #888888; }
    .wf-node.status-running { border-color: #4CAF50; color: #4CAF50; background: rgba(76, 175, 80, 0.1); }
    .wf-node.status-error { border-color: #F44336; color: #F44336; background: rgba(244, 67, 54, 0.1); }
    .wf-arrow { color: var(--vscode-descriptionForeground); font-size: 14px; }
    
    /* Kanban 容器区 */
    .kanban-section {
      flex: 1 1 auto;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .kanban-scroll {
      flex: 1;
      display: flex;
      gap: 10px;
      padding: 12px;
      overflow-x: auto;
      overflow-y: hidden;
    }
    .kanban-column {
      flex: 1;
      min-width: 200px;
      display: flex;
      flex-direction: column;
      background: color-mix(in srgb, var(--vscode-editor-background) 60%, transparent);
      border-radius: 6px;
      border: 1px solid var(--vscode-panel-border);
    }
    .column-header {
      padding: 8px 10px;
      font-size: 12px;
      font-weight: 600;
      border-bottom: 1px solid var(--vscode-panel-border);
      background: var(--vscode-editorWidget-background);
      border-top-left-radius: 6px;
      border-top-right-radius: 6px;
      display: flex;
      justify-content: space-between;
    }
    .task-count {
      background: var(--vscode-badge-background);
      color: var(--vscode-badge-foreground);
      padding: 1px 6px;
      border-radius: 10px;
      font-size: 10px;
    }
    .column-body {
      flex: 1;
      overflow-y: auto;
      padding: 8px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    
    /* 任务卡片 */
    .task-card {
      background: var(--vscode-editorWidget-background);
      border: 1px solid var(--vscode-widget-border);
      border-radius: 4px;
      padding: 8px;
      font-size: 12px;
      cursor: pointer;
      box-shadow: 0 1px 3px rgba(0,0,0,0.1);
    }
    .task-card.active {
      border-color: var(--vscode-focusBorder);
    }
    .task-title { font-weight: 600; margin-bottom: 4px; line-height: 1.3; }
    .task-desc { color: var(--vscode-descriptionForeground); font-size: 11px; margin-bottom: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .task-meta { display: flex; justify-content: space-between; font-size: 10px; color: var(--vscode-descriptionForeground); }
    
    /* 日志及控制台区 (底部收缩) */
    .console-section {
      flex: 0 0 120px;
      border-top: 1px solid var(--vscode-panel-border);
      background: var(--vscode-editor-background);
      display: flex;
      flex-direction: column;
    }
    .console-header {
      padding: 4px 12px;
      font-size: 11px;
      text-transform: uppercase;
      font-weight: 600;
      color: var(--vscode-descriptionForeground);
      background: var(--vscode-editorWidget-background);
      border-bottom: 1px solid var(--vscode-panel-border);
    }
    .console-logs {
      flex: 1;
      overflow-y: auto;
      padding: 8px 12px;
      font-family: var(--vscode-editor-font-family);
      font-size: 11px;
      line-height: 1.4;
    }
    .log-line { margin-bottom: 4px; }
    .log-time { color: var(--vscode-descriptionForeground); margin-right: 6px; }
    .empty-text { color: var(--vscode-descriptionForeground); padding: 10px; text-align: center; font-size: 11px; }
    
  </style>
</head>
<body>
  
  <!-- 顶部导航条 -->
  <div class="top-nav">
    <div class="nav-title">DevTeam Agent</div>
    <div class="nav-actions">
      <button class="icon-btn" data-command="devTeam.openConfig" title="配置中心">⚙ 配置</button>
      <button class="icon-btn" data-command="devTeam.discoverModels" title="刷新模型">↻ 刷新</button>
      <button class="icon-btn" data-command="devTeam.toggleAgentTools" title="启用/禁用 Agent">🤖 Agent</button>
    </div>
  </div>
  
  <!-- 动态工作流展示 -->
  <div class="workflow-section">
    <div class="section-title">Active Workflow</div>
    <div class="nodes-container" id="workflowNodes">
      <!-- 动态插入节点 -->
    </div>
  </div>
  
  <!-- 三栏 Kanban -->
  <div class="kanban-section">
    <div class="kanban-scroll">
      <!-- 列表 1: TaskList (计划/就绪) -->
      <div class="kanban-column">
        <div class="column-header">
          <span>Task List</span>
          <span class="task-count" id="count-todo">0</span>
        </div>
        <div class="column-body" id="col-todo"></div>
      </div>
      
      <!-- 列表 2: TaskProgress (运行中/阻塞) -->
      <div class="kanban-column">
        <div class="column-header">
          <span>Task Progress</span>
          <span class="task-count" id="count-progress">0</span>
        </div>
        <div class="column-body" id="col-progress"></div>
      </div>
      
      <!-- 列表 3: Review (核阅/完成) -->
      <div class="kanban-column">
        <div class="column-header">
          <span>Review</span>
          <span class="task-count" id="count-review">0</span>
        </div>
        <div class="column-body" id="col-review"></div>
      </div>
    </div>
  </div>
  
  <!-- 极简日志输出 -->
  <div class="console-section">
    <div class="console-header">Run Logs</div>
    <div class="console-logs" id="consoleLogs">
      <div class="empty-text">等待运行...</div>
    </div>
  </div>

  <script>
    const vscode = acquireVsCodeApi();
    
    let state = {
      mcpStatus: {},
      runs: [],
      recentEvents: [],
      tasks: [],
      workflows: [],
      roles: []
    };

    window.addEventListener('message', event => {
      const msg = event.data;
      if (msg.type === 'state') {
        state = msg.state;
        render();
      }
    });
    
    // Command delegation
    document.querySelectorAll('[data-command]').forEach(btn => {
      btn.addEventListener('click', e => {
        vscode.postMessage({ type: 'runCommand', command: e.currentTarget.dataset.command });
      });
    });

    vscode.postMessage({ type: 'ready' });

    function render() {
      renderWorkflow();
      renderKanban();
      renderLogs();
    }
    
    function renderWorkflow() {
      const container = document.getElementById('workflowNodes');
      // Dummy derivation from roles or current running tasks
      // For a real representation, would match config.workflows. 
      // We will render simple mock sequence based on running events or default workflow name.
      container.innerHTML = '';
      
      // Let's create a minimal generic workflow visualization
      const targetStr = state.defaultWorkflowName || 'Default Flow';
      const isRunning = state.tasks.some(t => t.displayStatus === 'running');
      const hasError = state.tasks.some(t => t.displayStatus === 'blocked');
      
      const nodeStatus = hasError ? 'status-error' : (isRunning ? 'status-running' : 'status-idle');
      
      container.innerHTML = \`
         <div class="wf-node \${nodeStatus}">Start</div>
         <div class="wf-arrow">→</div>
         <div class="wf-node \${nodeStatus}">\${targetStr}</div>
         <div class="wf-arrow">→</div>
         <div class="wf-node status-idle">End</div>
      \`;
    }
    
    function renderKanban() {
      const colTodo = document.getElementById('col-todo');
      const colProgress = document.getElementById('col-progress');
      const colReview = document.getElementById('col-review');
      
      colTodo.innerHTML = ''; colProgress.innerHTML = ''; colReview.innerHTML = '';
      let cTodo=0, cProg=0, cRev=0;
      
      state.tasks.forEach(task => {
         const el = document.createElement('div');
         el.className = 'task-card';
         el.innerHTML = \`
            <div class="task-title">\${escapeHtml(task.title || 'Untitled')}</div>
            <div class="task-desc">\${escapeHtml(task.description || 'No description')}</div>
            <div class="task-meta">
              <span>\${escapeHtml(task.ownerRoleName || 'Unassigned')}</span>
              <span>\${escapeHtml(task.displayStatus)}</span>
            </div>
         \`;
         
         const status = task.displayStatus;
         if (status === 'planned' || status === 'ready') {
            colTodo.appendChild(el); cTodo++;
         } else if (status === 'running' || status === 'blocked') {
            colProgress.appendChild(el); cProg++;
         } else {
            colReview.appendChild(el); cRev++;
         }
      });
      
      document.getElementById('count-todo').innerText = cTodo;
      document.getElementById('count-progress').innerText = cProg;
      document.getElementById('count-review').innerText = cRev;
    }
    
    function renderLogs() {
      const container = document.getElementById('consoleLogs');
      if (!state.recentEvents || state.recentEvents.length === 0) {
        container.innerHTML = '<div class="empty-text">No recent events.</div>';
        return;
      }
      container.innerHTML = '';
      state.recentEvents.forEach(evt => {
         const el = document.createElement('div');
         el.className = 'log-line';
         const timeStr = new Date(evt.timestamp).toLocaleTimeString();
         el.innerHTML = \`<span class="log-time">[\${timeStr}]</span> <span>\${escapeHtml(evt.title || evt.type)} - \${escapeHtml(evt.detail || '')}</span>\`;
         container.appendChild(el);
      });
      container.scrollTop = container.scrollHeight;
    }

    function escapeHtml(value) {
      return String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }
  </script>
</body>
</html>`;
  }
}
"""

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(prefix + new_html_method)

    print("Success rewriting UI!")

if __name__ == "__main__":
    main()
