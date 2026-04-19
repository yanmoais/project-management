/**
 * 构造 Agent 聊天视图的 Webview HTML。
 *
 * 样式对齐 VS Code 原生聊天面板：
 * - 会话列表：扁平化圆点 + 标题 + 时间戳。
 * - 输入区：简洁输入框 + 底部控件行。
 * - 下拉框：自定义浮窗选择器（对齐模型选择器风格）。
 * - 待办/交付/附件：步骤指示器 + 文件变更行 + 标签式附件。
 *
 * Args:
 *   cspSource: Webview CSP 来源。
 *
 * Returns:
 *   返回完整 HTML 字符串。
 */
export function buildAgentChatHtml(cspSource: string): string {
  /* ── 图标 SVG ── */
  const iconPlus = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M8 3v10"/><path d="M3 8h10"/></svg>`;
  const iconRefresh = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M13 8a5 5 0 1 1-1.46-3.54"/><path d="M13 3.5v3h-3"/></svg>`;
  const iconSettings = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round"><path d="M8 1.75 9.1 3.6l2.12.42-.7 2.04 1.42 1.62-1.42 1.62.7 2.04-2.12.42L8 14.25l-1.1-1.85-2.12-.42.7-2.04L4.06 8.32 5.48 6.7l-.7-2.04 2.12-.42L8 1.75Z"/><circle cx="8" cy="8" r="2.1"/></svg>`;
  const iconLogs = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round"><path d="M3 2.75h10v10.5H3z"/><path d="M5.5 5.5h5"/><path d="M5.5 8h5"/><path d="M5.5 10.5h3.2"/></svg>`;
  const iconArchive = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 4.5h11"/><path d="M3.5 4.5v7.5c0 .55.45 1 1 1h7c.55 0 1-.45 1-1V4.5"/><path d="M6 7.5h4"/><path d="M5 2.5h6"/></svg>`;
  const iconRestore = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 7.5A5.5 5.5 0 1 0 8 2"/><path d="M2.5 3.5v4h4"/></svg>`;
  const iconAttach = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 8.5 10 5a2.12 2.12 0 1 1 3 3l-5.5 5.5a3.18 3.18 0 0 1-4.5-4.5l6-6"/></svg>`;
  const iconSend = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 13.5 13.5 8 2.5 2.5l2 4.5 4 .9-4 .9-2 4.7Z"/></svg>`;
  const iconWorkflow = `<svg class="icon icon-inline" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><circle cx="3" cy="3" r="1.25"/><circle cx="13" cy="8" r="1.25"/><circle cx="3" cy="13" r="1.25"/><path d="M4.5 3h3a2 2 0 0 1 2 2v1.25"/><path d="M4.5 13h3a2 2 0 0 0 2-2V9.75"/></svg>`;
  const iconMode = `<svg class="icon icon-inline" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4.5h10"/><path d="M5.5 8h5"/><path d="M7 11.5h2"/></svg>`;
  const iconImage = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="3" width="11" height="10" rx="1.5"/><circle cx="6" cy="7" r="1.1"/><path d="m4.5 11 2.5-2.5 1.9 1.9 1.7-1.7 1.9 2.3"/></svg>`;
  const iconChevronDown = `<svg class="icon icon-inline" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6l4 4 4-4"/></svg>`;
  const iconArrowUp = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 13V3"/><path d="M3.5 7.5 8 3l4.5 4.5"/></svg>`;
  const iconFile = `<svg class="icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round"><path d="M4 2.5h5.5l3 3V13.5H4z"/><path d="M9.5 2.5v3h3"/></svg>`;
  const iconChevronRight = `<svg class="icon icon-inline" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4l4 4-4 4"/></svg>`;

  return /* html */ `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src ${cspSource} https: data:; style-src ${cspSource} 'unsafe-inline'; script-src ${cspSource} 'unsafe-inline';" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>聊天</title>
  <style>
    /* ── 基础变量 ── */
    :root {
      color-scheme: light dark;
      --panel-bg: var(--vscode-sideBar-background);
      --surface: color-mix(in srgb, var(--vscode-sideBar-background) 88%, var(--vscode-editor-background));
      --surface-strong: color-mix(in srgb, var(--vscode-sideBar-background) 76%, var(--vscode-editor-background));
      --surface-active: color-mix(in srgb, var(--vscode-textLink-foreground) 12%, var(--surface));
      --border: color-mix(in srgb, var(--vscode-panel-border) 88%, transparent);
      --text: var(--vscode-foreground);
      --muted: var(--vscode-descriptionForeground);
      --accent: var(--vscode-textLink-foreground);
      --success: #2f8f5b;
      --warning: #b87915;
      --danger: #c74343;
      --shadow: rgba(0, 0, 0, 0.16);
      --input-bg: var(--vscode-input-background, var(--surface));
      --input-border: var(--vscode-input-border, var(--border));
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; height: 100%; background: var(--panel-bg); color: var(--text); font-family: var(--vscode-font-family, "Microsoft YaHei UI", "PingFang SC", sans-serif); font-size: var(--vscode-font-size, 13px); }
    body { overflow: hidden; }
    button, textarea, select, summary { font: inherit; color: inherit; }
    [hidden] { display: none !important; }

    /* ── 整体布局 ── */
    .shell { height: 100vh; display: flex; flex-direction: column; }

    /* ── 顶栏 ── */
    .topbar { display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; flex-shrink: 0; }
    .topbar-title { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); }
    .icon-toolbar { display: flex; align-items: center; gap: 4px; }

    /* ── 图标按钮 ── */
    .icon { width: 16px; height: 16px; display: block; }
    .icon-inline { width: 14px; height: 14px; display: block; }
    .icon-btn { width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center; border: none; border-radius: 5px; background: transparent; color: var(--muted); cursor: pointer; padding: 0; }
    .icon-btn:hover, .icon-btn:focus-visible { background: var(--surface); color: var(--text); outline: none; }
    .icon-btn:disabled { opacity: 0.4; cursor: default; }

    /* ── 会话列表（对齐图二扁平样式） ── */
    .session-section { flex-shrink: 0; max-height: 40vh; overflow-y: auto; padding: 0 0 4px; }
    .section-label { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); padding: 6px 12px 4px; }
    .session-list { display: flex; flex-direction: column; }
    .session-item { display: flex; align-items: flex-start; gap: 8px; padding: 5px 12px; cursor: pointer; border: none; background: transparent; text-align: left; color: var(--text); border-left: 2px solid transparent; }
    .session-item:hover { background: var(--surface); }
    .session-item.active { border-left-color: var(--accent); background: var(--surface-active); }
    .session-dot { color: var(--muted); font-size: 6px; line-height: 20px; flex-shrink: 0; margin-top: 1px; }
    .session-info { min-width: 0; flex: 1; }
    .session-title { font-size: 13px; line-height: 20px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .session-time { font-size: 11px; color: var(--muted); line-height: 16px; }

    /* ── 归档折叠 ── */
    .archive-section { border-top: 1px solid var(--border); }
    .archive-toggle { display: flex; align-items: center; gap: 6px; padding: 6px 12px; cursor: pointer; font-size: 11px; color: var(--muted); background: transparent; border: none; width: 100%; text-align: left; }
    .archive-toggle:hover { background: var(--surface); }
    .archive-chevron { transition: transform 150ms ease; display: inline-flex; }
    .archive-section.open .archive-chevron { transform: rotate(90deg); }
    .archive-list { display: none; }
    .archive-section.open .archive-list { display: flex; flex-direction: column; }
    .archive-section .session-item { display: flex; align-items: center; gap: 0; padding: 0; }
    .session-item-main { display: flex; align-items: flex-start; gap: 8px; padding: 5px 0 5px 12px; flex: 1; min-width: 0; cursor: pointer; border: none; background: transparent; text-align: left; color: var(--text); border-left: 2px solid transparent; }
    .session-item-main:hover { background: var(--surface); }
    .archive-del-btn { width: 20px; height: 20px; font-size: 11px; margin-right: 8px; flex-shrink: 0; color: var(--muted); }
    .archive-del-btn:hover { color: var(--danger); background: color-mix(in srgb, var(--danger) 12%, var(--surface)); }

    /* ── 内容区 ── */
    .content-area { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; }
    .thread { padding: 12px; display: flex; flex-direction: column; gap: 10px; }
    .thread-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
    .thread-title { font-size: 14px; font-weight: 600; line-height: 1.4; }
    .thread-subtitle { font-size: 11px; color: var(--muted); margin-top: 2px; }

    /* ── 状态标签 ── */
    .status-badge { display: inline-flex; align-items: center; height: 20px; padding: 0 8px; border-radius: 10px; font-size: 11px; font-weight: 500; flex-shrink: 0; white-space: nowrap; }
    .tone-muted { background: color-mix(in srgb, var(--surface-strong) 88%, transparent); color: var(--muted); }
    .tone-success { background: color-mix(in srgb, var(--success) 18%, var(--surface)); color: var(--success); }
    .tone-warning { background: color-mix(in srgb, var(--warning) 18%, var(--surface)); color: var(--warning); }
    .tone-danger { background: color-mix(in srgb, var(--danger) 18%, var(--surface)); color: var(--danger); }

    /* ── 目标卡片 ── */
    .goal-card { background: color-mix(in srgb, var(--accent) 6%, var(--surface)); border: 1px solid color-mix(in srgb, var(--accent) 20%, var(--border)); border-radius: 8px; padding: 10px 12px; }
    .msg-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; }
    .msg-label { font-size: 11px; font-weight: 600; color: var(--muted); }
    .msg-time { font-size: 11px; color: var(--muted); }
    .structured { white-space: pre-wrap; word-break: break-word; font-size: 12px; line-height: 1.65; }
    .mono { font-family: Consolas, "Courier New", monospace; }

    /* ── 支撑区 ── */
    .support-rails { padding: 0 12px 8px; display: flex; flex-direction: column; gap: 8px; }

    /* ── 待办步骤（对齐图四步骤指示器样式） ── */
    .steps-section { display: flex; flex-direction: column; gap: 2px; }
    .steps-header { font-size: 11px; font-weight: 600; color: var(--muted); padding: 4px 0; }
    .step-group { border: 1px solid var(--border); border-radius: 6px; overflow: hidden; margin-bottom: 4px; }
    .step-group-head { display: flex; align-items: center; gap: 8px; padding: 7px 10px; cursor: pointer; background: var(--surface); border: none; width: 100%; text-align: left; color: var(--text); }
    .step-group-head:hover { background: var(--surface-strong); }
    .step-group-title { font-size: 12px; font-weight: 600; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .step-group-chevron { transition: transform 150ms ease; display: inline-flex; flex-shrink: 0; }
    .step-group.open .step-group-chevron { transform: rotate(90deg); }
    .step-group-body { padding: 0 10px 8px; display: none; }
    .step-group.open .step-group-body { display: flex; flex-direction: column; gap: 2px; }
    .step-item { display: flex; align-items: flex-start; gap: 8px; padding: 5px 0; border-bottom: 1px solid color-mix(in srgb, var(--border) 40%, transparent); }
    .step-item:last-child { border-bottom: none; }
    .step-icon { width: 16px; height: 16px; border-radius: 50%; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 2px; font-size: 9px; line-height: 1; }
    .step-icon.done { background: var(--success); color: #fff; }
    .step-icon.active { background: var(--warning); color: #fff; }
    .step-icon.pending { background: transparent; border: 1.5px solid var(--border); color: var(--muted); }
    .step-icon.failed { background: var(--danger); color: #fff; }
    .step-body { flex: 1; min-width: 0; }
    .step-title { font-size: 12px; line-height: 20px; }
    .step-detail { font-size: 11px; color: var(--muted); margin-top: 1px; white-space: pre-wrap; word-break: break-word; }
    .step-output { margin-top: 6px; padding: 6px 8px; background: var(--surface); border-radius: 4px; border: 1px dashed var(--border); }
    .step-output-label { font-size: 11px; font-weight: 600; color: var(--muted); margin-bottom: 4px; }
    .meta-tags { display: flex; gap: 4px; flex-wrap: wrap; margin-top: 4px; }
    .meta-tag { font-size: 10px; padding: 1px 6px; border-radius: 3px; background: var(--surface-strong); color: var(--muted); }
    .expandable-text { cursor: pointer; color: var(--muted); font-size: 11px; }

    /* ── 交付文件（对齐图四文件变更样式） ── */
    .delivery-section { display: flex; flex-direction: column; gap: 2px; }
    .delivery-header { font-size: 11px; font-weight: 600; color: var(--muted); padding: 4px 0; }
    .file-change-group { border: 1px solid var(--border); border-radius: 6px; overflow: hidden; margin-bottom: 4px; }
    .file-change-head { display: flex; align-items: center; gap: 8px; padding: 7px 10px; cursor: pointer; background: var(--surface); border: none; width: 100%; text-align: left; color: var(--text); }
    .file-change-head:hover { background: var(--surface-strong); }
    .file-change-title { font-size: 12px; font-weight: 600; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .file-change-chevron { transition: transform 150ms ease; display: inline-flex; flex-shrink: 0; }
    .file-change-group.open .file-change-chevron { transform: rotate(90deg); }
    .file-change-body { display: none; }
    .file-change-group.open .file-change-body { display: block; }
    .file-row { display: flex; align-items: center; gap: 6px; padding: 4px 10px; font-size: 12px; }
    .file-row:hover { background: color-mix(in srgb, var(--surface) 60%, transparent); }
    .file-row-icon { color: var(--muted); flex-shrink: 0; display: inline-flex; }
    .file-row-name { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: pointer; border: none; background: transparent; color: var(--text); font: inherit; font-size: 12px; text-align: left; padding: 0; }
    .file-row-name:hover { color: var(--accent); text-decoration: underline; }
    .file-row-stats { flex-shrink: 0; }
    .stat-add { color: var(--success); font-weight: 600; font-size: 11px; }
    .stat-del { color: var(--danger); font-weight: 600; font-size: 11px; }
    .diff-btn { font-size: 11px; padding: 1px 8px; border-radius: 3px; border: 1px solid var(--border); background: transparent; color: var(--muted); cursor: pointer; flex-shrink: 0; }
    .diff-btn:hover { background: var(--surface); color: var(--text); }
    .file-expand-toggle { cursor: pointer; font-size: 11px; color: var(--muted); }

    /* ── 附件标签（简洁行式） ── */
    .attach-section { display: flex; flex-direction: column; gap: 4px; }
    .attach-header { font-size: 11px; font-weight: 600; color: var(--muted); padding: 4px 0; }
    .attach-list { display: flex; flex-direction: column; gap: 3px; }
    .attach-tag { display: flex; align-items: center; gap: 6px; padding: 4px 8px; background: var(--surface); border: 1px solid var(--border); border-radius: 6px; font-size: 12px; }
    .attach-thumb { width: 22px; height: 22px; object-fit: cover; border-radius: 3px; flex-shrink: 0; }
    .attach-file-icon { color: var(--muted); flex-shrink: 0; display: inline-flex; }
    .attach-name { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: pointer; border: none; background: transparent; font: inherit; font-size: 12px; color: var(--text); text-align: left; padding: 0; }
    .attach-name:hover { color: var(--accent); }
    .attach-meta { font-size: 10px; color: var(--muted); flex-shrink: 0; }
    .attach-remove { width: 18px; height: 18px; display: inline-flex; align-items: center; justify-content: center; border: none; background: transparent; color: var(--muted); cursor: pointer; border-radius: 3px; padding: 0; flex-shrink: 0; font-size: 13px; }
    .attach-remove:hover { background: color-mix(in srgb, var(--danger) 15%, var(--surface)); color: var(--danger); }

    /* ── 输入区 ── */
    .composer { flex-shrink: 0; padding: 8px 12px 10px; border-top: 1px solid var(--border); }
    .composer-input { width: 100%; min-height: 54px; max-height: 180px; resize: vertical; border: 1px solid var(--input-border); border-radius: 6px; outline: none; background: var(--input-bg); color: var(--text); padding: 8px 10px; line-height: 1.5; }
    .composer-input:focus { border-color: var(--accent); }
    .composer-input::placeholder { color: var(--muted); }
    .composer-controls { display: flex; align-items: center; gap: 2px; margin-top: 6px; }

    /* ── 控件按钮 ── */
    .ctrl-btn { display: inline-flex; align-items: center; justify-content: center; height: 24px; min-width: 24px; border: none; border-radius: 5px; background: transparent; color: var(--muted); cursor: pointer; padding: 0 4px; font-size: 12px; }
    .ctrl-btn:hover { background: var(--surface); color: var(--text); }
    .ctrl-btn:disabled { opacity: 0.4; cursor: default; }

    /* ── 自定义下拉框（对齐图三模型选择器样式） ── */
    .dropdown-wrap { position: relative; }
    .dropdown-trigger { display: inline-flex; align-items: center; gap: 4px; height: 24px; padding: 0 6px; border: none; border-radius: 5px; background: transparent; color: var(--muted); cursor: pointer; font-size: 12px; white-space: nowrap; }
    .dropdown-trigger:hover { background: var(--surface); color: var(--text); }
    .dropdown-trigger:disabled { opacity: 0.4; cursor: default; }
    .dropdown-label { max-width: 110px; overflow: hidden; text-overflow: ellipsis; }
    .dropdown-panel { position: absolute; bottom: 100%; left: 0; margin-bottom: 4px; min-width: 220px; max-width: 300px; max-height: 260px; overflow-y: auto; background: var(--vscode-menu-background, var(--surface)); border: 1px solid var(--vscode-menu-border, var(--border)); border-radius: 6px; box-shadow: 0 4px 16px var(--shadow); z-index: 100; display: none; padding: 4px 0; }
    .dropdown-panel.open { display: block; }
    .dropdown-option { display: flex; align-items: center; gap: 8px; width: 100%; padding: 5px 10px; border: none; background: transparent; color: var(--text); cursor: pointer; font-size: 12px; text-align: left; }
    .dropdown-option:hover { background: var(--vscode-menu-selectionBackground, var(--surface-active)); }
    .dropdown-check { width: 16px; flex-shrink: 0; text-align: center; font-size: 12px; }
    .dropdown-check.selected { color: var(--accent); }
    .dropdown-opt-label { flex: 1; }
    .dropdown-opt-desc { font-size: 11px; color: var(--muted); flex-shrink: 0; }

    /* ── 发送按钮 ── */
    .send-btn { width: 24px; height: 24px; display: inline-flex; align-items: center; justify-content: center; border: none; border-radius: 5px; background: transparent; color: var(--muted); cursor: pointer; margin-left: auto; padding: 0; }
    .send-btn:hover { background: var(--surface); color: var(--text); }
    .send-btn:disabled { opacity: 0.4; cursor: default; }

    /* ── 空状态 ── */
    .empty-hint { padding: 12px; color: var(--muted); font-size: 12px; text-align: center; }

    /* ── 消息气泡 ── */
    .msg-bubble { padding: 10px 12px; border-radius: 8px; border-left: 3px solid var(--border); margin-bottom: 8px; background: var(--surface); }
    .msg-accent { border-left-color: var(--accent); background: color-mix(in srgb, var(--accent) 6%, var(--surface)); }
    .msg-success { border-left-color: var(--success); }
    .msg-warning { border-left-color: var(--warning); }
    .msg-danger { border-left-color: var(--danger); }
    .msg-live { box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--warning) 24%, transparent); }
    .msg-bubble-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
    .msg-bubble-head-right { display: flex; align-items: center; gap: 6px; }
    .msg-bubble-role { font-size: 11px; font-weight: 600; color: var(--muted); }
    .msg-bubble-time { font-size: 11px; color: var(--muted); }
    .msg-meta-tags { margin-top: 8px; }

    /* ── 角色流式卡片（Copilot Agent 风格） ── */
    .role-stream-card { border: 1px solid var(--border); border-radius: 8px; overflow: hidden; margin-bottom: 6px; }
    .role-stream-head { display: flex; align-items: center; gap: 8px; padding: 8px 12px; cursor: pointer; background: var(--surface); border: none; width: 100%; text-align: left; color: var(--text); }
    .role-stream-head:hover { background: var(--surface-strong); }
    .role-stream-title { font-size: 12px; font-weight: 600; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .role-status-icon { width: 18px; height: 18px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 10px; flex-shrink: 0; }
    .role-status-icon.tone-success { background: color-mix(in srgb, var(--success) 18%, var(--surface)); color: var(--success); }
    .role-status-icon.tone-warning { background: color-mix(in srgb, var(--warning) 18%, var(--surface)); color: var(--warning); }
    .role-status-icon.tone-danger { background: color-mix(in srgb, var(--danger) 18%, var(--surface)); color: var(--danger); }
    .role-status-icon.tone-muted { background: color-mix(in srgb, var(--surface-strong) 88%, transparent); color: var(--muted); }
    .role-stream-body { display: none; padding: 0 12px 10px; }
    .role-stream-card.open .role-stream-body { display: block; }

    /* ── 流式输出区 ── */
    .stream-output { margin-top: 6px; padding: 8px 10px; background: color-mix(in srgb, var(--panel-bg) 60%, var(--surface)); border-radius: 4px; border: 1px dashed var(--border); max-height: 300px; overflow-y: auto; }
    .stream-output-label { font-size: 11px; font-weight: 600; color: var(--muted); margin-bottom: 4px; }

    /* ── 步骤缩略 ── */
    .role-steps-detail { margin-top: 8px; }
    .role-steps-list { display: flex; flex-direction: column; gap: 2px; margin-top: 4px; }
    .step-item-mini { display: flex; align-items: center; gap: 6px; padding: 3px 0; font-size: 12px; }
    .step-icon-mini { width: 14px; height: 14px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 8px; flex-shrink: 0; }
    .step-icon-mini.done { background: var(--success); color: #fff; }
    .step-icon-mini.active { background: var(--warning); color: #fff; }
    .step-icon-mini.pending { border: 1.5px solid var(--border); color: var(--muted); }
    .step-icon-mini.failed { background: var(--danger); color: #fff; }
    .step-text-mini { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .status-badge-mini { font-size: 10px; padding: 0 5px; border-radius: 8px; flex-shrink: 0; }

    /* ── 文件变更行 ── */
    .role-files { margin-top: 8px; border-top: 1px solid color-mix(in srgb, var(--border) 50%, transparent); padding-top: 6px; }
    .role-files-label { font-size: 11px; font-weight: 600; color: var(--muted); margin-bottom: 4px; }
    .fc-row { display: flex; align-items: center; gap: 6px; padding: 3px 0; font-size: 12px; }
    .fc-icon { color: var(--muted); flex-shrink: 0; display: inline-flex; }
    .fc-path { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-family: Consolas, "Courier New", monospace; font-size: 11px; }
    .fc-action { font-size: 10px; padding: 0 5px; border-radius: 8px; flex-shrink: 0; font-weight: 500; }
    .fc-add { background: color-mix(in srgb, var(--success) 18%, var(--surface)); color: var(--success); }
    .fc-mod { background: color-mix(in srgb, var(--warning) 18%, var(--surface)); color: var(--warning); }
    .fc-del { background: color-mix(in srgb, var(--danger) 18%, var(--surface)); color: var(--danger); }
    .fc-deliver { background: color-mix(in srgb, var(--accent) 15%, var(--surface)); color: var(--accent); }
    .diff-btn-mini { font-size: 10px; padding: 0 6px; border-radius: 3px; border: 1px solid var(--border); background: transparent; color: var(--muted); cursor: pointer; flex-shrink: 0; }
    .diff-btn-mini:hover { background: var(--surface); color: var(--text); }

    /* ── Markdown 渲染样式 ── */
    .md-content { line-height: 1.7; font-size: 12.5px; word-break: break-word; }
    .md-content .md-h1 { font-size: 1.35em; font-weight: 700; margin: 10px 0 5px; line-height: 1.3; border-bottom: 1px solid var(--border); padding-bottom: 3px; }
    .md-content .md-h2 { font-size: 1.2em; font-weight: 700; margin: 8px 0 4px; line-height: 1.3; }
    .md-content .md-h3 { font-size: 1.08em; font-weight: 600; margin: 6px 0 3px; line-height: 1.3; }
    .md-content .md-h4, .md-content .md-h5, .md-content .md-h6 { font-size: 1em; font-weight: 600; margin: 5px 0 2px; color: var(--muted); }
    .md-content .md-pre { background: var(--surface-strong); border: 1px solid var(--border); border-radius: 4px; padding: 8px 10px; overflow-x: auto; margin: 6px 0; font-family: Consolas, "Courier New", monospace; font-size: 12px; line-height: 1.5; white-space: pre-wrap; }
    .md-content .md-code { background: var(--surface-strong); padding: 1px 4px; border-radius: 3px; font-family: Consolas, "Courier New", monospace; font-size: 0.92em; }
    .md-content .md-hr { border: none; border-top: 1px solid var(--border); margin: 8px 0; }
    .md-content .md-quote { border-left: 3px solid var(--accent); padding: 2px 0 2px 10px; color: var(--muted); margin: 4px 0; }
    .md-content .md-li { padding-left: 14px; margin: 1px 0; position: relative; }
    .md-content .md-li::before { content: '•'; position: absolute; left: 4px; color: var(--muted); }
    .md-content .md-li-ord { padding-left: 14px; margin: 1px 0; }
    .md-content .md-tr { display: flex; border-bottom: 1px solid color-mix(in srgb, var(--border) 50%, transparent); }
    .md-content .md-td { flex: 1; padding: 2px 6px; font-size: 12px; min-width: 0; overflow: hidden; text-overflow: ellipsis; }
    .md-content .md-th { flex: 1; padding: 2px 6px; font-size: 12px; font-weight: 600; min-width: 0; }
    .md-content strong { font-weight: 700; }
    .md-content em { font-style: italic; }

    /* ── 连续流式输出（替代卡片式） ── */
    .role-flow-section { margin-bottom: 2px; }
    .role-flow-header { display: flex; align-items: center; gap: 8px; padding: 7px 0 5px; }
    .role-flow-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
    .role-flow-dot.tone-success { background: var(--success); }
    .role-flow-dot.tone-warning { background: var(--warning); animation: dotPulse 1.2s ease-in-out infinite; }
    .role-flow-dot.tone-danger { background: var(--danger); }
    .role-flow-dot.tone-muted { background: color-mix(in srgb, var(--muted) 50%, transparent); }
    @keyframes dotPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }
    .role-flow-name { font-size: 12px; font-weight: 600; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .role-flow-status { font-size: 11px; padding: 0 6px; border-radius: 8px; flex-shrink: 0; }
    .role-flow-body { padding: 0 0 10px 16px; border-left: 1px solid color-mix(in srgb, var(--border) 40%, transparent); margin-left: 3.5px; }
    .role-flow-body:last-child { border-left-color: transparent; }
    .role-flow-meta { display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 4px; }
    .role-flow-meta-tag { font-size: 10px; padding: 1px 5px; border-radius: 3px; background: var(--surface-strong); color: var(--muted); }
  </style>
</head>
<body>
  <div class="shell">
    <!-- 顶栏 -->
    <header class="topbar">
      <span class="topbar-title">聊天</span>
      <div class="icon-toolbar">
        <button class="icon-btn" data-action="create-session" title="新建会话" aria-label="新建会话">${iconPlus}</button>
        <button class="icon-btn" data-action="refresh" title="刷新" aria-label="刷新">${iconRefresh}</button>
        <button class="icon-btn" data-action="open-config" title="配置" aria-label="配置">${iconSettings}</button>
        <button class="icon-btn" data-action="open-runtime-logs" title="日志" aria-label="日志">${iconLogs}</button>
        <button class="icon-btn" id="archiveButton" data-action="archive-current" title="归档当前会话" aria-label="归档当前会话">${iconArchive}</button>
      </div>
    </header>

    <!-- 会话列表 -->
    <section class="session-section">
      <div class="section-label">会话</div>
      <div class="session-list" id="activeSessionList"></div>
      <div class="archive-section" id="archivedPanel">
        <button class="archive-toggle" id="archiveToggle">
          <span class="archive-chevron">${iconChevronRight}</span>
          归档（<span id="archivedSessionCount">0</span>）
        </button>
        <div class="archive-list session-list" id="archivedSessionList"></div>
      </div>
    </section>

    <!-- 内容区 -->
    <div class="content-area">
      <div class="thread">
        <div class="thread-head">
          <div>
            <div class="thread-title" id="sessionTitle">加载中…</div>
            <div class="thread-subtitle" id="sessionSubtitle">正在读取会话状态。</div>
          </div>
          <span class="status-badge tone-muted" id="sessionStatus">空闲</span>
        </div>
        <div id="messageThread"></div>
      </div>

      <div class="support-rails" id="supportRails">
        <section class="attach-section" id="attachmentRailCard">
          <div class="attach-header">上传文件</div>
          <div class="attach-list" id="attachmentRailList"></div>
        </section>
      </div>
    </div>

    <!-- 输入区 -->
    <footer class="composer">
      <textarea id="composerInput" class="composer-input" placeholder="描述要构建的内容" rows="2"></textarea>
      <div class="composer-controls">
        <button class="ctrl-btn" data-compose-control="true" data-action="attach-current" title="上传文件" aria-label="上传文件">${iconPlus}</button>
        <div class="dropdown-wrap" id="workflowDropdownWrap">
          <button class="dropdown-trigger" id="workflowTrigger" data-compose-control="true" data-dropdown="workflow" title="切换编排实例">
            ${iconWorkflow}
            <span class="dropdown-label" id="workflowLabel">编排实例</span>
            ${iconChevronDown}
          </button>
          <div class="dropdown-panel" id="workflowPanel"></div>
          <select id="workflowSelect" data-compose-control="true" hidden></select>
        </div>
        <div class="dropdown-wrap" id="modeDropdownWrap">
          <button class="dropdown-trigger" id="modeTrigger" data-compose-control="true" data-dropdown="mode" title="切换审批模式">
            ${iconMode}
            <span class="dropdown-label" id="modeLabel">审批模式</span>
            ${iconChevronDown}
          </button>
          <div class="dropdown-panel" id="modePanel"></div>
          <select id="modeSelect" data-compose-control="true" hidden>
            <option value="approval">审批模式</option>
            <option value="auto">自动模式</option>
            <option value="autopilot">全自动模式</option>
          </select>
        </div>
        <button class="send-btn" id="sendButton" data-compose-control="true" data-action="send-current" title="发送 (Enter)" aria-label="发送">${iconArrowUp}</button>
      </div>
    </footer>
  </div>

  <script>
    var vscode = acquireVsCodeApi();
    var viewState = { current: undefined };

    /* 图标引用 */
    var archiveIcon = ${JSON.stringify(iconArchive)};
    var restoreIcon = ${JSON.stringify(iconRestore)};
    var attachIcon = ${JSON.stringify(iconAttach)};
    var imageIcon = ${JSON.stringify(iconImage)};
    var fileIcon = ${JSON.stringify(iconFile)};
    var chevronRightIcon = ${JSON.stringify(iconChevronRight)};

    /* ══ 工具函数 ══ */
    function escapeHtml(v) {
      return String(v == null ? '' : v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
    }

    /* ══ 轻量 Markdown 渲染器（安全：先转义再转换） ══ */
    function renderMarkdown(raw) {
      if (!raw) return '';
      var s = escapeHtml(raw);
      var TICK = String.fromCharCode(96);

      /* 代码块 */
      s = s.replace(new RegExp(TICK+TICK+TICK+'[\\\\w]*\\\\n([\\\\s\\\\S]*?)'+TICK+TICK+TICK, 'g'), function(m, code) {
        return '<pre class="md-pre">' + code + '</pre>';
      });
      /* 行内代码 */
      s = s.replace(new RegExp(TICK+'([^'+TICK+'\\\\n]+)'+TICK, 'g'), '<code class="md-code">$1</code>');
      /* 标题 */
      s = s.replace(new RegExp('^######\\\\s+(.+)$', 'gm'), '<div class="md-h6">$1</div>');
      s = s.replace(new RegExp('^#####\\\\s+(.+)$', 'gm'), '<div class="md-h5">$1</div>');
      s = s.replace(new RegExp('^####\\\\s+(.+)$', 'gm'), '<div class="md-h4">$1</div>');
      s = s.replace(new RegExp('^###\\\\s+(.+)$', 'gm'), '<div class="md-h3">$1</div>');
      s = s.replace(new RegExp('^##\\\\s+(.+)$', 'gm'), '<div class="md-h2">$1</div>');
      s = s.replace(new RegExp('^#\\\\s+(.+)$', 'gm'), '<div class="md-h1">$1</div>');
      /* 粗体 */
      s = s.replace(new RegExp('\\\\*\\\\*([^*]+)\\\\*\\\\*', 'g'), '<strong>$1</strong>');
      /* 斜体（粗体已转换） */
      s = s.replace(new RegExp('\\\\*([^*<]+)\\\\*', 'g'), '<em>$1</em>');
      /* 分割线 */
      s = s.replace(new RegExp('^-{3,}$', 'gm'), '<hr class="md-hr"/>');
      /* 块引用 */
      s = s.replace(new RegExp('^&gt;\\\\s*(.*)', 'gm'), '<div class="md-quote">$1</div>');
      /* 无序列表 */
      s = s.replace(new RegExp('^[-*]\\\\s+(.+)$', 'gm'), '<div class="md-li">$1</div>');
      /* 有序列表 */
      s = s.replace(new RegExp('^\\\\d+\\\\.\\\\s+(.+)$', 'gm'), '<div class="md-li-ord">$1</div>');
      /* 表格行 */
      s = s.replace(new RegExp('^\\\\|(.+)\\\\|$', 'gm'), function(m, inner) {
        if (new RegExp('^[\\\\s\\\\-:|]+$').test(inner)) return '';
        var cells = inner.split('|');
        return '<div class="md-tr">' + cells.map(function(c) {
          return '<span class="md-td">' + c.trim() + '</span>';
        }).join('') + '</div>';
      });
      return s;
    }
    function toneClass(t) {
      return t === 'success' ? 'tone-success' : t === 'warning' ? 'tone-warning' : t === 'danger' ? 'tone-danger' : 'tone-muted';
    }
    function stepIconClass(t) {
      return t === 'success' ? 'done' : t === 'warning' ? 'active' : t === 'danger' ? 'failed' : 'pending';
    }
    function stepIconChar(t) {
      return t === 'success' ? '✓' : t === 'warning' ? '▸' : t === 'danger' ? '✕' : '';
    }
    function getCurrentSessionId() {
      return viewState.current && viewState.current.activeSessionId ? viewState.current.activeSessionId : undefined;
    }
    function setSectionVisible(id, v) {
      var n = document.getElementById(id);
      if (n) { n.hidden = !v; }
    }
    function syncSupportRailsVisibility() {
      var sr = document.getElementById('supportRails');
      if (!sr) { return; }
      var has = ['attachmentRailCard'].some(function(id) {
        var n = document.getElementById(id);
        return n && !n.hidden;
      });
      sr.hidden = !has;
    }
    function setComposerDisabled(disabled) {
      document.getElementById('composerInput').disabled = disabled;
      document.querySelectorAll('[data-compose-control="true"]').forEach(function(n) { n.disabled = disabled; });
    }

    /* ══ 自定义下拉框 ══ */
    function closeAllDropdowns() {
      document.querySelectorAll('.dropdown-panel.open').forEach(function(p) { p.classList.remove('open'); });
    }
    function toggleDropdown(panelId) {
      var panel = document.getElementById(panelId);
      if (!panel) { return; }
      var wasOpen = panel.classList.contains('open');
      closeAllDropdowns();
      if (!wasOpen) { panel.classList.add('open'); }
    }
    function selectDropdownOption(selectId, labelId, panelId, value, labelText) {
      var sel = document.getElementById(selectId);
      if (sel) { sel.value = value; }
      var lbl = document.getElementById(labelId);
      if (lbl) { lbl.textContent = labelText; }
      var panel = document.getElementById(panelId);
      if (panel) {
        panel.querySelectorAll('.dropdown-option').forEach(function(opt) {
          var ck = opt.querySelector('.dropdown-check');
          if (ck) {
            var isSelected = opt.dataset.value === value;
            ck.textContent = isSelected ? '✓' : '';
            ck.className = 'dropdown-check' + (isSelected ? ' selected' : '');
          }
        });
      }
      closeAllDropdowns();
    }
    function buildDropdownOptions(items, currentVal, selectId, labelId, panelId) {
      return items.map(function(m) {
        var checked = m.value === currentVal;
        return '<button class="dropdown-option" data-value="' + escapeHtml(m.value) + '" data-select="' + selectId + '" data-label="' + labelId + '" data-panel="' + panelId + '">' +
          '<span class="dropdown-check' + (checked ? ' selected' : '') + '">' + (checked ? '✓' : '') + '</span>' +
          '<span class="dropdown-opt-label">' + escapeHtml(m.label) + '</span>' +
          (m.desc ? '<span class="dropdown-opt-desc">' + escapeHtml(m.desc) + '</span>' : '') +
        '</button>';
      }).join('');
    }
    function renderModePanel() {
      var currentVal = (document.getElementById('modeSelect') || {}).value || 'approval';
      var panel = document.getElementById('modePanel');
      if (!panel) { return; }
      panel.innerHTML = buildDropdownOptions([
        { value: 'approval', label: '审批模式', desc: '逐步确认' },
        { value: 'auto', label: '自动模式', desc: '自动执行' },
        { value: 'autopilot', label: '全自动模式', desc: '完全自主' }
      ], currentVal, 'modeSelect', 'modeLabel', 'modePanel');
    }
    function renderWorkflowPanel(options, currentVal) {
      var panel = document.getElementById('workflowPanel');
      if (!panel) { return; }
      panel.innerHTML = buildDropdownOptions(
        (options || []).map(function(o) { return { value: o.id, label: o.name }; }),
        currentVal, 'workflowSelect', 'workflowLabel', 'workflowPanel'
      );
    }

    /* ══ 活跃会话列表渲染 ══ */
    function renderSessionList(items, activeSessionId, containerId) {
      var container = document.getElementById(containerId);
      if (!items.length) {
        container.innerHTML = '<div class="empty-hint">暂无会话</div>';
        return;
      }
      container.innerHTML = items.map(function(item) {
        return '<button class="session-item' + (item.sessionId === activeSessionId ? ' active' : '') + '" data-action="select-session" data-session-id="' + escapeHtml(item.sessionId) + '">' +
          '<span class="session-dot">•</span>' +
          '<div class="session-info">' +
            '<div class="session-title">' + escapeHtml(item.title) + '</div>' +
            '<div class="session-time">' + escapeHtml(item.updatedLabel) + '</div>' +
          '</div>' +
        '</button>';
      }).join('');
    }

    /* ══ 归档会话列表渲染（带删除按钮） ══ */
    function renderArchivedList(items, activeSessionId) {
      var container = document.getElementById('archivedSessionList');
      if (!items.length) {
        container.innerHTML = '<div class="empty-hint">暂无归档</div>';
        return;
      }
      container.innerHTML = items.map(function(item) {
        return '<div class="session-item' + (item.sessionId === activeSessionId ? ' active' : '') + '">' +
          '<button class="session-item-main" data-action="select-session" data-session-id="' + escapeHtml(item.sessionId) + '">' +
            '<span class="session-dot">•</span>' +
            '<div class="session-info">' +
              '<div class="session-title">' + escapeHtml(item.title) + '</div>' +
              '<div class="session-time">' + escapeHtml(item.updatedLabel) + '</div>' +
            '</div>' +
          '</button>' +
          '<button class="icon-btn archive-del-btn" data-action="delete-session" data-session-id="' + escapeHtml(item.sessionId) + '" title="删除">✕</button>' +
        '</div>';
      }).join('');
    }

    /* ══ 展开/收起状态保持 ══ */
    function saveExpandedState() {
      var state = {};
      document.querySelectorAll('[data-card-id]').forEach(function(el) {
        state[el.dataset.cardId] = el.classList.contains('open');
      });
      document.querySelectorAll('details[data-detail-id]').forEach(function(el) {
        state['d-' + el.dataset.detailId] = el.open;
      });
      return state;
    }
    function restoreExpandedState(saved) {
      document.querySelectorAll('[data-card-id]').forEach(function(el) {
        var key = el.dataset.cardId;
        if (key in saved) {
          el.classList.toggle('open', saved[key]);
        }
      });
      document.querySelectorAll('details[data-detail-id]').forEach(function(el) {
        var key = 'd-' + el.dataset.detailId;
        if (key in saved) {
          el.open = saved[key];
        }
      });
    }

    /* ══ 消息气泡渲染 ══ */
    function renderMsgBubble(msg) {
      var fallbackToneMap = { user: 'accent', assistant: 'success', system: 'warning' };
      var tone = msg.tone || fallbackToneMap[msg.role] || 'muted';
      var toneClassName = tone === 'accent'
        ? 'msg-accent'
        : tone === 'success'
          ? 'msg-success'
          : tone === 'warning'
            ? 'msg-warning'
            : tone === 'danger'
              ? 'msg-danger'
              : '';
      var borderClass = 'msg-bubble' + (toneClassName ? ' ' + toneClassName : '') + (msg.isLive ? ' msg-live' : '');
      var contentHtml = msg.role === 'user'
        ? '<div class="structured">' + escapeHtml(msg.text) + '</div>'
        : '<div class="md-content">' + renderMarkdown(msg.text) + '</div>';
      var liveBadge = msg.isLive
        ? '<span class="status-badge tone-warning">实时</span>'
        : '';
      var metaHtml = Array.isArray(msg.metaLabels) && msg.metaLabels.length > 0
        ? '<div class="meta-tags msg-meta-tags">' + msg.metaLabels.map(function(label) {
            return '<span class="meta-tag">' + escapeHtml(label) + '</span>';
          }).join('') + '</div>'
        : '';
      return '<div class="' + borderClass + '">' +
        '<div class="msg-bubble-head">' +
          '<span class="msg-bubble-role">' + escapeHtml(msg.roleLabel || msg.title) + '</span>' +
          '<span class="msg-bubble-head-right">' + liveBadge + '<span class="msg-bubble-time">' + escapeHtml(msg.createdLabel) + '</span></span>' +
        '</div>' +
        contentHtml + metaHtml +
      '</div>';
    }

    /* ══ 连续流式角色输出渲染（替代卡片式） ══ */
    function renderInlineRoleCards(groups) {
      return groups.map(function(group, idx) {
        /* 状态图标 */
        var statusIcon = '○';
        if (group.statusLabel === '输出完成' || group.statusLabel === '交付已完成') { statusIcon = '✓'; }
        else if (group.statusTone === 'warning') { statusIcon = '◷'; }
        else if (group.statusTone === 'danger') { statusIcon = '✕'; }

        /* 元信息标签 */
        var metaHtml = '';
        if (group.metaLabels && group.metaLabels.length > 0) {
          metaHtml = '<div class="role-flow-meta">' + group.metaLabels.map(function(lbl) {
            return '<span class="role-flow-meta-tag">' + escapeHtml(lbl) + '</span>';
          }).join('') + '</div>';
        }

        /* 流式输出区 — 使用 Markdown 渲染 */
        var outputHtml = '';
        if (group.outputFull || group.outputPreview) {
          var text = group.outputFull || group.outputPreview || '';
          outputHtml = '<div class="md-content">' + renderMarkdown(text) + '</div>';
        }

        /* 步骤列表（折叠） */
        var stepsHtml = '';
        if (group.items && group.items.length > 0) {
          var stepItems = group.items.map(function(item) {
            return '<div class="step-item-mini">' +
              '<span class="step-icon-mini ' + stepIconClass(item.statusTone) + '">' + stepIconChar(item.statusTone) + '</span>' +
              '<span class="step-text-mini">' + escapeHtml(item.title) + '</span>' +
              '<span class="status-badge-mini ' + toneClass(item.statusTone) + '">' + escapeHtml(item.statusLabel) + '</span>' +
            '</div>';
          }).join('');
          stepsHtml = '<details data-detail-id="steps-' + escapeHtml(group.id) + '" class="role-steps-detail">' +
            '<summary class="expandable-text">步骤详情（' + group.items.length + '）</summary>' +
            '<div class="role-steps-list">' + stepItems + '</div>' +
          '</details>';
        }

        /* 文件变更 */
        var filesHtml = '';
        if (group.fileChanges && group.fileChanges.length > 0) {
          var fileRows = group.fileChanges.map(function(fc) {
            var diffBtn = fc.canDiff
              ? '<button class="diff-btn-mini" data-action="open-artifact-diff" data-delivery-id="' + escapeHtml(fc.deliveryId) + '" data-artifact-id="' + escapeHtml(fc.artifactId) + '">diff</button>'
              : '';
            var actionCls = fc.actionLabel === '新增' ? 'fc-add' : fc.actionLabel === '删除' ? 'fc-del' : fc.actionLabel === '修改' ? 'fc-mod' : 'fc-deliver';
            return '<div class="fc-row">' +
              '<span class="fc-icon">' + fileIcon + '</span>' +
              '<span class="fc-path">' + escapeHtml(fc.filePath) + '</span>' +
              '<span class="fc-action ' + actionCls + '">' + escapeHtml(fc.actionLabel) + '</span>' +
              diffBtn +
            '</div>';
          }).join('');
          filesHtml = '<div class="role-files">' +
            '<div class="role-files-label">文件变更</div>' +
            fileRows +
          '</div>';
        }

        /* 连续流式布局 — 角色标题 + 竖线连接 + 内容 */
        return '<div class="role-flow-section" data-card-id="' + escapeHtml(group.id) + '">' +
          '<div class="role-flow-header">' +
            '<span class="role-flow-dot ' + toneClass(group.statusTone) + '"></span>' +
            '<span class="role-flow-name">' + escapeHtml(group.title) + '</span>' +
            '<span class="role-flow-status ' + toneClass(group.statusTone) + '">' + escapeHtml(group.statusLabel) + '</span>' +
          '</div>' +
          '<div class="role-flow-body">' +
            metaHtml + outputHtml + stepsHtml + filesHtml +
          '</div>' +
        '</div>';
      }).join('');
    }

    /* ══ 对话线程渲染（类 Copilot Agent 风格） ══ */
    function renderThread(state) {
      var container = document.getElementById('messageThread');
      var expanded = saveExpandedState();
      var html = '';
      var messages = state.messages || [];
      var roleCards = state.roleTodoGroups || [];
      var isRunning = state.sessionStatusLabel === '执行中';
      var hasLiveMessage = messages.some(function(msg) { return Boolean(msg.isLive); });

      if (!messages.length && !roleCards.length) {
        container.innerHTML = '<div class="empty-hint">输入目标开始协作</div>';
        return;
      }

      if (!messages.length && roleCards.length > 0) {
        html += renderInlineRoleCards(roleCards);
      }

      for (var i = 0; i < messages.length; i++) {
        var msg = messages[i];
        html += renderMsgBubble(msg);

        /* 实时 assistant 消息下直接承接角色明细；若还没有 assistant，再退回到用户消息后展示。 */
        var isLastMsg = (i === messages.length - 1);
        if (msg.isLive && roleCards.length > 0) {
          html += renderInlineRoleCards(roleCards);
        } else if (!hasLiveMessage && msg.role === 'user' && isLastMsg && roleCards.length > 0) {
          html += renderInlineRoleCards(roleCards);
        }
      }

      /* 正在执行但尚无角色输出时，显示加载指示 */
      if (isRunning && roleCards.length === 0 && messages.length > 0) {
        html += '<div class="role-flow-section">' +
          '<div class="role-flow-header">' +
            '<span class="role-flow-dot tone-warning"></span>' +
            '<span class="role-flow-name">DevTeam</span>' +
            '<span class="role-flow-status tone-warning">启动中</span>' +
          '</div>' +
          '<div class="role-flow-body">' +
            '<div class="md-content" style="color:var(--muted)">正在启动工作流…</div>' +
          '</div>' +
        '</div>';
      }

      container.innerHTML = html;
      restoreExpandedState(expanded);

      /* 流式输出或执行中时自动滚动到底部 */
      if (isRunning || hasLiveMessage || roleCards.some(function(g) {
        return g.statusTone === 'warning' || g.statusTone === 'danger';
      })) {
        var area = document.querySelector('.content-area');
        if (area) { area.scrollTop = area.scrollHeight; }
      }
    }

    /* ══ 附件渲染（标签行式，仅图片有微小缩略图） ══ */
    function renderAttachments(items) {
      setSectionVisible('attachmentRailCard', items.length > 0);
      var container = document.getElementById('attachmentRailList');
      if (!items.length) { container.innerHTML = ''; return; }

      container.innerHTML = items.map(function(item) {
        var iconOrThumb = item.previewUri
          ? '<img class="attach-thumb" src="' + escapeHtml(item.previewUri) + '" alt="' + escapeHtml(item.name) + '" />'
          : '<span class="attach-file-icon">' + (item.isImage ? imageIcon : fileIcon) + '</span>';
        return '<div class="attach-tag">' +
          iconOrThumb +
          '<button class="attach-name" data-action="open-attachment" data-attachment-id="' + escapeHtml(item.id) + '">' + escapeHtml(item.name) + '</button>' +
          '<span class="attach-meta">' + escapeHtml(item.sizeLabel) + '</span>' +
          '<button class="attach-remove" data-action="remove-attachment" data-attachment-id="' + escapeHtml(item.id) + '" title="删除">✕</button>' +
        '</div>';
      }).join('');
    }

    /* ══ 主渲染函数 ══ */
    function render() {
      var state = viewState.current;
      if (!state) { return; }

      document.getElementById('sessionTitle').textContent = state.sessionTitle;
      document.getElementById('sessionSubtitle').textContent = state.subtitle;
      var statusEl = document.getElementById('sessionStatus');
      statusEl.className = 'status-badge ' + toneClass(state.sessionStatusTone);
      statusEl.textContent = state.sessionStatusLabel;

      var archiveBtn = document.getElementById('archiveButton');
      archiveBtn.innerHTML = state.archived ? restoreIcon : archiveIcon;
      archiveBtn.title = state.archived ? '恢复当前会话' : '归档当前会话';

      renderSessionList(state.activeSessions, state.activeSessionId, 'activeSessionList');
      renderArchivedList(state.archivedSessions, state.activeSessionId);
      document.getElementById('archivedSessionCount').textContent = String(state.archivedSessions.length);
      var archivePanel = document.getElementById('archivedPanel');
      /* 归档区域：仅当当前会话已归档时才显示，否则完全隐藏 */
      if (state.archived) {
        archivePanel.hidden = false;
        archivePanel.classList.add('open');
      } else {
        archivePanel.hidden = true;
        archivePanel.classList.remove('open');
      }

      /* 工作流下拉 */
      var wfSelect = document.getElementById('workflowSelect');
      wfSelect.innerHTML = (state.workflowOptions || []).map(function(o) {
        return '<option value="' + escapeHtml(o.id) + '">' + escapeHtml(o.name) + '</option>';
      }).join('');
      wfSelect.value = state.selectedWorkflowId || '';
      var foundWf = null;
      (state.workflowOptions || []).forEach(function(o) { if (o.id === state.selectedWorkflowId) { foundWf = o; } });
      document.getElementById('workflowLabel').textContent = foundWf ? foundWf.name : '编排实例';
      renderWorkflowPanel(state.workflowOptions, state.selectedWorkflowId);

      /* 模式下拉 */
      document.getElementById('modeSelect').value = state.selectedMode;
      var modeLabels = { approval: '审批模式', auto: '自动模式', autopilot: '全自动模式' };
      document.getElementById('modeLabel').textContent = modeLabels[state.selectedMode] || '审批模式';
      renderModePanel();

      renderThread(state);
      renderAttachments(state.attachmentItems || []);
      syncSupportRailsVisibility();

      setComposerDisabled(Boolean(state.archived));
      document.getElementById('composerInput').placeholder = state.archived
        ? '当前会话已归档，请先恢复或新建会话'
        : '描述要构建的内容';
    }

    /* ══ 发送 ══ */
    function submitCurrent() {
      var sessionId = getCurrentSessionId();
      if (!sessionId) { return; }
      var input = document.getElementById('composerInput');
      var text = (input.value || '').trim();
      if (!text) { return; }
      vscode.postMessage({
        type: 'send-message',
        sessionId: sessionId,
        text: input.value,
        workflowId: document.getElementById('workflowSelect').value,
        mode: document.getElementById('modeSelect').value,
      });
      input.value = '';
    }

    /* ══ 事件处理 ══ */
    function handleClick(event) {
      var target = event.target.closest('[data-action]');

      if (!target) {
        /* 检查下拉选项点击 */
        var optionEl = event.target.closest('.dropdown-option');
        if (optionEl) {
          var optLabel = optionEl.querySelector('.dropdown-opt-label');
          selectDropdownOption(
            optionEl.dataset.select,
            optionEl.dataset.label,
            optionEl.dataset.panel,
            optionEl.dataset.value,
            optLabel ? optLabel.textContent : ''
          );
          return;
        }
        /* 点击外部关闭下拉 */
        if (!event.target.closest('.dropdown-wrap')) {
          closeAllDropdowns();
        }
        return;
      }

      var action = target.dataset.action;
      if (action === 'refresh') { vscode.postMessage({ type: 'refresh' }); return; }
      if (action === 'open-config') { vscode.postMessage({ type: 'open-config' }); return; }
      if (action === 'open-runtime-logs') { vscode.postMessage({ type: 'open-runtime-logs' }); return; }
      if (action === 'create-session') {
        document.getElementById('composerInput').value = '';
        vscode.postMessage({ type: 'create-session' });
        return;
      }
      if (action === 'select-session') {
        vscode.postMessage({ type: 'select-session', sessionId: target.dataset.sessionId });
        return;
      }
      if (action === 'archive-current') {
        var cur = viewState.current;
        if (!cur || !cur.activeSessionId) { return; }
        vscode.postMessage({ type: 'archive-session', sessionId: cur.activeSessionId, archived: !cur.archived });
        return;
      }
      if (action === 'attach-current') {
        var sid = getCurrentSessionId();
        if (sid) { vscode.postMessage({ type: 'attach-file', sessionId: sid }); }
        return;
      }
      if (action === 'send-current') { submitCurrent(); return; }
      if (action === 'delete-session') {
        vscode.postMessage({ type: 'delete-session', sessionId: target.dataset.sessionId });
        return;
      }
      if (action === 'open-artifact-diff') {
        vscode.postMessage({ type: 'open-artifact-diff', deliveryId: target.dataset.deliveryId, artifactId: target.dataset.artifactId });
        return;
      }
      if (action === 'open-attachment') {
        var attSid = getCurrentSessionId();
        if (attSid && target.dataset.attachmentId) {
          vscode.postMessage({ type: 'open-attachment', sessionId: attSid, attachmentId: target.dataset.attachmentId });
        }
        return;
      }
      if (action === 'remove-attachment') {
        var rmSid = getCurrentSessionId();
        if (rmSid && target.dataset.attachmentId) {
          vscode.postMessage({ type: 'remove-attachment', sessionId: rmSid, attachmentId: target.dataset.attachmentId });
        }
        return;
      }
      /* 折叠分组切换 */
      if (action === 'toggle-group') {
        var groupEl = target.closest('[data-toggle-group]');
        if (groupEl) { groupEl.classList.toggle('open'); }
        return;
      }
    }

    /* 归档面板展开/收起 */
    document.getElementById('archiveToggle').addEventListener('click', function() {
      document.getElementById('archivedPanel').classList.toggle('open');
    });

    /* 下拉触发器 */
    document.querySelectorAll('.dropdown-trigger').forEach(function(btn) {
      btn.addEventListener('click', function(e) {
        e.stopPropagation();
        var panelId = btn.dataset.dropdown === 'workflow' ? 'workflowPanel' : 'modePanel';
        toggleDropdown(panelId);
      });
    });

    window.addEventListener('message', function(event) {
      var message = event.data || {};
      if (message.type === 'state') {
        viewState.current = message.state;
        render();
      }
    });

    document.addEventListener('click', handleClick);

    /* Enter 发送，Shift+Enter 换行 */
    document.getElementById('composerInput').addEventListener('keydown', function(event) {
      if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        submitCurrent();
      }
    });

    vscode.postMessage({ type: 'ready' });
  </script>
</body>
</html>`;
}
