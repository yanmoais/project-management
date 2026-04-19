import * as vscode from 'vscode';
import { ConfigManager } from '../config/configManager.js';
import { ModelCatalogService } from '../services/modelCatalogService.js';
import type { DevTeamStoredConfig } from '../config/types.js';
import { DEFAULT_PRESET_MODEL_ID } from '../templates/defaults.js';

/**
 * 保存消息负载定义。
 */
interface SavePayload {
  config: DevTeamStoredConfig;
  secretUpdates: Record<string, string>;
}

/**
 * Webview 消息定义。
 */
interface ConfigPanelMessage {
  command: 'save' | 'refreshState' | 'testConnections' | 'discoverModels';
  payload?: SavePayload;
}

/**
 * 配置中心面板。
 *
 * 负责供应商连接、模型目录、角色编排与工作流基础策略配置。
 */
export class ConfigPanel {
  private panel: vscode.WebviewPanel | undefined;
  private readonly disposables: vscode.Disposable[] = [];

  /**
   * 初始化配置中心面板。
   *
   * Args:
   * context: 扩展上下文。
   * configManager: 配置管理器。
   * modelCatalogService: 模型目录服务。
   * onConfigChanged: 配置变更回调。
   */
  constructor(
    private readonly context: vscode.ExtensionContext,
    private readonly configManager: ConfigManager,
    private readonly modelCatalogService: ModelCatalogService,
    private readonly onConfigChanged: () => void,
  ) {}

  /**
   * 打开配置中心面板。
   *
   * Returns:
   * 返回打开完成后的 Promise。
   */
  async open(): Promise<void> {
    if (this.panel) {
      this.panel.reveal(vscode.ViewColumn.One);
      void this.postState();
      return;
    }

    this.panel = vscode.window.createWebviewPanel(
      'devTeamConfig',
      '开发团队智能体配置中心',
      vscode.ViewColumn.One,
      {
        enableScripts: true,
        retainContextWhenHidden: true,
      },
    );

    this.panel.webview.html = this.buildHtml();
    this.panel.onDidDispose(() => {
      this.panel = undefined;
      this.disposeDisposables();
    }, null, this.disposables);

    this.panel.webview.onDidReceiveMessage(
      async (message: ConfigPanelMessage) => {
        if (message.command === 'save' && message.payload) {
          await this.handleSave(message.payload);
          return;
        }

        if (message.command === 'refreshState') {
          await this.postState();
          return;
        }

        if (message.command === 'testConnections') {
          const summary = await this.testAllConnections();
          void vscode.window.showInformationMessage(summary);
          return;
        }

        if (message.command === 'discoverModels') {
          const summary = await this.discoverAllModels();
          void vscode.window.showInformationMessage(summary);
        }
      },
      null,
      this.disposables,
    );

    void this.postState();
  }

  /**
   * 释放面板资源。
   *
   * Returns:
   * 无返回值。
   */
  dispose(): void {
    this.panel?.dispose();
    this.panel = undefined;
    this.disposeDisposables();
  }

  /**
   * 测试全部供应商连接。
   *
   * Returns:
   * 返回汇总文本。
   */
  async testAllConnections(): Promise<string> {
    const config = await this.configManager.loadConfig();
    if (config.providers.length === 0) {
      const emptySummary = '当前没有可测试的 AI 配置。';
      await this.postState(emptySummary);
      return emptySummary;
    }

    const results = await Promise.all(
      config.providers.map(async (provider) => {
        const secret = await this.configManager.getConnectionSecret(provider.id);
        const result = await this.modelCatalogService.testConnection(
          provider,
          secret,
        );
        return {
          providerName: provider.name,
          ...result,
        };
      }),
    );

    const summary = results
      .map(
        (item) =>
          `${item.providerName}：${item.success ? '可用' : '不可用'}，${item.message}`,
      )
      .join('\n');

    await this.postState(summary);
    return summary;
  }

  /**
   * 刷新全部供应商模型目录。
   *
   * Returns:
   * 返回汇总文本。
   */
  async discoverAllModels(): Promise<string> {
    const config = await this.configManager.loadConfig();
    if (config.providers.length === 0) {
      const emptySummary = '当前没有可刷新的 AI 配置。';
      await this.postState(emptySummary);
      return emptySummary;
    }

    const nextConfig: DevTeamStoredConfig = {
      ...config,
      modelCatalog: { ...config.modelCatalog },
    };
    const lines: string[] = [];

    for (const provider of config.providers) {
      if (!provider.enabled) {
        lines.push(`${provider.name}：已跳过，当前 AI 配置未启用。`);
        continue;
      }

      if (provider.discoveryStrategy === 'manual') {
        lines.push(`${provider.name}：已跳过，当前 AI 配置使用手工模型目录。`);
        continue;
      }

      try {
        const secret = await this.configManager.getConnectionSecret(provider.id);
        const models = await this.modelCatalogService.discoverModels(
          provider,
          secret,
        );
        nextConfig.modelCatalog[provider.id] = models;
        lines.push(`${provider.name}：刷新成功，共发现 ${models.length} 个候选模型。`);
      } catch (error) {
        lines.push(
          `${provider.name}：刷新失败，${error instanceof Error ? error.message : '未知错误。'}`,
        );
      }
    }

    await this.configManager.saveConfig(nextConfig);
    this.onConfigChanged();

    const summary = lines.join('\n');
    await this.postState(summary);
    return summary;
  }

  /**
   * 处理保存请求。
   *
   * Args:
   * payload: 保存负载。
   *
   * Returns:
   * 返回保存完成后的 Promise。
   */
  private async handleSave(payload: SavePayload): Promise<void> {
    try {
      await this.configManager.saveConfig(payload.config, payload.secretUpdates);
      this.onConfigChanged();
      await this.postState('配置已保存。');
      void vscode.window.showInformationMessage('开发团队智能体配置已保存。');
    } catch (error) {
      const message = error instanceof Error ? error.message : '未知错误。';
      await this.postState(`保存失败：${message}`);
      void vscode.window.showErrorMessage(`保存配置失败：${message}`);
    }
  }

  /**
   * 向面板推送最新状态。
   *
   * Args:
   * note: 顶部提示文本。
   *
   * Returns:
   * 返回推送完成后的 Promise。
   */
  private async postState(note = ''): Promise<void> {
    if (!this.panel) {
      return;
    }

    const config = await this.configManager.loadConfig();
    const secretStatus = await this.configManager.listSecretStatus(
      config.providers.map((item) => item.id),
    );

    await this.panel.webview.postMessage({
      type: 'state',
      payload: {
        config,
        secretStatus,
        note,
      },
    });
  }

  /**
   * 释放内部订阅资源。
   *
   * Returns:
   * 无返回值。
   */
  private disposeDisposables(): void {
    while (this.disposables.length > 0) {
      this.disposables.pop()?.dispose();
    }
  }

  /**
   * 构造 Webview HTML。
   *
   * Returns:
   * 返回完整 HTML 字符串。
   */
  private buildHtml(): string {
    return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>开发团队智能体配置中心</title>
  <style>
    :root {
      color-scheme: light dark;
      --surface-0: var(--vscode-editor-background);
      --surface-1: color-mix(in srgb, var(--vscode-editor-background) 92%, var(--vscode-sideBar-background));
      --surface-2: color-mix(in srgb, var(--vscode-editor-background) 84%, var(--vscode-sideBar-background));
      --surface-3: color-mix(in srgb, var(--vscode-editor-background) 76%, var(--vscode-sideBar-background));
      --line: color-mix(in srgb, var(--vscode-panel-border) 82%, transparent);
      --line-strong: var(--vscode-panel-border);
      --text-muted: var(--vscode-descriptionForeground);
      --brand: var(--vscode-textLink-foreground, var(--vscode-button-background));
      --brand-soft: color-mix(in srgb, var(--brand) 14%, transparent);
      --primary-bg: var(--vscode-button-background);
      --primary-fg: var(--vscode-button-foreground);
      --primary-hover: var(--vscode-button-hoverBackground);
      --secondary-bg: var(--vscode-button-secondaryBackground, var(--surface-2));
      --secondary-fg: var(--vscode-button-secondaryForeground, var(--vscode-foreground));
      --secondary-hover: var(--vscode-button-secondaryHoverBackground, var(--surface-3));
      --danger: var(--vscode-testing-iconFailed, #c74343);
      --danger-soft: color-mix(in srgb, var(--danger) 14%, transparent);
      --success: var(--vscode-testing-iconPassed, #2f8f5b);
      --success-soft: color-mix(in srgb, var(--success) 14%, transparent);
      --radius-sm: 4px;
      --radius-md: 6px;
      --radius-lg: 8px;
    }
    * { box-sizing: border-box; }
    body { margin: 0; color: var(--vscode-foreground); background: var(--surface-0); font-family: var(--vscode-font-family); font-size: var(--vscode-font-size, 13px); }
    button, input, select, textarea { font-family: inherit; }

    .shell { max-width: 1200px; margin: 0 auto; padding: 0 0 16px; display: flex; flex-direction: column; gap: 8px; }

    .compact-hero { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 8px 12px; border-bottom: 1px solid var(--line); background: var(--surface-0); }
    .hero-copy { display: flex; align-items: center; gap: 8px; min-width: 0; }
    .hero-topline { display: none; }
    .eyebrow { font-size: 10px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--text-muted); }
    .hero-chip { display: inline-flex; align-items: center; height: 18px; padding: 0 6px; border-radius: 9px; border: 1px solid var(--line); background: var(--surface-2); font-size: 10px; color: var(--text-muted); }
    .compact-hero h1 { margin: 0; font-size: 13px; line-height: 1.3; font-weight: 700; }
    .hero-subtitle { margin: 0; max-width: 760px; color: var(--text-muted); line-height: 1.5; font-size: 12px; }

    .hero-actions, .panel-actions { display: flex; flex-wrap: wrap; gap: 4px; }

    .btn { display: inline-flex; align-items: center; justify-content: center; min-height: 24px; padding: 0 8px; border: 1px solid transparent; border-radius: var(--radius-sm); font-size: 11px; line-height: 1; cursor: pointer; }
    .btn.secondary { background: var(--secondary-bg); color: var(--secondary-fg); border-color: var(--line); }
    .btn.secondary:hover { background: var(--secondary-hover); }
    .btn.danger { background: transparent; color: var(--danger); border-color: color-mix(in srgb, var(--danger) 44%, transparent); }
    .btn.danger:hover { background: var(--danger-soft); }
    .btn.save { background: var(--primary-bg); color: var(--primary-fg); }
    .btn.save:hover { background: var(--primary-hover); }
    .btn:disabled { cursor: not-allowed; opacity: 0.68; }

    .note { display: none; padding: 8px 12px; border-radius: var(--radius-md); border: 1px solid color-mix(in srgb, var(--brand) 28%, var(--line)); background: color-mix(in srgb, var(--brand) 10%, var(--surface-1)); color: var(--vscode-foreground); white-space: pre-wrap; line-height: 1.5; font-size: 12px; }

    .panel { border: 1px solid var(--line); border-radius: var(--radius-md); background: var(--surface-1); overflow: hidden; }
    .panel-header { padding: 6px 10px; border-bottom: 1px solid var(--line); display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .panel-header.compact { border-bottom: none; padding-bottom: 0; }
    .panel-title { margin: 0; font-size: 12px; font-weight: 600; line-height: 1.3; }
    .panel-subtitle { margin: 2px 0 0; color: var(--text-muted); line-height: 1.4; font-size: 10px; }
    .panel-body { padding: 8px 10px 10px; display: flex; flex-direction: column; gap: 8px; }

    .summary-bar { display: flex; flex-direction: column; gap: 4px; padding: 0 12px; }
    .summary-item { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; padding: 6px 10px; border-radius: var(--radius-sm); background: var(--surface-1); border: 1px solid var(--line); }
    .summary-copy { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1; }
    .summary-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
    .summary-label { font-size: 10px; color: var(--text-muted); letter-spacing: 0.06em; text-transform: uppercase; }
    .summary-value { font-size: 13px; font-weight: 700; line-height: 1.4; }
    .summary-help { margin: 0; font-size: 11px; color: var(--text-muted); line-height: 1.5; }
    .summary-trail { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; justify-content: flex-end; flex: 0 0 auto; }

    .config-tab-bar { display: flex; gap: 2px; padding: 2px 12px; flex-shrink: 0; }
    .config-tab-bar .tab { flex: none; padding: 3px 10px; border: none; border-radius: var(--radius-sm); background: transparent; color: var(--text-muted); font: inherit; font-size: 12px; font-weight: 500; cursor: pointer; }
    .config-tab-bar .tab:hover { background: var(--surface-1); color: var(--vscode-foreground); }
    .config-tab-bar .tab.active { background: var(--surface-1); color: var(--vscode-foreground); font-weight: 600; }

    .config-tab-content { display: none; padding: 0 12px; }
    .config-tab-content.active { display: block; }
    .config-tab-content[data-panel="roles"] .panel { overflow: visible; }

    .provider-stack, .role-stack { display: flex; flex-direction: column; gap: 6px; }
    .instance-stack { display: flex; flex-direction: column; gap: 6px; }
    .instance-card { border: 1px solid var(--line); border-radius: var(--radius-md); background: var(--surface-0); overflow: hidden; }
    .instance-card.active { border-color: color-mix(in srgb, var(--brand) 36%, var(--line)); }
    .instance-card.editing { border-color: color-mix(in srgb, var(--brand) 56%, var(--line)); }
    .instance-card.expanded { background: color-mix(in srgb, var(--brand) 3%, var(--surface-0)); overflow: visible; }
    .instance-card.enabled .instance-summary { border-left-color: color-mix(in srgb, var(--success) 56%, transparent); }
    .instance-card.disabled .instance-summary { border-left-color: color-mix(in srgb, var(--danger) 40%, transparent); }
    .instance-summary { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; padding: 8px 10px; border-left: 2px solid transparent; background: var(--surface-0); }
    .instance-summary-head { display: flex; align-items: flex-start; gap: 6px; min-width: 0; flex: 1; }

    .icon-btn { display: inline-flex; align-items: center; justify-content: center; width: 24px; min-width: 24px; height: 24px; padding: 0; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-1); color: var(--text-muted); font-size: 12px; line-height: 1; cursor: pointer; flex: 0 0 auto; }
    .icon-btn:hover { background: var(--surface-2); color: var(--vscode-foreground); }
    .instance-fold-btn { margin-top: 1px; }
    .instance-main { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1; }
    .instance-group-line, .instance-title-row { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
    .instance-name { font-size: 12px; line-height: 1.35; font-weight: 600; }
    .instance-detail-shell { display: flex; flex-direction: column; gap: 8px; padding: 8px 10px 10px; border-top: 1px solid var(--line); background: var(--surface-1); }
    .instance-editor-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
    .instance-editor-copy { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
    .instance-editor-title { font-size: 12px; font-weight: 600; line-height: 1.4; }
    .instance-editor-help { margin: 0; color: var(--text-muted); font-size: 11px; line-height: 1.5; }

    .instance-summary .provider-caption { gap: 3px 6px; font-size: 11px; line-height: 1.4; }
    .instance-summary .summary-metric { gap: 2px; }
    .instance-summary .summary-side { align-items: flex-start; gap: 4px; }
    .instance-summary .summary-badges { gap: 3px; }
    .instance-summary .btn, .instance-summary .inline-check { min-height: 24px; padding: 0 8px; font-size: 11px; }
    .instance-summary .inline-check { gap: 4px; }
    .instance-title-row .setting-inline-help { font-size: 10px; line-height: 1.3; }

    .inline-check { display: inline-flex; align-items: center; gap: 4px; min-height: 24px; padding: 0 6px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-0); color: var(--text-muted); font-size: 11px; white-space: nowrap; }

    details.provider-card { border: 1px solid var(--line); border-radius: var(--radius-md); background: var(--surface-0); overflow: hidden; }
    details.provider-card[open] { border-color: var(--line-strong); }
    .provider-summary { list-style: none; padding: 8px 10px; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 10px; background: var(--surface-0); }
    .provider-summary:hover, .role-summary:hover { background: var(--surface-1); }
    .provider-summary::-webkit-details-marker { display: none; }
    details.provider-card[open] .provider-summary { background: var(--surface-1); border-bottom: 1px solid var(--line); }
    .provider-meta { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1; }
    .provider-name-row, .role-headline { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
    .provider-name, .role-name { font-size: 12px; font-weight: 600; min-width: 0; }
    .setting-inline-help { color: var(--text-muted); font-size: 11px; line-height: 1.4; }
    .provider-caption, .role-caption { color: var(--text-muted); font-size: 11px; line-height: 1.4; display: flex; flex-wrap: wrap; gap: 3px 8px; }
    .summary-metric { display: inline-flex; align-items: center; gap: 3px; min-width: 0; }
    .summary-metric strong { color: var(--text-muted); font-weight: 600; }
    .summary-side { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
    .summary-badges { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; justify-content: flex-end; }
    .summary-hint { display: inline-flex; align-items: center; min-height: 18px; padding: 0; border: none; background: transparent; color: var(--brand); font-size: 11px; white-space: nowrap; }

    .pill { display: inline-flex; align-items: center; min-height: 18px; padding: 0 6px; border-radius: 9px; border: 1px solid var(--line); font-size: 10px; line-height: 1; background: var(--surface-2); color: var(--text-muted); }
    .pill.ok { color: var(--success); background: var(--success-soft); border-color: color-mix(in srgb, var(--success) 36%, transparent); }
    .pill.warn { color: var(--danger); background: var(--danger-soft); border-color: color-mix(in srgb, var(--danger) 36%, transparent); }

    .provider-form, .role-form, .workflow-meta, .strategy-grid { display: grid; gap: 8px 10px; grid-template-columns: repeat(2, minmax(0, 1fr)); padding: 10px; }
    .provider-form .full, .role-form .full, .workflow-meta .full, .strategy-grid .full { grid-column: 1 / -1; }
    .field { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
    .field label { font-size: 11px; font-weight: 600; color: var(--text-muted); line-height: 1.4; }
    .input, .select, .textarea { width: 100%; border-radius: var(--radius-sm); border: 1px solid var(--vscode-input-border); background: var(--vscode-input-background); color: var(--vscode-input-foreground); padding: 6px 8px; font: inherit; font-size: 12px; }
    .textarea { min-height: 90px; resize: vertical; line-height: 1.5; }
    .input:focus, .select:focus, .textarea:focus { outline: 1px solid var(--vscode-focusBorder); border-color: var(--vscode-focusBorder); }

    .switch-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; padding: 6px 8px; border-radius: var(--radius-md); background: var(--surface-0); border: 1px solid var(--line); }
    .switch-row strong { font-size: 12px; }
    .switch-row small { display: block; margin-top: 3px; color: var(--text-muted); line-height: 1.5; font-size: 11px; }
    .switch-row input[type="checkbox"], .review-option input[type="checkbox"] { accent-color: var(--brand); }

    .input-inline { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }

    .model-combobox { position: relative; display: flex; flex-direction: column; gap: 4px; }
    .model-combobox.open { z-index: 30; }
    .model-input-row { display: flex; gap: 6px; align-items: center; }
    .model-input-row .input { flex: 1; }
    .model-toggle { flex: 0 0 auto; min-width: 72px; }
    .model-menu { display: none; position: absolute; top: calc(100% + 3px); left: 0; right: 0; z-index: 10; max-height: min(480px, calc(100vh - 120px)); overflow-y: scroll; overflow-x: hidden; padding: 4px; border: 1px solid var(--line-strong); border-radius: var(--radius-md); background: var(--surface-0); box-shadow: 0 4px 12px rgba(0,0,0,0.18); overscroll-behavior: contain; scrollbar-width: thin; }
    .model-combobox.open .model-menu { display: block; }
    .model-menu::-webkit-scrollbar { width: 8px; }
    .model-menu::-webkit-scrollbar-track { background: transparent; }
    .model-menu::-webkit-scrollbar-thumb { background: color-mix(in srgb, var(--brand) 34%, var(--line)); border-radius: 999px; border: 2px solid transparent; background-clip: padding-box; }
    .model-menu::-webkit-scrollbar-thumb:hover { background: color-mix(in srgb, var(--brand) 48%, var(--line)); background-clip: padding-box; }
    .model-menu .empty { padding: 6px 8px; }

    .model-group { border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-0); overflow: hidden; margin-bottom: 3px; }
    .model-group:last-child { margin-bottom: 0; }
    .model-group[open] { border-color: color-mix(in srgb, var(--brand) 28%, var(--line)); }
    .model-group-summary { list-style: none; display: flex; align-items: flex-start; justify-content: space-between; gap: 6px; padding: 6px 8px; cursor: pointer; background: var(--surface-1); }
    .model-group-summary::-webkit-details-marker { display: none; }
    .model-group-summary:hover { background: var(--surface-2); }
    .model-group-copy { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1; }
    .model-group-title { font-size: 11px; font-weight: 600; line-height: 1.4; color: var(--vscode-foreground); }
    .model-group-copy small, .model-group-side small { color: var(--text-muted); line-height: 1.4; font-size: 10px; }
    .model-group-side { display: flex; flex-direction: column; align-items: flex-end; gap: 1px; flex: 0 0 auto; }
    .model-group-body { display: flex; flex-direction: column; gap: 2px; padding: 4px; border-top: 1px solid var(--line); background: var(--surface-0); }
    .model-option { display: flex; align-items: center; justify-content: space-between; gap: 6px; width: 100%; padding: 5px 8px; border: 1px solid transparent; border-radius: var(--radius-sm); background: transparent; color: var(--vscode-foreground); cursor: pointer; text-align: left; font: inherit; font-size: 11px; }
    .model-option:hover, .model-option.active { background: var(--surface-2); border-color: color-mix(in srgb, var(--brand) 22%, var(--line)); }
    .model-option small { color: var(--text-muted); line-height: 1.4; }

    .mode-callout { display: flex; flex-direction: column; gap: 3px; padding: 8px 10px; border: 1px solid var(--line); border-radius: var(--radius-md); background: var(--surface-0); }
    .mode-callout strong { font-size: 12px; }
    .mode-callout small { color: var(--text-muted); line-height: 1.5; font-size: 11px; }

    .provider-catalog { display: flex; flex-wrap: wrap; gap: 4px; padding: 0 10px 10px; background: var(--surface-1); }
    .detail-label { padding: 0 10px; color: var(--text-muted); font-size: 10px; font-weight: 600; }
    .provider-catalog .empty, .empty { width: 100%; padding: 10px 12px; border-radius: var(--radius-md); border: 1px dashed var(--line); color: var(--text-muted); background: var(--surface-2); line-height: 1.5; text-align: left; font-size: 11px; }

    details.role-card { border: 1px solid var(--line); border-radius: var(--radius-md); background: var(--surface-0); overflow: hidden; }
    details.role-card[open] { border-color: var(--line-strong); overflow: visible; }
    .role-card.dragging { opacity: 0.56; border-style: dashed; }
    .role-card.drop-target { border-color: color-mix(in srgb, var(--brand) 54%, transparent); }
    .role-summary { list-style: none; padding: 8px 10px; display: flex; align-items: center; justify-content: space-between; gap: 10px; cursor: pointer; background: var(--surface-0); }
    .role-summary::-webkit-details-marker { display: none; }
    details.role-card[open] .role-summary { background: var(--surface-1); border-bottom: 1px solid var(--line); }
    .role-summary-main { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1; }

    .role-read-list { display: flex; flex-direction: column; gap: 6px; }
    .role-read-card { border: 1px solid var(--line); border-radius: var(--radius-md); background: var(--surface-0); padding: 8px 10px; display: flex; flex-direction: column; gap: 6px; }
    .role-read-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; flex-wrap: wrap; }

    .drag-handle { display: inline-flex; align-items: center; min-height: 18px; padding: 0 5px; cursor: grab; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-0); color: var(--text-muted); font-size: 10px; user-select: none; }
    .drag-handle:active { cursor: grabbing; }

    .review-targets { display: flex; flex-wrap: wrap; gap: 4px; border: 1px solid var(--line); border-radius: var(--radius-md); padding: 6px; background: var(--surface-1); }
    .review-option { display: inline-flex; align-items: center; gap: 6px; min-height: 28px; padding: 0 8px; border-radius: var(--radius-sm); border: 1px solid var(--line); background: var(--surface-0); font-size: 11px; cursor: pointer; }

    .section-tip { color: var(--text-muted); font-size: 11px; line-height: 1.5; margin: 0; }

    .footer-actions { position: sticky; bottom: 0; display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; padding: 6px 12px; border-top: 1px solid var(--line); background: var(--surface-0); }
    .footer-actions .btn { min-width: 120px; }

    .tab-section-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; flex-wrap: wrap; }

    @media (max-width: 1080px) { .provider-form, .role-form, .workflow-meta, .strategy-grid { grid-template-columns: 1fr; } }
    @media (max-width: 720px) { .shell { padding: 10px; } .compact-hero { flex-direction: column; } .hero-actions, .panel-actions, .summary-side { width: 100%; justify-content: flex-start; } .summary-item, .instance-summary { flex-direction: column; } .summary-trail { justify-content: flex-start; } .btn { min-width: 0; } }
  </style>
</head>
<body>
  <div class="shell">
    <header class="compact-hero">
      <div class="hero-copy">
        <div class="hero-topline">
          <span class="eyebrow">配置中心</span>
          <span class="hero-chip">AI 编排</span>
        </div>
        <h1>智能体配置中心</h1>
      </div>
      <div class="hero-actions">
        <button class="btn secondary" id="testConnectionsBtn">测试配置</button>
        <button class="btn secondary" id="discoverModelsBtn">刷新模型</button>
        <button class="btn save" id="saveBtn">保存配置</button>
      </div>
    </header>

    <div class="note" id="noteBar"></div>

    <section class="summary-bar" id="summaryBar">
    </section>

    <nav class="config-tab-bar" id="configTabBar">
      <button class="tab active" data-tab="connections">AI 配置</button>
      <button class="tab" data-tab="roles">角色编排</button>
      <button class="tab" data-tab="strategy">执行与审批</button>
    </nav>

    <div class="config-tab-content active" data-panel="connections">
      <section class="panel">
        <div class="panel-header">
          <div>
            <h2 class="panel-title">AI 服务配置</h2>
          </div>
          <div class="panel-actions">
            <button class="btn secondary" id="collapseProvidersBtn">收起</button>
            <button class="btn secondary" id="expandProvidersBtn">展开</button>
            <button class="btn secondary" id="addProviderBtn">新增</button>
          </div>
        </div>
        <div class="panel-body">
          <div class="provider-stack" id="providersContainer"></div>
        </div>
      </section>
    </div>

    <div class="config-tab-content" data-panel="roles">
      <section class="panel">
        <div class="panel-header">
          <div>
            <h2 class="panel-title">角色编排</h2>
          </div>
          <div class="panel-actions">
            <button class="btn secondary" id="addComposerBtn">新增实例</button>
            <button class="btn secondary" id="collapseRolesBtn">收起</button>
            <button class="btn secondary" id="expandRolesBtn">展开</button>
            <button class="btn secondary" id="addRoleBtn">新增角色</button>
          </div>
        </div>
        <div class="panel-body">
          <p class="section-tip">勾选启用实例作为唯一生效入口，点击左侧查看详情，右侧“编辑”进入修改。</p>
          <div class="instance-stack" id="composerInstanceList"></div>
        </div>
      </section>
    </div>

    <div class="config-tab-content" data-panel="strategy">
      <section class="panel">
        <div class="panel-header compact">
          <div>
            <h2 class="panel-title">执行与审批</h2>
          </div>
        </div>
        <div class="panel-body">
          <div class="strategy-grid" id="strategyGrid"></div>
        </div>
      </section>
    </div>

    <div class="footer-actions">
      <div class="section-tip">保存时会更新所有编排实例并自动保留在用角色。</div>
      <button class="btn save" id="saveBtnBottom">保存配置</button>
    </div>
  </div>

  <script>
    const vscode = acquireVsCodeApi();

    const vendorPresets = {
      openrouter: {
        label: 'OpenRouter',
        defaultName: '默认 OpenRouter 配置',
        baseUrl: 'https://openrouter.ai/api/v1',
        authScheme: 'bearer',
        discoveryStrategy: 'models-endpoint'
      },
      openai: {
        label: 'OpenAI',
        defaultName: '默认 OpenAI 配置',
        baseUrl: 'https://api.openai.com/v1',
        authScheme: 'bearer',
        discoveryStrategy: 'models-endpoint'
      },
      anthropic: {
        label: 'Anthropic',
        defaultName: '默认 Anthropic 配置',
        baseUrl: 'https://api.anthropic.com/v1',
        authScheme: 'x-api-key',
        discoveryStrategy: 'provider-adapter'
      },
      deepseek: {
        label: 'DeepSeek',
        defaultName: '默认 DeepSeek 配置',
        baseUrl: 'https://api.deepseek.com/v1',
        authScheme: 'bearer',
        discoveryStrategy: 'models-endpoint'
      },
      siliconflow: {
        label: 'SiliconFlow',
        defaultName: '默认 SiliconFlow 配置',
        baseUrl: 'https://api.siliconflow.com/v1',
        authScheme: 'bearer',
        discoveryStrategy: 'models-endpoint'
      },
      'azure-openai': {
        label: 'Azure OpenAI',
        defaultName: '默认 Azure OpenAI 配置',
        baseUrl: '',
        authScheme: 'header-map',
        discoveryStrategy: 'manual'
      },
      'custom-openai': {
        label: '自定义 OpenAI 兼容接口',
        defaultName: '自定义 OpenAI 配置',
        baseUrl: '',
        authScheme: 'bearer',
        discoveryStrategy: 'models-endpoint'
      },
      'custom-http': {
        label: '自定义 HTTP 供应商',
        defaultName: '自定义 HTTP 配置',
        baseUrl: '',
        authScheme: 'header-map',
        discoveryStrategy: 'manual'
      }
    };

    const vendorOptions = Object.keys(vendorPresets);
    const authSchemeOptions = [
      { value: 'bearer', label: 'Bearer' },
      { value: 'x-api-key', label: 'X-API-Key' },
      { value: 'header-map', label: 'Header 原样透传' }
    ];
    const discoveryOptions = [
      { value: 'models-endpoint', label: '读取 /models' },
      { value: 'provider-adapter', label: '供应商适配器' },
      { value: 'static-catalog', label: '静态目录' },
      { value: 'manual', label: '手工维护' }
    ];
    const executionModes = [
      { value: 'approval', label: '审批模式' },
      { value: 'auto', label: '自动模式' },
      { value: 'autopilot', label: '全自动模式' }
    ];
    const COMPOSER_WORKFLOW_PREFIX = 'workflow-instance-';

    let serverState = {
      config: {
        version: '0.1.0',
        providers: [],
        roles: [],
        workflows: [],
        modelCatalog: {},
        settings: {
          defaultWorkflowId: '',
          executionMode: 'approval',
          requireApprovalBeforeWrite: true,
          requireApprovalBeforeRunCommand: true,
          commandAllowList: []
        }
      },
      secretStatus: {},
      note: ''
    };

    let draft = createDraft(serverState.config);
    let dragRoleIndex = null;
    let clientNote = '';
    let isSaving = false;
    let saveTimeoutId = null;

    window.addEventListener('message', function(event) {
      const message = event.data;
      if (message.type !== 'state') {
        return;
      }

      const previousDraft = draft;
      serverState = message.payload;
      draft = createDraft(serverState.config, previousDraft);
      clientNote = '';
      setSavingState(false);
      render();
    });

    document.getElementById('saveBtn').addEventListener('click', saveConfig);
    document.getElementById('saveBtnBottom').addEventListener('click', saveConfig);
    document.getElementById('testConnectionsBtn').addEventListener('click', function() {
      vscode.postMessage({ command: 'testConnections' });
    });
    document.getElementById('discoverModelsBtn').addEventListener('click', function() {
      vscode.postMessage({ command: 'discoverModels' });
    });
    document.getElementById('collapseProvidersBtn').addEventListener('click', function() {
      setAllProviderCardsOpen(false);
    });
    document.getElementById('expandProvidersBtn').addEventListener('click', function() {
      setAllProviderCardsOpen(true);
    });
    document.getElementById('collapseRolesBtn').addEventListener('click', function() {
      setAllRoleCardsOpen(false);
    });
    document.getElementById('expandRolesBtn').addEventListener('click', function() {
      setAllRoleCardsOpen(true);
    });
    document.getElementById('addProviderBtn').addEventListener('click', addProvider);
    document.getElementById('addRoleBtn').addEventListener('click', addRole);
    document.getElementById('addComposerBtn').addEventListener('click', addComposerInstance);

    document.addEventListener('click', function(event) {
      if (!event.target.closest('.model-combobox')) {
        closeModelMenu();
      }
    });

    document.getElementById('configTabBar').addEventListener('click', function(event) {
      var button = event.target.closest('.tab');
      if (!button) {
        return;
      }

      var tabKey = button.getAttribute('data-tab');
      if (!tabKey) {
        return;
      }

      document.querySelectorAll('#configTabBar .tab').forEach(function(item) {
        item.classList.toggle('active', item === button);
      });

      document.querySelectorAll('.config-tab-content').forEach(function(panel) {
        panel.classList.toggle('active', panel.getAttribute('data-panel') === tabKey);
      });
    });

    vscode.postMessage({ command: 'refreshState' });

    function createDraft(config, previousDraft) {
      const cloned = deepClone(config);
      const composers = createComposerList(cloned);
      const selectedComposerId = resolveSelectedComposerId(
        composers,
        previousDraft ? previousDraft.selectedComposerId : ''
      );
      const composerRoleIds = collectComposerRoleIds(composers);
      return {
        config: cloned,
        composers: composers,
        selectedComposerId: selectedComposerId,
        expandedComposerId: resolveExpandedComposerId(
          composers,
          previousDraft ? previousDraft.expandedComposerId : '',
          selectedComposerId
        ),
        editingComposerId: resolveEditingComposerId(
          composers,
          previousDraft ? previousDraft.editingComposerId : ''
        ),
        secretUpdates: previousDraft && previousDraft.secretUpdates
          ? { ...previousDraft.secretUpdates }
          : {},
        roleOpenState: Object.fromEntries(composerRoleIds.map(function(roleId) {
          if (previousDraft && previousDraft.roleOpenState && Object.prototype.hasOwnProperty.call(previousDraft.roleOpenState, roleId)) {
            return [roleId, previousDraft.roleOpenState[roleId]];
          }
          return [roleId, false];
        })),
        providerOpenState: Object.fromEntries((cloned.providers || []).map(function(item) {
          if (previousDraft && previousDraft.providerOpenState && Object.prototype.hasOwnProperty.call(previousDraft.providerOpenState, item.id)) {
            return [item.id, previousDraft.providerOpenState[item.id]];
          }
          return [item.id, false];
        })),
        modelGroupOpenState: previousDraft && previousDraft.modelGroupOpenState
          ? { ...previousDraft.modelGroupOpenState }
          : {},
        modelPickerRoleId: previousDraft && previousDraft.modelPickerRoleId
          ? previousDraft.modelPickerRoleId
          : ''
      };
    }

    function createComposerList(config) {
      const editableWorkflows = pickEditableWorkflows(config);
      if (editableWorkflows.length) {
        return editableWorkflows.map(function(workflow) {
          return buildComposerFromWorkflow(config, workflow);
        });
      }

      const seedWorkflow = pickBaseWorkflow(config);
      return [buildComposerFromWorkflow(config, seedWorkflow, {
        workflowId: 'workflow-main',
        name: seedWorkflow && seedWorkflow.id === 'workflow-main'
          ? seedWorkflow.name
          : '默认编排实例',
        description: seedWorkflow && seedWorkflow.id === 'workflow-main'
          ? seedWorkflow.description
          : '由配置中心维护的默认多角色编排实例。',
        enabled: true,
        setAsDefault: true
      })];
    }

    function buildComposerFromWorkflow(config, workflow, overrides) {
      const items = deriveComposerItems(config, workflow);
      const workflowId = overrides && overrides.workflowId
        ? overrides.workflowId
        : (workflow && workflow.id ? workflow.id : uniqueId(COMPOSER_WORKFLOW_PREFIX));

      return {
        workflowId: workflowId,
        sourceWorkflowId: workflow ? workflow.id : undefined,
        name: overrides && overrides.name
          ? overrides.name
          : (workflow && workflow.name ? workflow.name : '新编排实例'),
        description: overrides && overrides.description
          ? overrides.description
          : (workflow && workflow.description ? workflow.description : '用于保存一组独立角色、模型和执行顺序的编排实例。'),
        enabled: overrides && typeof overrides.enabled === 'boolean'
          ? overrides.enabled
          : !workflow || workflow.enabled !== false,
        setAsDefault: overrides && typeof overrides.setAsDefault === 'boolean'
          ? overrides.setAsDefault
          : config.settings.defaultWorkflowId === workflowId,
        items: items
      };
    }

    function pickEditableWorkflows(config) {
      return (config.workflows || []).filter(function(workflow) {
        return isComposerWorkflow(workflow);
      });
    }

    function pickBaseWorkflow(config) {
      return (config.workflows || []).find(function(item) {
        return item.id === config.settings.defaultWorkflowId;
      }) || config.workflows[0];
    }

    function isComposerWorkflow(workflow) {
      return Boolean(
        workflow
        && (
          workflow.origin === 'composer'
          || workflow.id === 'workflow-main'
          || workflow.id.indexOf(COMPOSER_WORKFLOW_PREFIX) === 0
        )
      );
    }

    function resolveSelectedComposerId(composers, previousSelectedComposerId) {
      if (previousSelectedComposerId && composers.some(function(item) {
        return item.workflowId === previousSelectedComposerId;
      })) {
        return previousSelectedComposerId;
      }

      const enabledComposer = composers.find(function(item) {
        return item.enabled !== false;
      });
      if (enabledComposer) {
        return enabledComposer.workflowId;
      }

      const defaultComposer = composers.find(function(item) {
        return item.setAsDefault;
      });
      return defaultComposer ? defaultComposer.workflowId : (composers[0] ? composers[0].workflowId : '');
    }

    function resolveExpandedComposerId(composers, previousExpandedComposerId, selectedComposerId) {
      if (previousExpandedComposerId && composers.some(function(item) {
        return item.workflowId === previousExpandedComposerId;
      })) {
        return previousExpandedComposerId;
      }

      return selectedComposerId || (composers[0] ? composers[0].workflowId : '');
    }

    function resolveEditingComposerId(composers, previousEditingComposerId) {
      if (previousEditingComposerId && composers.some(function(item) {
        return item.workflowId === previousEditingComposerId;
      })) {
        return previousEditingComposerId;
      }

      return '';
    }

    function collectComposerRoleIds(composers) {
      const roleIds = new Set();
      (composers || []).forEach(function(composer) {
        (composer.items || []).forEach(function(item) {
          roleIds.add(item.roleId);
        });
      });
      return Array.from(roleIds);
    }

    function getComposerById(workflowId) {
      return (draft.composers || []).find(function(item) {
        return item.workflowId === workflowId;
      });
    }

    function getEnabledComposer() {
      return (draft.composers || []).find(function(item) {
        return item.enabled !== false;
      }) || draft.composers[0];
    }

    function getCurrentComposer() {
      return getComposerById(draft.expandedComposerId)
        || getComposerById(draft.selectedComposerId)
        || getEnabledComposer()
        || draft.composers[0];
    }

    function getExpandedComposer() {
      return getComposerById(draft.expandedComposerId) || getCurrentComposer();
    }

    function getEditingComposer() {
      return getComposerById(draft.editingComposerId);
    }

    function ensureComposerEditing(actionLabel) {
      const composer = getEditingComposer();
      if (composer) {
        draft.selectedComposerId = composer.workflowId;
        draft.expandedComposerId = composer.workflowId;
        return composer;
      }

      showClientNote('请先点击需要修改的实例右侧“编辑”按钮，再' + actionLabel + '。');
      return undefined;
    }

    function normalizeComposerName(value) {
      return String(value || '').trim() || '未命名实例';
    }

    function buildUniqueComposerName(baseName, excludeWorkflowId) {
      const normalizedBaseName = String(baseName || '').trim() || '新编排实例';
      const existingNames = new Set((draft.composers || []).filter(function(item) {
        return item.workflowId !== excludeWorkflowId;
      }).map(function(item) {
        return normalizeComposerName(item.name);
      }));

      if (!existingNames.has(normalizedBaseName)) {
        return normalizedBaseName;
      }

      let suffix = 2;
      while (existingNames.has(normalizedBaseName + ' ' + suffix)) {
        suffix += 1;
      }
      return normalizedBaseName + ' ' + suffix;
    }

    function findDuplicateComposerName(composers) {
      const seen = new Set();
      for (const composer of composers || []) {
        const normalizedName = normalizeComposerName(composer.name);
        if (seen.has(normalizedName)) {
          return normalizedName;
        }
        seen.add(normalizedName);
      }
      return '';
    }

    function pickComposerFallback(targetIndex) {
      if (!draft.composers.length) {
        return undefined;
      }

      const enabledComposer = draft.composers.find(function(item) {
        return item.enabled !== false;
      });
      const indexedComposer = draft.composers[targetIndex] || draft.composers[targetIndex - 1];
      return enabledComposer || indexedComposer || draft.composers[0];
    }

    function deriveComposerItems(config, workflow) {
      const items = [];
      let inParallel = false;
      let branchIndex = 0;
      let previousRoleId = '';

      (workflow && Array.isArray(workflow.nodes) ? workflow.nodes : []).forEach(function(node) {
        if (node.type === 'parallel') {
          inParallel = true;
          branchIndex = 0;
          return;
        }

        if (node.type === 'merge') {
          inParallel = false;
          branchIndex = 0;
          return;
        }

        if (!['role', 'review', 'fix'].includes(node.type) || !node.roleId) {
          return;
        }

        items.push({
          roleId: node.roleId,
          parallel: inParallel && branchIndex > 0
        });

        const role = config.roles.find(function(item) {
          return item.id === node.roleId;
        });
        if (role && node.type === 'review' && (!Array.isArray(role.reviewTargets) || role.reviewTargets.length === 0) && previousRoleId) {
          role.reviewTargets = [previousRoleId];
        }

        previousRoleId = node.roleId;
        branchIndex += 1;
      });

      if (items.length > 0) {
        return items;
      }

      return (config.roles || [])
        .filter(function(role) {
          return role.enabled !== false;
        })
        .map(function(role) {
          return {
            roleId: role.id,
            parallel: false
          };
        });
    }

    function render() {
      renderNote();
      renderSaveButtons();
      renderSummary();
      renderProviders();
      renderComposerDetailPanels();
      renderStrategy();
      syncModelMenuVisibility();
    }

    function renderComposerDetailPanels() {
      renderComposerInstances();
      renderWorkflowMeta();
      renderRoles();
    }

    function renderComposerDetailPanelsWithSummary() {
      renderSummary();
      renderComposerDetailPanels();
    }

    function renderNote() {
      const noteEl = document.getElementById('noteBar');
      const note = clientNote || serverState.note || '';
      noteEl.style.display = note ? 'block' : 'none';
      noteEl.textContent = note;
    }

    function renderSaveButtons() {
      const topButton = document.getElementById('saveBtn');
      const bottomButton = document.getElementById('saveBtnBottom');
      const label = isSaving ? '正在保存...' : '保存配置';

      [topButton, bottomButton].forEach(function(button) {
        if (!button) {
          return;
        }
        button.disabled = isSaving;
        button.textContent = label;
      });
    }

    function showClientNote(message) {
      clientNote = message;
      renderNote();
    }

    function clearSaveTimeout() {
      if (saveTimeoutId) {
        window.clearTimeout(saveTimeoutId);
        saveTimeoutId = null;
      }
    }

    function setSavingState(nextSaving) {
      isSaving = nextSaving;
      clearSaveTimeout();

      if (nextSaving) {
        saveTimeoutId = window.setTimeout(function() {
          isSaving = false;
          showClientNote('保存请求已发出，但暂时没有收到结果。请再试一次，或打开扩展输出继续排查。');
          renderSaveButtons();
        }, 15000);
      }

      renderSaveButtons();
    }

    function renderSummary() {
      const summaryBar = document.getElementById('summaryBar');
      const providerCount = draft.config.providers.length;
      const enabledProviderCount = draft.config.providers.filter(function(provider) {
        return provider.enabled;
      }).length;
      const composer = getCurrentComposer();
      const enabledComposer = getEnabledComposer();
      const currentModeLabel = composer && composer.workflowId === draft.editingComposerId ? '编辑模式' : '阅读模式';
      const instanceCount = draft.composers.length;
      const enabledInstanceCount = draft.composers.filter(function(item) {
        return item.enabled !== false;
      }).length;
      const enabledRoleCount = composer ? getEnabledComposerItems(composer).length : 0;
      const roleCount = composer ? composer.items.length : 0;
      const discoveredCount = draft.config.providers.reduce(function(total, provider) {
        const models = draft.config.modelCatalog[provider.id] || [];
        return total + models.length;
      }, 0);
      const defaultComposer = draft.composers.find(function(item) {
        return item.setAsDefault;
      });

      summaryBar.innerHTML = [
        '<div class="summary-item">',
        '  <div class="summary-copy">',
        '    <div class="summary-head">',
        '      <div class="summary-label">AI 配置</div>',
        '      <div class="summary-value">已启用 ' + enabledProviderCount + ' 项</div>',
        '    </div>',
        '    <p class="summary-help">已登记 ' + discoveredCount + ' 个候选模型，并分别保存密钥状态。</p>',
        '  </div>',
        '  <div class="summary-trail">',
        '    <span class="pill ok">启用 ' + enabledProviderCount + '</span>',
        '    <span class="pill">总计 ' + providerCount + '</span>',
        '  </div>',
        '</div>',
        '<div class="summary-item">',
        '  <div class="summary-copy">',
        '    <div class="summary-head">',
        '      <div class="summary-label">编排实例</div>',
        '      <div class="summary-value">当前启用 ' + enabledInstanceCount + ' 组</div>',
        '    </div>',
        '    <p class="summary-help">当前生效：' + escapeHtml(enabledComposer ? enabledComposer.name : '未选择实例') + '；当前查看：' + escapeHtml(composer ? composer.name : '未选择实例') + '（' + currentModeLabel + '）</p>',
        '  </div>',
        '  <div class="summary-trail">',
        '    <span class="pill ' + (enabledInstanceCount === 1 ? 'ok' : 'warn') + '">启用 ' + enabledInstanceCount + '</span>',
        '    <span class="pill">总计 ' + instanceCount + '</span>',
        '  </div>',
        '</div>',
        '<div class="summary-item">',
        '  <div class="summary-copy">',
        '    <div class="summary-head">',
        '      <div class="summary-label">当前实例角色</div>',
        '      <div class="summary-value">启用 ' + enabledRoleCount + ' 个</div>',
        '    </div>',
        '    <p class="summary-help">启用角色会写入当前实例工作流；停用角色只保留配置。</p>',
        '  </div>',
        '  <div class="summary-trail">',
        '    <span class="pill ok">启用 ' + enabledRoleCount + '</span>',
        '    <span class="pill">总计 ' + roleCount + '</span>',
        '  </div>',
        '</div>',
        '<div class="summary-item">',
        '  <div class="summary-copy">',
        '    <div class="summary-head">',
        '      <div class="summary-label">默认执行</div>',
        '      <div class="summary-value">' + escapeHtml(getExecutionModeLabel(draft.config.settings.executionMode)) + '</div>',
        '    </div>',
        '    <p class="summary-help">' + escapeHtml(defaultComposer ? ('默认实例：' + defaultComposer.name) : '未指定默认实例，保存时会回退到首个可用工作流') + '</p>',
        '  </div>',
        '  <div class="summary-trail">',
        '    <span class="pill">' + escapeHtml(getExecutionModeLabel(draft.config.settings.executionMode)) + '</span>',
        defaultComposer ? '    <span class="pill ok">默认入口</span>' : '',
        '  </div>',
        '</div>'
      ].join('');
    }

    function renderProviders() {
      const container = document.getElementById('providersContainer');
      if (!draft.config.providers.length) {
        container.innerHTML = '<div class="empty">当前还没有 AI 配置，请先新增一个服务配置。</div>';
        return;
      }

      container.innerHTML = draft.config.providers.map(function(provider, index) {
        const models = draft.config.modelCatalog[provider.id] || [];
        const secretBadge = resolveSecretBadge(provider.id);
        const preset = vendorPresets[provider.vendorType] || { label: provider.vendorType };
        const providerOpen = draft.providerOpenState[provider.id] !== false;
        const providerHeadline = [preset.label, provider.authScheme || '未设置', getDiscoveryLabel(provider.discoveryStrategy)].join(' · ');
        const catalogMarkup = models.length
          ? models.slice(0, 12).map(function(model) {
              return '<span class="pill">' + escapeHtml(model.displayName || model.id) + '</span>';
            }).join('')
          : '<div class="empty">当前 AI 配置还没有模型目录。可以先保存访问密钥，再点击顶部“刷新模型目录”。</div>';

        return [
          '<details class="provider-card" data-provider-id="' + escapeAttr(provider.id) + '" ' + (providerOpen ? 'open' : '') + '>',
          '  <summary class="provider-summary">',
          '    <div class="provider-meta">',
          '      <div class="provider-name-row">',
          '        <span class="provider-name">' + escapeHtml(provider.name || preset.label) + '</span>',
          '        <span class="setting-inline-help">' + escapeHtml(providerHeadline) + '</span>',
          '      </div>',
          '      <div class="provider-caption">',
          '        <span class="summary-metric"><strong>地址</strong>' + escapeHtml(summarizeBaseUrl(provider.baseUrl)) + '</span>',
          '        <span class="summary-metric"><strong>模型</strong>' + models.length + ' 个</span>',
          '        <span class="summary-metric"><strong>密钥</strong>' + escapeHtml(secretBadge.text) + '</span>',
          '      </div>',
          '    </div>',
          '    <div class="summary-side">',
          '      <div class="summary-badges">',
          '        <span class="pill">' + escapeHtml(preset.label) + '</span>',
          '        <span class="pill ' + (provider.enabled ? 'ok' : 'warn') + '">' + (provider.enabled ? '已启用' : '已停用') + '</span>',
          '      </div>',
          '      <span class="summary-hint">' + (providerOpen ? '收起编辑' : '展开编辑') + '</span>',
          '      <button type="button" class="btn danger" data-provider-remove="' + index + '">移除</button>',
          '    </div>',
          '  </summary>',
          '  <div class="provider-form">',
          '    <div class="field">',
          '      <label>AI 配置名称</label>',
          '      <input class="input" data-provider-index="' + index + '" data-field="name" value="' + escapeAttr(provider.name) + '" />',
          '    </div>',
          '    <div class="field">',
          '      <label>AI 服务商</label>',
          '      <select class="select" data-provider-index="' + index + '" data-field="vendorType">',
                   buildOptions(vendorOptions.map(function(value) {
                     return { value: value, label: vendorPresets[value].label };
                   }), provider.vendorType),
          '      </select>',
          '    </div>',
          '    <div class="field full">',
          '      <label>接口地址</label>',
          '      <input class="input" data-provider-index="' + index + '" data-field="baseUrl" value="' + escapeAttr(provider.baseUrl || '') + '" placeholder="例如：https://api.openai.com/v1" />',
          '    </div>',
          '    <div class="field">',
          '      <label>鉴权方式</label>',
          '      <select class="select" data-provider-index="' + index + '" data-field="authScheme">',
                   buildOptions(authSchemeOptions, provider.authScheme),
          '      </select>',
          '    </div>',
          '    <div class="field">',
          '      <label>模型获取方式</label>',
          '      <select class="select" data-provider-index="' + index + '" data-field="discoveryStrategy">',
                   buildOptions(discoveryOptions, provider.discoveryStrategy),
          '      </select>',
          '    </div>',
          '    <div class="field full">',
          '      <label>访问密钥</label>',
          '      <div class="input-inline">',
          '        <input class="input" type="password" data-provider-secret="' + provider.id + '" placeholder="' + escapeAttr(getSecretPlaceholder(provider.id)) + '" />',
          '        <button type="button" class="btn secondary" data-provider-clear-secret="' + provider.id + '">清空已保存密钥</button>',
          '      </div>',
          '    </div>',
          '    <div class="field full">',
          '      <div class="switch-row">',
          '        <div>',
          '          <strong>启用该 AI 配置</strong>',
          '          <small>停用后不会参与模型刷新和角色调用，但会保留已录入的服务参数。</small>',
          '        </div>',
          '        <input type="checkbox" data-provider-index="' + index + '" data-field="enabled" ' + (provider.enabled ? 'checked' : '') + ' />',
          '      </div>',
          '    </div>',
          '  </div>',
          '  <div class="detail-label">可用模型列表</div>',
          '  <div class="provider-catalog">' + catalogMarkup + '</div>',
          '</details>'
        ].join('');
      }).join('');

      container.querySelectorAll('details.provider-card').forEach(function(detailsEl) {
        detailsEl.addEventListener('toggle', function() {
          draft.providerOpenState[detailsEl.dataset.providerId] = detailsEl.open;
        });
      });

      container.querySelectorAll('[data-provider-remove]').forEach(function(button) {
        button.addEventListener('click', function(event) {
          event.preventDefault();
          event.stopPropagation();
          removeProvider(Number(button.getAttribute('data-provider-remove')));
        });
      });

      container.querySelectorAll('[data-provider-clear-secret]').forEach(function(button) {
        button.addEventListener('click', function(event) {
          event.preventDefault();
          event.stopPropagation();
          const providerId = button.getAttribute('data-provider-clear-secret');
          draft.secretUpdates[providerId] = '__DELETE__';
          renderProviders();
        });
      });

      container.querySelectorAll('[data-provider-index][data-field]').forEach(function(input) {
        input.addEventListener('change', function() {
          const providerIndex = Number(input.getAttribute('data-provider-index'));
          const field = input.getAttribute('data-field');
          const provider = draft.config.providers[providerIndex];
          if (!provider || !field) {
            return;
          }

          if (field === 'enabled') {
            provider.enabled = Boolean(input.checked);
            renderSummary();
            renderProviders();
            return;
          }

          provider[field] = input.value;
          if (field === 'vendorType') {
            applyVendorPreset(provider);
          }
          renderSummary();
          renderProviders();
          renderRoles();
        });
      });

      container.querySelectorAll('[data-provider-secret]').forEach(function(input) {
        input.addEventListener('input', function() {
          const providerId = input.getAttribute('data-provider-secret');
          const value = input.value;
          if (!providerId) {
            return;
          }

          if (!value) {
            delete draft.secretUpdates[providerId];
            return;
          }

          draft.secretUpdates[providerId] = value;
        });
      });
    }

    function renderComposerInstances() {
      const container = document.getElementById('composerInstanceList');
      if (!draft.composers.length) {
        container.innerHTML = '<div class="empty">当前还没有编排实例，请先新增一个实例。</div>';
        return;
      }

      container.innerHTML = draft.composers.map(function(composer, index) {
        const enabledItemCount = getEnabledComposerItems(composer).length;
        const active = composer.workflowId === draft.selectedComposerId;
        const expanded = composer.workflowId === draft.expandedComposerId;
        const editing = composer.workflowId === draft.editingComposerId;
        const enabled = composer.enabled !== false;
        const statePill = editing
          ? '        <span class="pill">编辑中</span>'
          : (expanded ? '        <span class="pill">阅读中</span>' : '');
        const detailTitle = (editing ? '编辑模式：' : '阅读模式：') + escapeHtml(composer.name || ('实例 ' + (index + 1)));
        const detailHelp = editing
          ? '这里维护实例名称、当前生效入口和当前实例下的角色；停用角色只会退出当前实例工作流。'
          : '当前为阅读模式，只查看实例配置。点击右侧“编辑”后，才可以修改实例名称和角色编排。';
        return [
          '<section class="instance-card ' + (active ? 'active ' : '') + (enabled ? 'enabled ' : 'disabled ') + (expanded ? 'expanded ' : '') + (editing ? 'editing' : '') + '">',
          '  <div class="instance-summary">',
          '    <div class="instance-summary-head">',
          '      <button type="button" class="icon-btn instance-fold-btn" data-instance-detail="' + escapeAttr(composer.workflowId) + '" title="' + (expanded ? '收起详情' : '展开详情') + '">' + (expanded ? '-' : '+') + '</button>',
          '      <div class="instance-main">',
          '        <div class="instance-group-line">',
          enabled
            ? '          <span class="pill ok">已启用</span>'
            : '          <span class="pill">未启用</span>',
          statePill,
          composer.setAsDefault ? '          <span class="pill ok">默认</span>' : '',
          '        </div>',
          '        <div class="instance-title-row">',
          '          <span class="instance-name">' + escapeHtml(composer.name || ('实例 ' + (index + 1))) + '</span>',
          '          <span class="setting-inline-help">实例 ' + (index + 1) + '</span>',
          '        </div>',
          '        <div class="provider-caption">',
          '          <span class="summary-metric"><strong>角色</strong>' + composer.items.length + ' 个</span>',
          '          <span class="summary-metric"><strong>启用</strong>' + enabledItemCount + ' 个</span>',
          '          <span class="summary-metric"><strong>状态</strong>' + (enabled ? '保存后生效' : '仅保留配置') + '</span>',
          '        </div>',
          '      </div>',
          '    </div>',
          '    <div class="summary-side">',
          '      <label class="inline-check"><span>启用</span><input type="checkbox" data-instance-toggle="' + escapeAttr(composer.workflowId) + '" ' + (enabled ? 'checked' : '') + ' /></label>',
          '      <button type="button" class="btn secondary" data-instance-edit="' + escapeAttr(composer.workflowId) + '">' + (editing ? '完成编辑' : '编辑') + '</button>',
          '      <button type="button" class="btn secondary" data-instance-duplicate="' + escapeAttr(composer.workflowId) + '">复制</button>',
          '      <button type="button" class="btn danger" data-instance-remove="' + escapeAttr(composer.workflowId) + '">移除</button>',
          '    </div>',
          '  </div>',
          expanded
            ? '  <div class="instance-detail-shell">' +
                '    <div class="instance-editor-head">' +
                '      <div class="instance-editor-copy">' +
                '        <div class="instance-editor-title">' + detailTitle + '</div>' +
              '        <p class="instance-editor-help">' + detailHelp + '</p>' +
                '      </div>' +
                '      <div class="summary-badges">' +
                '        <span class="pill ' + (enabled ? 'ok' : 'warn') + '">' + (enabled ? '已启用' : '未启用') + '</span>' +
                '        <span class="pill">' + (editing ? '可修改' : '只读') + '</span>' +
                '        <span class="pill">角色 ' + composer.items.length + '</span>' +
                '      </div>' +
                '    </div>' +
                '    <div class="workflow-meta" id="workflowMeta"></div>' +
                '    <div class="role-stack" id="rolesContainer"></div>' +
                '  </div>'
            : '',
          '</section>'
        ].join('');
      }).join('');

      container.querySelectorAll('[data-instance-edit]').forEach(function(button) {
        button.addEventListener('click', function() {
          const workflowId = button.getAttribute('data-instance-edit');
          if (!workflowId) {
            return;
          }

          const enteringEdit = draft.editingComposerId !== workflowId;
          draft.selectedComposerId = workflowId;
          draft.expandedComposerId = workflowId;
          draft.editingComposerId = enteringEdit ? workflowId : '';
          if (!enteringEdit) {
            draft.modelPickerRoleId = '';
          }
          renderComposerDetailPanelsWithSummary();
        });
      });

      container.querySelectorAll('[data-instance-detail]').forEach(function(button) {
        button.addEventListener('click', function() {
          const workflowId = button.getAttribute('data-instance-detail');
          if (!workflowId) {
            return;
          }

          const willCollapse = draft.expandedComposerId === workflowId;
          draft.selectedComposerId = workflowId;
          draft.expandedComposerId = willCollapse ? '' : workflowId;
          draft.editingComposerId = '';
          draft.modelPickerRoleId = '';
          renderComposerDetailPanelsWithSummary();
        });
      });

      container.querySelectorAll('[data-instance-toggle]').forEach(function(input) {
        input.addEventListener('change', function() {
          const workflowId = input.getAttribute('data-instance-toggle');
          const composer = getComposerById(workflowId);
          if (!composer) {
            return;
          }

          if (input.checked) {
            draft.composers.forEach(function(item) {
              const matched = item.workflowId === composer.workflowId;
              item.enabled = matched;
              item.setAsDefault = matched;
            });
            draft.selectedComposerId = composer.workflowId;
            draft.expandedComposerId = composer.workflowId;
            draft.editingComposerId = '';
            draft.modelPickerRoleId = '';
            showClientNote('已切换当前启用实例，保存成功后该实例会作为唯一生效入口。');
          } else {
            input.checked = true;
            composer.enabled = true;
            composer.setAsDefault = true;
            showClientNote('至少保留一个启用中的编排实例。');
          }

          renderComposerDetailPanelsWithSummary();
        });
      });

      container.querySelectorAll('[data-instance-duplicate]').forEach(function(button) {
        button.addEventListener('click', function() {
          duplicateComposerInstance(button.getAttribute('data-instance-duplicate'));
        });
      });

      container.querySelectorAll('[data-instance-remove]').forEach(function(button) {
        button.addEventListener('click', function() {
          removeComposerInstance(button.getAttribute('data-instance-remove'));
        });
      });
    }

    function renderWorkflowMeta() {
      const composer = getExpandedComposer();
      const meta = document.getElementById('workflowMeta');
      if (!meta) {
        return;
      }
      if (!composer) {
        meta.innerHTML = '<div class="empty">当前没有可查看的编排实例。</div>';
        return;
      }

      if (draft.editingComposerId !== composer.workflowId) {
        meta.innerHTML = [
          '<div class="field">',
          '  <label>实例名称</label>',
          '  <div class="mode-callout">',
          '    <strong>' + escapeHtml(composer.name || '未命名实例') + '</strong>',
          '    <small>当前为阅读模式。点击右侧“编辑”后，才可以修改实例名称和角色编排内容。</small>',
          '  </div>',
          '</div>',
          '<div class="field">',
          '  <label>当前入口</label>',
          '  <div class="mode-callout">',
          '    <strong>' + (composer.enabled !== false ? '当前启用实例' : '备用实例') + '</strong>',
          '    <small>' + (composer.enabled !== false ? '保存成功后，该实例会作为唯一生效的角色编排入口。' : '当前实例仅保留配置，不参与实际生效链路。') + '</small>',
          '  </div>',
          '</div>',
          '<div class="field full">',
          '  <label>实例说明</label>',
          '  <div class="mode-callout">',
          '    <strong>' + (composer.setAsDefault ? '默认入口' : '非默认入口') + '</strong>',
          '    <small>' + escapeHtml(composer.description || '当前没有填写实例说明。') + '</small>',
          '  </div>',
          '</div>'
        ].join('');
        return;
      }

      meta.innerHTML = [
        '<div class="field">',
        '  <label>实例名称</label>',
        '  <input class="input" id="workflowNameInput" value="' + escapeAttr(composer.name) + '" />',
        '</div>',
        '<div class="field">',
        '  <label>当前入口</label>',
        '  <div class="switch-row">',
        '    <div>',
        '      <strong>' + (composer.enabled !== false ? '当前启用实例保存后会作为默认入口' : '备用实例不会作为默认入口') + '</strong>',
        '      <small>' + (composer.enabled !== false ? '系统会把唯一启用的编排实例作为实际生效入口，避免链路读取到其他分组。' : '如需让该实例参与实际链路，请先在卡片右侧勾选“启用”，再保存配置。') + '</small>',
        '    </div>',
        '    <input type="checkbox" id="workflowDefaultCheckbox" ' + (composer.enabled !== false ? 'checked' : '') + ' disabled />',
        '  </div>',
        '</div>',
        '<div class="field full">',
        '  <label>实例说明</label>',
        '  <textarea class="textarea" id="workflowDescriptionInput">' + escapeHtml(composer.description) + '</textarea>',
        '</div>'
      ].join('');

      document.getElementById('workflowNameInput').addEventListener('input', function(event) {
        composer.name = event.target.value;
        renderSummary();
      });
      document.getElementById('workflowNameInput').addEventListener('change', function() {
        renderComposerDetailPanelsWithSummary();
      });
      document.getElementById('workflowDescriptionInput').addEventListener('input', function(event) {
        composer.description = event.target.value;
      });
      document.getElementById('workflowDescriptionInput').addEventListener('change', function() {
        renderComposerDetailPanels();
      });
    }

    function renderRoles() {
      const composer = getExpandedComposer();
      const container = document.getElementById('rolesContainer');
      if (!container) {
        return;
      }
      if (!composer || !composer.items.length) {
        container.innerHTML = '<div class="empty">当前编排没有角色，请至少新增一个角色。</div>';
        return;
      }

      if (draft.editingComposerId !== composer.workflowId) {
        container.innerHTML = '<div class="role-read-list">' + composer.items.map(function(item, index) {
          const role = getRoleById(item.roleId);
          if (!role) {
            return '';
          }

          const provider = getProviderById(role.providerConnectionId) || draft.config.providers[0];
          const providerId = provider ? provider.id : role.providerConnectionId;
          const reviewTargets = Array.isArray(role.reviewTargets)
            ? role.reviewTargets.map(function(targetId) {
                const targetRole = getRoleById(targetId);
                return targetRole ? targetRole.name : '';
              }).filter(Boolean)
            : [];

          return [
            '<section class="role-read-card">',
            '  <div class="role-read-head">',
            '    <div class="role-summary-main">',
            '      <div class="role-headline">',
            '        <span class="pill">' + (item.parallel ? '并行' : '串行') + '</span>',
            '        <span class="role-name">' + escapeHtml(role.name || ('角色 ' + (index + 1))) + '</span>',
            '        <span class="setting-inline-help">第 ' + (index + 1) + ' 位 · ' + escapeHtml(getProviderLabel(providerId)) + '</span>',
            '      </div>',
            '      <div class="role-caption">',
            '        <span class="summary-metric"><strong>说明</strong>' + escapeHtml(summarizeText(role.description, '未填写职责说明', 42)) + '</span>',
            '        <span class="summary-metric"><strong>模型</strong>' + escapeHtml(role.modelId || '未绑定') + '</span>',
            '        <span class="summary-metric"><strong>温度</strong>' + escapeHtml(String(role.temperature ?? 0.2)) + '</span>',
            '        <span class="summary-metric"><strong>审查</strong>' + escapeHtml(reviewTargets.length ? reviewTargets.join('、') : '无') + '</span>',
            '      </div>',
            '    </div>',
            '    <div class="summary-badges">',
            '      <span class="pill ' + (role.enabled ? 'ok' : 'warn') + '">' + (role.enabled ? '启用' : '停用') + '</span>',
            '    </div>',
            '  </div>',
            '  <div class="mode-callout">',
            '    <strong>角色提示词摘要</strong>',
            '    <small>' + escapeHtml(summarizeText(role.promptTemplate, '未填写角色提示词。', 120)) + '</small>',
            '  </div>',
            '</section>'
          ].join('');
        }).join('') + '</div>';
        return;
      }

      container.innerHTML = composer.items.map(function(item, index) {
        const role = getRoleById(item.roleId);
        const provider = getProviderById(role.providerConnectionId) || draft.config.providers[0];
        const providerId = provider ? provider.id : role.providerConnectionId;
        const roleOpen = Boolean(draft.roleOpenState[role.id]);
        const reviewTargets = Array.isArray(role.reviewTargets) ? role.reviewTargets : [];
        const targetOptions = composer.items
          .map(function(candidate) { return getRoleById(candidate.roleId); })
          .filter(function(candidate) { return candidate && candidate.id !== role.id; });

        return [
          '<details class="role-card" data-role-id="' + escapeAttr(role.id) + '" data-role-index="' + index + '" ' + (roleOpen ? 'open' : '') + '>',
          '  <summary class="role-summary">',
          '    <div class="role-summary-main">',
          '      <div class="role-headline">',
          '        <span class="drag-handle" draggable="true" data-role-drag="' + index + '">拖拽</span>',
          '        <span class="role-name">' + escapeHtml(role.name || ('角色 ' + (index + 1))) + '</span>',
          '        <span class="setting-inline-help">第 ' + (index + 1) + ' 位 · ' + escapeHtml(getProviderLabel(providerId)) + '</span>',
          '      </div>',
          '      <div class="role-caption">',
          '        <span class="summary-metric"><strong>说明</strong>' + escapeHtml(summarizeText(role.description, '未填写职责说明', 42)) + '</span>',
          '        <span class="summary-metric"><strong>模型</strong>' + escapeHtml(role.modelId || '未绑定') + '</span>',
          '        <span class="summary-metric"><strong>温度</strong>' + escapeHtml(String(role.temperature ?? 0.2)) + '</span>',
          '        <span class="summary-metric"><strong>审查</strong>' + escapeHtml(reviewTargets.length ? (reviewTargets.length + ' 项') : '无') + '</span>',
          '      </div>',
          '    </div>',
          '    <div class="summary-side">',
          '      <div class="summary-badges">',
          '        <span class="pill ' + (role.enabled ? 'ok' : 'warn') + '">' + (role.enabled ? '启用' : '停用') + '</span>',
          '        <span class="pill">' + (item.parallel ? '并行' : '串行') + '</span>',
          '      </div>',
          '      <span class="summary-hint">' + (roleOpen ? '收起编辑' : '展开编辑') + '</span>',
          '      <button type="button" class="btn danger" data-role-remove="' + index + '">移除</button>',
          '    </div>',
          '  </summary>',
          '  <div class="role-form">',
          '    <div class="field">',
          '      <label>角色名称</label>',
          '      <input class="input" data-role-index="' + index + '" data-role-field="name" value="' + escapeAttr(role.name || '') + '" />',
          '    </div>',
          '    <div class="field">',
          '      <label>角色说明</label>',
          '      <input class="input" data-role-index="' + index + '" data-role-field="description" value="' + escapeAttr(role.description || '') + '" placeholder="说明当前角色负责的工作内容" />',
          '    </div>',
          '    <div class="field">',
          '      <label>使用的 AI 配置</label>',
          '      <select class="select" data-role-index="' + index + '" data-role-field="providerConnectionId">',
                   buildOptions(draft.config.providers.map(function(providerItem) {
                     return {
                       value: providerItem.id,
                       label: providerItem.name
                     };
                   }), providerId),
          '      </select>',
          '    </div>',
          '    <div class="field">',
          '      <label>模型 ID</label>',
          '      <div class="model-combobox ' + (draft.modelPickerRoleId === role.id ? 'open' : '') + '" data-model-combobox="' + escapeAttr(role.id) + '">',
          '        <div class="model-input-row">',
          '          <input class="input" data-role-index="' + index + '" data-role-field="modelId" data-model-input="' + escapeAttr(role.id) + '" value="' + escapeAttr(role.modelId || '') + '" placeholder="输入关键字可模糊匹配模型，也可手动填写完整 ID" />',
          '          <button type="button" class="btn secondary model-toggle" data-model-toggle="' + escapeAttr(role.id) + '">搜索模型</button>',
          '        </div>',
          '        <div class="model-menu" data-model-menu="' + escapeAttr(role.id) + '">',
                     buildModelMenuOptions(providerId, role.id, role.modelId, role.modelId),
          '        </div>',
          '      </div>',
          '    </div>',
          '    <div class="field">',
          '      <label>温度</label>',
          '      <input class="input" type="number" step="0.1" min="0" max="2" data-role-index="' + index + '" data-role-field="temperature" value="' + escapeAttr(String(role.temperature ?? 0.2)) + '" />',
          '    </div>',
          '    <div class="field">',
          '      <label>最大输出 Token</label>',
          '      <input class="input" type="number" min="1" step="1" data-role-index="' + index + '" data-role-field="maxTokens" value="' + escapeAttr(String(role.maxTokens ?? 4000)) + '" />',
          '    </div>',
          '    <div class="field full">',
          '      <label>角色提示词</label>',
          '      <textarea class="textarea" data-role-index="' + index + '" data-role-field="promptTemplate">' + escapeHtml(role.promptTemplate || '') + '</textarea>',
          '    </div>',
          '    <div class="field full">',
          '      <label>审查目标</label>',
          '      <div class="review-targets">',
                   targetOptions.length
                    ? targetOptions.map(function(option) {
                        const checked = reviewTargets.includes(option.id) ? 'checked' : '';
                        return '<label class="review-option"><input type="checkbox" data-role-review-index="' + index + '" value="' + escapeAttr(option.id) + '" ' + checked + ' />' + escapeHtml(option.name) + '</label>';
                      }).join('')
                    : '<div class="empty">当前没有可供审查的其他角色。新增角色后，这里会自动出现可选目标。</div>',
          '      </div>',
          '    </div>',
          '    <div class="field full">',
          '      <div class="switch-row">',
          '        <div>',
          '          <strong>启用该角色</strong>',
          '          <small>关闭后会保留配置，但不会写入当前可视工作流。</small>',
          '        </div>',
          '        <input type="checkbox" data-role-index="' + index + '" data-role-toggle="enabled" ' + (role.enabled ? 'checked' : '') + ' />',
          '      </div>',
          '    </div>',
          '    <div class="field full">',
          '      <div class="switch-row">',
          '        <div>',
          '          <strong>与上一角色并行</strong>',
          '          <small>' + (index === 0 ? '首个角色不能并行。' : '勾选后会与上一角色同层执行，并自动生成并行开始与汇聚节点。') + '</small>',
          '        </div>',
          '        <input type="checkbox" data-role-index="' + index + '" data-role-toggle="parallel" ' + (item.parallel ? 'checked' : '') + ' ' + (index === 0 ? 'disabled' : '') + ' />',
          '      </div>',
          '    </div>',
          '    <div class="field full">',
          '      <div class="switch-row">',
          '        <div>',
          '          <strong>保存当前角色</strong>',
          '          <small>该按钮会复用整份配置保存链路，并把当前角色的模型切换结果一并持久化。</small>',
          '        </div>',
          '        <button type="button" class="btn secondary" data-role-save="' + escapeAttr(role.id) + '" ' + (isSaving ? 'disabled' : '') + '>保存当前角色</button>',
          '      </div>',
          '    </div>',
          '  </div>',
          '</details>'
        ].join('');
      }).join('');

      container.querySelectorAll('details.role-card').forEach(function(detailsEl) {
        detailsEl.addEventListener('toggle', function() {
          const roleId = detailsEl.getAttribute('data-role-id');
          if (!roleId) {
            return;
          }
          draft.roleOpenState[roleId] = detailsEl.open;
        });
      });

      container.querySelectorAll('[data-role-remove]').forEach(function(button) {
        button.addEventListener('click', function() {
          removeRole(Number(button.getAttribute('data-role-remove')));
        });
      });

      container.querySelectorAll('[data-role-index][data-role-field]').forEach(function(input) {
        const field = input.getAttribute('data-role-field');
        const eventName = input.tagName === 'SELECT' ? 'change' : 'input';
        input.addEventListener(eventName, function() {
          const roleIndex = Number(input.getAttribute('data-role-index'));
          const role = getRoleById(composer.items[roleIndex].roleId);
          if (!role || !field) {
            return;
          }

          if (field === 'temperature') {
            role.temperature = Number(input.value || 0.2);
          } else if (field === 'maxTokens') {
            role.maxTokens = Number(input.value || 4000);
          } else {
            role[field] = input.value;
          }

          if (field === 'providerConnectionId') {
            role.modelId = '';
            draft.modelPickerRoleId = role.id;
            draft.modelGroupOpenState[buildModelGroupStateKey(role.id, role.providerConnectionId)] = true;
            showClientNote('AI 配置已切换，请重新选择模型后再保存当前角色。');
            renderRoles();
            return;
          }

          if (field === 'modelId') {
            draft.modelPickerRoleId = role.id;
            syncModelMenuVisibility();
            renderModelMenuForRole(role.id, input.value);
            return;
          }

          if (field === 'name') {
            return;
          }
        });
      });

      container.querySelectorAll('[data-role-field="name"]').forEach(function(input) {
        input.addEventListener('change', function() {
          renderComposerDetailPanelsWithSummary();
        });
      });

      container.querySelectorAll('[data-role-toggle]').forEach(function(input) {
        input.addEventListener('change', function() {
          const roleIndex = Number(input.getAttribute('data-role-index'));
          const toggleField = input.getAttribute('data-role-toggle');
          const role = getRoleById(composer.items[roleIndex].roleId);
          if (!role) {
            return;
          }

          if (toggleField === 'enabled') {
            role.enabled = Boolean(input.checked);
          }

          if (toggleField === 'parallel') {
            composer.items[roleIndex].parallel = Boolean(input.checked) && roleIndex > 0;
          }
          renderComposerDetailPanelsWithSummary();
        });
      });

      container.querySelectorAll('[data-role-review-index]').forEach(function(input) {
        input.addEventListener('change', function() {
          const roleIndex = Number(input.getAttribute('data-role-review-index'));
          const role = getRoleById(composer.items[roleIndex].roleId);
          if (!role) {
            return;
          }

          const checkedTargets = Array.from(container.querySelectorAll('[data-role-review-index="' + roleIndex + '"]:checked')).map(function(item) {
            return item.value;
          });
          role.reviewTargets = checkedTargets;
          renderRoles();
        });
      });

      container.querySelectorAll('[data-role-save]').forEach(function(button) {
        button.addEventListener('click', function(event) {
          event.preventDefault();
          event.stopPropagation();
          if (isSaving) {
            return;
          }

          const roleId = button.getAttribute('data-role-save');
          if (roleId) {
            draft.roleOpenState[roleId] = true;
          }

          saveConfig();
        });
      });

      container.querySelectorAll('[data-model-toggle]').forEach(function(button) {
        button.addEventListener('click', function(event) {
          event.preventDefault();
          event.stopPropagation();
          const roleId = button.getAttribute('data-model-toggle');
          draft.modelPickerRoleId = draft.modelPickerRoleId === roleId ? '' : roleId;
          syncModelMenuVisibility();
          if (draft.modelPickerRoleId) {
            renderModelMenuForRole(draft.modelPickerRoleId);
          }
        });
      });

      container.querySelectorAll('[data-model-input]').forEach(function(input) {
        input.addEventListener('focus', function() {
          draft.modelPickerRoleId = input.getAttribute('data-model-input');
          syncModelMenuVisibility();
          renderModelMenuForRole(draft.modelPickerRoleId, input.value);
        });
        input.addEventListener('click', function(event) {
          event.stopPropagation();
          draft.modelPickerRoleId = input.getAttribute('data-model-input');
          syncModelMenuVisibility();
          renderModelMenuForRole(draft.modelPickerRoleId, input.value);
        });
      });

      bindModelOptionButtons(container);
      bindModelGroupToggles(container);

      container.querySelectorAll('[data-role-remove]').forEach(function(button) {
        button.addEventListener('click', function(event) {
          event.preventDefault();
          event.stopPropagation();
        });
      });

      container.querySelectorAll('.drag-handle').forEach(function(handle) {
        handle.addEventListener('click', function(event) {
          event.preventDefault();
          event.stopPropagation();
        });
        handle.addEventListener('dragstart', handleRoleDragStart);
        handle.addEventListener('dragend', handleRoleDragEnd);
      });

      container.querySelectorAll('.role-card').forEach(function(card) {
        card.addEventListener('dragover', handleRoleDragOver);
        card.addEventListener('drop', handleRoleDrop);
      });
    }

    function renderStrategy() {
      const defaultComposer = draft.composers.find(function(item) {
        return item.setAsDefault;
      });
      const executionHelp = getExecutionModeHelp(draft.config.settings.executionMode);
      const strategyGrid = document.getElementById('strategyGrid');
      strategyGrid.innerHTML = [
        '<div class="field full">',
        '  <div class="mode-callout">',
        '    <strong>' + escapeHtml(executionHelp.title) + '</strong>',
        '    <small>' + escapeHtml(executionHelp.detail) + '</small>',
        '  </div>',
        '</div>',
        '<div class="field">',
        '  <label>默认执行模式</label>',
        '  <select class="select" id="executionModeSelect">',
             buildOptions(executionModes, draft.config.settings.executionMode),
        '  </select>',
        '</div>',
        '<div class="field">',
        '  <label>当前默认实例</label>',
        '  <div class="mode-callout">',
        '    <strong>' + escapeHtml(defaultComposer ? defaultComposer.name : '未指定默认实例') + '</strong>',
        '    <small>' + escapeHtml(defaultComposer ? '未指定工作流时，会优先使用这个实例。' : '如果没有默认实例，保存时会回退到首个启用的可用工作流。') + '</small>',
        '  </div>',
        '</div>',
        '<div class="field full">',
        '  <div class="switch-row">',
        '    <div>',
        '      <strong>写文件前需要人工确认</strong>',
        '      <small>适合控制补丁落地风险，开启后写入类工具需要显式确认。</small>',
        '    </div>',
        '    <input type="checkbox" id="writeApprovalCheckbox" ' + (draft.config.settings.requireApprovalBeforeWrite ? 'checked' : '') + ' />',
        '  </div>',
        '</div>',
        '<div class="field full">',
        '  <div class="switch-row">',
        '    <div>',
        '      <strong>执行命令前需要人工确认</strong>',
        '      <small>开启后，命令节点会进入等待态，主面板可以直接继续执行或追加人工说明。</small>',
        '    </div>',
        '    <input type="checkbox" id="commandApprovalCheckbox" ' + (draft.config.settings.requireApprovalBeforeRunCommand ? 'checked' : '') + ' />',
        '  </div>',
        '</div>'
      ].join('');

      document.getElementById('executionModeSelect').addEventListener('change', function(event) {
        draft.config.settings.executionMode = event.target.value;
        renderSummary();
        renderStrategy();
      });
      document.getElementById('writeApprovalCheckbox').addEventListener('change', function(event) {
        draft.config.settings.requireApprovalBeforeWrite = Boolean(event.target.checked);
        renderStrategy();
      });
      document.getElementById('commandApprovalCheckbox').addEventListener('change', function(event) {
        draft.config.settings.requireApprovalBeforeRunCommand = Boolean(event.target.checked);
        renderStrategy();
      });
    }

    function addProvider() {
      const vendorType = 'openrouter';
      const preset = vendorPresets[vendorType];
      const id = uniqueId(vendorType + '-provider');
      draft.config.providers.push({
        id: id,
        name: preset.defaultName,
        vendorType: vendorType,
        baseUrl: preset.baseUrl,
        authScheme: preset.authScheme,
        secretRef: 'provider:' + id,
        discoveryStrategy: preset.discoveryStrategy,
        enabled: true
      });
      draft.config.modelCatalog[id] = [];
      draft.providerOpenState[id] = true;
      renderSummary();
      renderProviders();
      renderRoles();
    }

    function removeProvider(index) {
      if (draft.config.providers.length <= 1) {
        showClientNote('至少保留一个 AI 配置。');
        return;
      }

      const removed = draft.config.providers.splice(index, 1)[0];
      delete draft.config.modelCatalog[removed.id];
      delete draft.providerOpenState[removed.id];
      draft.secretUpdates[removed.id] = '__DELETE__';
      const fallbackProviderId = draft.config.providers[0] ? draft.config.providers[0].id : '';

      draft.config.roles.forEach(function(role) {
        if (role.providerConnectionId === removed.id) {
          role.providerConnectionId = fallbackProviderId;
          role.modelId = '';
        }
      });

      renderSummary();
      renderProviders();
      renderRoles();
    }

    function addComposerInstance() {
      const providerId = draft.config.providers[0] ? draft.config.providers[0].id : '';
      const workflowId = uniqueId(COMPOSER_WORKFLOW_PREFIX);
      const roleId = uniqueId('role');
      const currentComposer = getCurrentComposer();

      draft.config.roles.push({
        id: roleId,
        name: '新角色',
        description: '补充该角色在工作流中的职责。',
        promptTemplate: '请围绕当前目标完成你负责的工作内容。',
        providerConnectionId: providerId,
        modelId: '${DEFAULT_PRESET_MODEL_ID}',
        temperature: 0.2,
        maxTokens: 4000,
        enabled: true
      });

      draft.composers.push({
        workflowId: workflowId,
        sourceWorkflowId: currentComposer ? currentComposer.workflowId : undefined,
        name: buildUniqueComposerName('新编排实例'),
        description: '用于保存一组独立角色、模型和执行顺序的编排实例。',
        enabled: false,
        setAsDefault: false,
        items: [
          {
            roleId: roleId,
            parallel: false
          }
        ]
      });

      draft.selectedComposerId = workflowId;
      draft.expandedComposerId = workflowId;
      draft.editingComposerId = '';
      draft.roleOpenState[roleId] = false;
      draft.modelPickerRoleId = '';
      showClientNote('已新增编排实例。点击右侧“编辑”后，可继续修改名称和角色编排。');
      renderComposerDetailPanelsWithSummary();
    }

    function duplicateComposerInstance(workflowId) {
      const sourceComposer = getComposerById(workflowId);
      if (!sourceComposer) {
        return;
      }

      const roleIdMap = {};
      sourceComposer.items.forEach(function(item) {
        const sourceRole = getRoleById(item.roleId);
        const nextRoleId = uniqueId('role');
        roleIdMap[item.roleId] = nextRoleId;
        draft.config.roles.push({
          ...deepClone(sourceRole),
          id: nextRoleId,
          name: sourceRole.name ? (sourceRole.name + ' 副本') : '角色副本',
          reviewTargets: undefined
        });
      });

      Object.keys(roleIdMap).forEach(function(sourceRoleId) {
        const sourceRole = getRoleById(sourceRoleId);
        const targetRole = getRoleById(roleIdMap[sourceRoleId]);
        targetRole.reviewTargets = Array.isArray(sourceRole.reviewTargets)
          ? sourceRole.reviewTargets.filter(function(targetId) {
              return Boolean(roleIdMap[targetId]);
            }).map(function(targetId) {
              return roleIdMap[targetId];
            })
          : undefined;
      });

      const duplicatedWorkflowId = uniqueId(COMPOSER_WORKFLOW_PREFIX);
      draft.composers.push({
        workflowId: duplicatedWorkflowId,
        sourceWorkflowId: sourceComposer.workflowId,
        name: buildUniqueComposerName(sourceComposer.name ? (sourceComposer.name + ' 副本') : '编排实例副本'),
        description: sourceComposer.description,
        enabled: false,
        setAsDefault: false,
        items: sourceComposer.items.map(function(item) {
          return {
            roleId: roleIdMap[item.roleId],
            parallel: Boolean(item.parallel)
          };
        })
      });

      draft.selectedComposerId = duplicatedWorkflowId;
      draft.expandedComposerId = duplicatedWorkflowId;
      draft.editingComposerId = '';
      draft.modelPickerRoleId = '';
      showClientNote('已复制编排实例。点击右侧“编辑”后，可继续调整副本内容。');
      renderComposerDetailPanelsWithSummary();
    }

    function removeComposerInstance(workflowId) {
      if (draft.composers.length <= 1) {
        showClientNote('至少保留一个编排实例。');
        return;
      }

      const targetIndex = draft.composers.findIndex(function(item) {
        return item.workflowId === workflowId;
      });
      if (targetIndex < 0) {
        return;
      }

      const removedComposer = draft.composers.splice(targetIndex, 1)[0];
      const removedWasSelected = draft.selectedComposerId === workflowId;
      const removedWasExpanded = draft.expandedComposerId === workflowId;
      const removedWasEnabled = removedComposer.enabled !== false;
      const retainedRoleIds = new Set(collectComposerRoleIds(draft.composers));
      collectWorkflowRoleIds(getNonComposerWorkflows()).forEach(function(roleId) {
        retainedRoleIds.add(roleId);
      });

      (removedComposer.items || []).forEach(function(item) {
        delete draft.roleOpenState[item.roleId];
      });

      draft.config.roles = draft.config.roles.filter(function(role) {
        if ((removedComposer.items || []).some(function(item) {
          return item.roleId === role.id;
        })) {
          return retainedRoleIds.has(role.id);
        }
        return true;
      });

      const fallbackComposer = pickComposerFallback(targetIndex);

      if (removedWasEnabled && fallbackComposer && !draft.composers.some(function(item) {
        return item.enabled !== false;
      })) {
        fallbackComposer.enabled = true;
      }

      if (removedWasSelected || !getComposerById(draft.selectedComposerId)) {
        draft.selectedComposerId = fallbackComposer ? fallbackComposer.workflowId : '';
      }

      if (removedWasExpanded || !getComposerById(draft.expandedComposerId)) {
        draft.expandedComposerId = fallbackComposer ? fallbackComposer.workflowId : '';
      }

      if (draft.editingComposerId === workflowId || !getComposerById(draft.editingComposerId)) {
        draft.editingComposerId = '';
      }

      if (removedComposer.setAsDefault || !draft.composers.some(function(item) {
        return item.setAsDefault;
      })) {
        draft.composers.forEach(function(item) {
          item.setAsDefault = false;
        });
        if (fallbackComposer) {
          fallbackComposer.setAsDefault = true;
        }
      }

      draft.modelPickerRoleId = '';

      renderComposerDetailPanelsWithSummary();
    }

    function addRole() {
      const composer = ensureComposerEditing('新增角色');
      if (!composer) {
        return;
      }

      draft.expandedComposerId = composer.workflowId;

      const providerId = draft.config.providers[0] ? draft.config.providers[0].id : '';
      const roleId = uniqueId('role');
      draft.config.roles.push({
        id: roleId,
        name: '新角色',
        description: '补充该角色在工作流中的职责。',
        promptTemplate: '请围绕当前目标完成你负责的工作内容。',
        providerConnectionId: providerId,
        modelId: '${DEFAULT_PRESET_MODEL_ID}',
        temperature: 0.2,
        maxTokens: 4000,
        enabled: true
      });
      composer.items.push({
        roleId: roleId,
        parallel: false
      });
      Object.keys(draft.roleOpenState || {}).forEach(function(existingRoleId) {
        draft.roleOpenState[existingRoleId] = false;
      });
      draft.roleOpenState[roleId] = true;
      renderComposerDetailPanelsWithSummary();
    }

    function removeRole(index) {
      const composer = getEditingComposer();
      if (!composer) {
        showClientNote('请先点击需要修改的实例右侧“编辑”按钮，再调整角色。');
        return;
      }

      if (composer.items.length <= 1) {
        showClientNote('至少保留一个角色，才能形成可执行工作流。');
        return;
      }

      const removedItem = composer.items[index];
      composer.items.splice(index, 1);
      if (removedItem) {
        const editableRoleIds = new Set(composer.items.map(function(item) {
          return item.roleId;
        }));
        const retainedWorkflowRoleIds = new Set(collectComposerRoleIds(draft.composers));
        collectWorkflowRoleIds(getNonComposerWorkflows()).forEach(function(roleId) {
          retainedWorkflowRoleIds.add(roleId);
        });
        delete draft.roleOpenState[removedItem.roleId];
        if (!retainedWorkflowRoleIds.has(removedItem.roleId)) {
          draft.config.roles = draft.config.roles.filter(function(role) {
            return role.id !== removedItem.roleId;
          });
        }
        draft.config.roles.forEach(function(role) {
          if (!editableRoleIds.has(role.id) || !Array.isArray(role.reviewTargets)) {
            return;
          }
          role.reviewTargets = role.reviewTargets.filter(function(targetId) {
            return targetId !== removedItem.roleId && editableRoleIds.has(targetId);
          });
        });
      }
      if (composer.items[0]) {
        composer.items[0].parallel = false;
      }
      renderComposerDetailPanelsWithSummary();
    }

    function handleRoleDragStart(event) {
      dragRoleIndex = Number(this.getAttribute('data-role-drag'));
      const card = this.closest('.role-card');
      if (card) {
        card.classList.add('dragging');
      }
      event.dataTransfer.effectAllowed = 'move';
    }

    function handleRoleDragOver(event) {
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      clearRoleDropTargets();
      if (Number(this.getAttribute('data-role-index')) !== dragRoleIndex) {
        this.classList.add('drop-target');
      }
    }

    function handleRoleDrop(event) {
      event.preventDefault();
      const composer = getEditingComposer();
      if (!composer) {
        return;
      }

      const targetIndex = Number(this.getAttribute('data-role-index'));
      if (!Number.isInteger(dragRoleIndex) || dragRoleIndex === targetIndex) {
        return;
      }

      const moved = composer.items.splice(dragRoleIndex, 1)[0];
      composer.items.splice(targetIndex, 0, moved);
      if (composer.items[0]) {
        composer.items[0].parallel = false;
      }
      clearRoleDropTargets();
      renderComposerDetailPanels();
    }

    function handleRoleDragEnd() {
      dragRoleIndex = null;
      clearRoleDropTargets();
      document.querySelectorAll('.role-card.dragging').forEach(function(item) {
        item.classList.remove('dragging');
      });
    }

    function clearRoleDropTargets() {
      document.querySelectorAll('.role-card.drop-target').forEach(function(item) {
        item.classList.remove('drop-target');
      });
    }

    function setAllRoleCardsOpen(nextOpen) {
      const composer = ensureComposerEditing(nextOpen ? '展开角色' : '收起角色');
      if (!composer) {
        return;
      }

      draft.expandedComposerId = composer.workflowId;

      composer.items.forEach(function(item) {
        draft.roleOpenState[item.roleId] = nextOpen;
      });
      renderComposerDetailPanels();
    }

    function setAllProviderCardsOpen(nextOpen) {
      draft.config.providers.forEach(function(provider) {
        draft.providerOpenState[provider.id] = nextOpen;
      });
      renderProviders();
    }

    function getNonComposerWorkflows() {
      return (draft.config.workflows || []).filter(function(workflow) {
        return !isComposerWorkflow(workflow);
      });
    }

    function getEnabledComposerItems(composer) {
      const targetComposer = composer || getCurrentComposer();
      if (!targetComposer) {
        return [];
      }

      return targetComposer.items.filter(function(item) {
        const role = getRoleById(item.roleId);
        return role.enabled !== false;
      });
    }

    function collectWorkflowRoleIds(workflows) {
      const roleIds = new Set();
      (workflows || []).forEach(function(workflow) {
        (workflow.nodes || []).forEach(function(node) {
          if (['role', 'review', 'fix'].includes(node.type) && node.roleId) {
            roleIds.add(node.roleId);
          }
        });
      });
      return roleIds;
    }

    function saveConfig() {
      try {
        showClientNote('正在校验并保存配置，请稍候...');

        if (!draft.config.providers.length) {
          showClientNote('请先至少新增一个 AI 配置。');
          return;
        }
        if (!draft.composers.length) {
          showClientNote('请至少保留一个编排实例。');
          return;
        }

        const duplicateComposerName = findDuplicateComposerName(draft.composers);
        if (duplicateComposerName) {
          const duplicateComposer = draft.composers.find(function(composer) {
            return normalizeComposerName(composer.name) === duplicateComposerName;
          });
          if (duplicateComposer) {
            draft.selectedComposerId = duplicateComposer.workflowId;
            draft.expandedComposerId = duplicateComposer.workflowId;
            renderSummary();
            renderComposerInstances();
            renderWorkflowMeta();
            renderRoles();
          }
          showClientNote('编排实例名称需要保持唯一，请调整重复名称：' + duplicateComposerName);
          return;
        }

        const enabledComposers = draft.composers.filter(function(composer) {
          return composer.enabled !== false;
        });
        if (enabledComposers.length !== 1) {
          draft.selectedComposerId = enabledComposers[0]
            ? enabledComposers[0].workflowId
            : draft.composers[0].workflowId;
          draft.expandedComposerId = draft.selectedComposerId;
          renderSummary();
          renderComposerInstances();
          renderWorkflowMeta();
          renderRoles();
          showClientNote('请保留且仅保留一个启用中的编排实例。');
          return;
        }

        const invalidComposer = draft.composers.find(function(composer) {
          return composer.enabled !== false && !composer.items.length;
        });
        if (invalidComposer) {
          draft.selectedComposerId = invalidComposer.workflowId;
          draft.expandedComposerId = invalidComposer.workflowId;
          renderComposerInstances();
          renderWorkflowMeta();
          renderRoles();
          showClientNote('启用中的编排实例至少需要保留一个角色。');
          return;
        }

        const emptyEnabledComposer = draft.composers.find(function(composer) {
          return composer.enabled !== false && !getEnabledComposerItems(composer).length;
        });
        if (emptyEnabledComposer) {
          draft.selectedComposerId = emptyEnabledComposer.workflowId;
          draft.expandedComposerId = emptyEnabledComposer.workflowId;
          renderComposerInstances();
          renderWorkflowMeta();
          renderRoles();
          showClientNote('启用中的编排实例至少需要保留一个启用角色。');
          return;
        }

        const generatedWorkflows = draft.composers.map(function(composer) {
          const enabledComposerItems = getEnabledComposerItems(composer);
          const itemsToBuild = composer.enabled === false
            ? composer.items
            : enabledComposerItems;
          return buildWorkflowFromComposer(itemsToBuild, composer);
        });
        const workflows = getNonComposerWorkflows().concat(generatedWorkflows);

        const nextConfig = deepClone(draft.config);
        const retainedRoleIds = collectWorkflowRoleIds(workflows);
        const activeProviderIds = new Set(nextConfig.providers.map(function(provider) {
          return provider.id;
        }));
        const roleOwnerMap = new Map();

        draft.composers.forEach(function(composer) {
          composer.items.forEach(function(item) {
            roleOwnerMap.set(item.roleId, composer.workflowId);
            retainedRoleIds.add(item.roleId);
          });
        });

        nextConfig.workflows = workflows;
        nextConfig.roles = nextConfig.roles
          .filter(function(role) {
            return retainedRoleIds.has(role.id);
          })
          .map(function(role) {
            const ownerWorkflowId = roleOwnerMap.get(role.id);
            if (!ownerWorkflowId) {
              return role;
            }

            const ownerComposer = getComposerById(ownerWorkflowId);
            if (!ownerComposer) {
              return role;
            }

            const composerRoleIds = new Set(ownerComposer.items.map(function(item) {
              return item.roleId;
            }));
            const enabledRoleIds = new Set(getEnabledComposerItems(ownerComposer).map(function(item) {
              return item.roleId;
            }));

            const reviewTargets = Array.isArray(role.reviewTargets)
              ? role.reviewTargets.filter(function(targetId) {
                  if (ownerComposer.enabled === false) {
                    return composerRoleIds.has(targetId);
                  }
                  return role.enabled === false
                    ? composerRoleIds.has(targetId)
                    : enabledRoleIds.has(targetId);
                })
              : undefined;
            return {
              ...role,
              reviewTargets: reviewTargets,
            };
          });
        nextConfig.providers = nextConfig.providers.map(function(provider) {
          return {
            ...provider,
            secretRef: 'provider:' + provider.id
          };
        });
        nextConfig.modelCatalog = Object.fromEntries(Object.entries(nextConfig.modelCatalog || {}).filter(function(entry) {
          return activeProviderIds.has(entry[0]);
        }));
        nextConfig.settings.executionMode = draft.config.settings.executionMode;
        nextConfig.settings.requireApprovalBeforeWrite = draft.config.settings.requireApprovalBeforeWrite;
        nextConfig.settings.requireApprovalBeforeRunCommand = draft.config.settings.requireApprovalBeforeRunCommand;

        const defaultComposer = draft.composers.find(function(composer) {
          return composer.setAsDefault && composer.enabled !== false;
        });
        const enabledWorkflowIds = workflows.filter(function(workflow) {
          return workflow.enabled !== false;
        }).map(function(workflow) {
          return workflow.id;
        });

        if (defaultComposer) {
          nextConfig.settings.defaultWorkflowId = defaultComposer.workflowId;
        } else if (!enabledWorkflowIds.includes(nextConfig.settings.defaultWorkflowId)) {
          nextConfig.settings.defaultWorkflowId = enabledWorkflowIds[0] || (workflows[0] ? workflows[0].id : '');
        }

        setSavingState(true);
        vscode.postMessage({
          command: 'save',
          payload: {
            config: nextConfig,
            secretUpdates: draft.secretUpdates
          }
        });
      } catch (error) {
        setSavingState(false);
        showClientNote('保存前校验时发生异常：' + (error instanceof Error ? error.message : '未知错误。'));
      }
    }

    function buildWorkflowFromComposer(composerItems, composer) {
      const sourceWorkflow = draft.config.workflows.find(function(item) {
        return item.id === composer.sourceWorkflowId;
      }) || draft.config.workflows.find(function(item) {
        return item.id === draft.config.settings.defaultWorkflowId;
      });
      const runtimePolicy = deepClone(sourceWorkflow && sourceWorkflow.runtimePolicy ? sourceWorkflow.runtimePolicy : {
        executionMode: draft.config.settings.executionMode,
        requireApprovalBeforeWrite: draft.config.settings.requireApprovalBeforeWrite,
        requireApprovalBeforeRunCommand: draft.config.settings.requireApprovalBeforeRunCommand,
        commandAllowList: draft.config.settings.commandAllowList || [],
        maxWorkflowIterations: Math.max(8, composerItems.length * 3)
      });

      runtimePolicy.executionMode = draft.config.settings.executionMode;
      runtimePolicy.requireApprovalBeforeWrite = draft.config.settings.requireApprovalBeforeWrite;
      runtimePolicy.requireApprovalBeforeRunCommand = draft.config.settings.requireApprovalBeforeRunCommand;
      runtimePolicy.maxWorkflowIterations = Math.max(
        Number(runtimePolicy.maxWorkflowIterations || 0),
        Math.max(8, composerItems.length * 3)
      );

      const nodes = [
        { id: 'start', type: 'start', name: '开始' }
      ];
      const edges = [];
      let previousExitId = 'start';
      let previousCondition = 'always';
      let lastReplayTargetId = 'start';
      const enabledRoleIds = new Set(composerItems.map(function(item) {
        return item.roleId;
      }));

      buildComposerGroups(composerItems).forEach(function(group, groupIndex) {
        if (group.length === 1) {
          const nodeInfo = buildRoleNode(group[0], groupIndex, 0, composerItems, enabledRoleIds);
          nodes.push(nodeInfo.node);
          edges.push({
            from: previousExitId,
            to: nodeInfo.node.id,
            condition: previousCondition
          });
          if (nodeInfo.node.type === 'review' && lastReplayTargetId && lastReplayTargetId !== 'start') {
            edges.push({
              from: nodeInfo.node.id,
              to: lastReplayTargetId,
              condition: 'issues-found'
            });
          }
          previousExitId = nodeInfo.node.id;
          previousCondition = nodeInfo.forwardCondition;
          lastReplayTargetId = nodeInfo.replayTargetId;
          return;
        }

        const parallelId = 'parallel_' + groupIndex;
        const mergeId = 'merge_' + groupIndex;
        nodes.push({ id: parallelId, type: 'parallel', name: '并行开始' });
        nodes.push({ id: mergeId, type: 'merge', name: '并行汇聚' });
        edges.push({
          from: previousExitId,
          to: parallelId,
          condition: previousCondition
        });

        group.forEach(function(item, itemIndex) {
          const nodeInfo = buildRoleNode(item, groupIndex, itemIndex, composerItems, enabledRoleIds);
          nodes.push(nodeInfo.node);
          edges.push({
            from: parallelId,
            to: nodeInfo.node.id,
            condition: 'always'
          });
          edges.push({
            from: nodeInfo.node.id,
            to: mergeId,
            condition: nodeInfo.forwardCondition
          });
          if (nodeInfo.node.type === 'review' && lastReplayTargetId && lastReplayTargetId !== 'start') {
            edges.push({
              from: nodeInfo.node.id,
              to: lastReplayTargetId,
              condition: 'issues-found'
            });
          }
        });

        previousExitId = mergeId;
        previousCondition = 'success';
        lastReplayTargetId = parallelId;
      });

      nodes.push({ id: 'end', type: 'end', name: '结束' });
      edges.push({
        from: previousExitId,
        to: 'end',
        condition: previousCondition
      });

      return {
        id: composer.workflowId,
        name: composer.name.trim() || '智能体协同编排',
        description: composer.description.trim() || '由配置中心维护的简洁角色编排工作流。',
        origin: 'composer',
        enabled: composer.enabled !== false,
        triggerHints: ['可视编排', '多角色协作', '工作流配置'],
        entryToolDescription: '适用于由配置中心维护的多角色可视编排工作流。',
        nodes: nodes,
        edges: edges,
        runtimePolicy: runtimePolicy
      };
    }

    function buildComposerGroups(items) {
      const groups = [];
      let current = [];
      items.forEach(function(item, index) {
        if (index === 0 || !item.parallel) {
          if (current.length) {
            groups.push(current);
          }
          current = [item];
        } else {
          current.push(item);
        }
      });
      if (current.length) {
        groups.push(current);
      }
      return groups;
    }

    function buildRoleNode(item, groupIndex, itemIndex, composerItems, enabledRoleIds) {
      const role = getRoleById(item.roleId);
      const effectiveReviewTargets = Array.isArray(role.reviewTargets)
        ? role.reviewTargets.filter(function(targetId) {
            return enabledRoleIds.has(targetId);
          })
        : [];
      const isReview = effectiveReviewTargets.length > 0;
      const nodeId = 'node_' + groupIndex + '_' + itemIndex + '_' + sanitizeId(role.id);
      return {
        node: {
          id: nodeId,
          type: isReview ? 'review' : 'role',
          name: role.name || '未命名角色',
          roleId: role.id,
          outputArtifactType: isReview ? 'review-report' : 'role-output'
        },
        forwardCondition: isReview ? 'approved' : 'success',
        replayTargetId: isReview ? findReplayTargetId(role.id, composerItems, enabledRoleIds) : nodeId
      };
    }

    function findReplayTargetId(roleId, composerItems, enabledRoleIds) {
      const currentIndex = composerItems.findIndex(function(item) {
        return item.roleId === roleId;
      });
      for (let index = currentIndex - 1; index >= 0; index -= 1) {
        const targetRole = getRoleById(composerItems[index].roleId);
        const hasEnabledReviewTargets = Array.isArray(targetRole.reviewTargets)
          && targetRole.reviewTargets.some(function(targetId) {
            return enabledRoleIds.has(targetId);
          });
        if (!hasEnabledReviewTargets) {
          return 'node_' + buildReplayNodePrefix(index, composerItems);
        }
      }
      return 'start';
    }

    function buildReplayNodePrefix(itemIndex, composerItems) {
      let groupIndex = 0;
      let itemOffset = 0;
      let cursor = 0;
      buildComposerGroups(composerItems).some(function(group) {
        if (itemIndex < cursor + group.length) {
          itemOffset = itemIndex - cursor;
          return true;
        }
        cursor += group.length;
        groupIndex += 1;
        return false;
      });

      const role = getRoleById(composerItems[itemIndex].roleId);
      return groupIndex + '_' + itemOffset + '_' + sanitizeId(role.id);
    }

    function getRoleById(roleId) {
      let role = draft.config.roles.find(function(item) {
        return item.id === roleId;
      });
      if (!role) {
        role = {
          id: roleId,
          name: '未命名角色',
          description: '',
          promptTemplate: '',
          providerConnectionId: draft.config.providers[0] ? draft.config.providers[0].id : '',
          modelId: '${DEFAULT_PRESET_MODEL_ID}',
          temperature: 0.2,
          maxTokens: 4000,
          enabled: true
        };
        draft.config.roles.push(role);
      }
      return role;
    }

    function getProviderById(providerId) {
      return draft.config.providers.find(function(item) {
        return item.id === providerId;
      });
    }

    function getProviderLabel(providerId) {
      const provider = getProviderById(providerId);
      return provider ? provider.name : providerId || '未配置 AI 配置';
    }

    function getProviderVendorLabel(providerId) {
      const provider = getProviderById(providerId);
      if (!provider) {
        return '未配置供应商';
      }

      return vendorPresets[provider.vendorType]
        ? vendorPresets[provider.vendorType].label
        : (provider.vendorType || '未配置供应商');
    }

    function summarizeText(value, fallbackText, maxLength) {
      const text = String(value || '').trim();
      if (!text) {
        return fallbackText;
      }
      if (text.length <= maxLength) {
        return text;
      }
      return text.slice(0, maxLength) + '...';
    }

    function summarizeBaseUrl(baseUrl) {
      if (!baseUrl) {
        return '未设置';
      }

      try {
        const parsed = new URL(baseUrl);
        const path = parsed.pathname && parsed.pathname !== '/' ? parsed.pathname : '';
        return parsed.host + path;
      } catch {
        return baseUrl;
      }
    }

    function normalizeModelSearchText(value) {
      return String(value || '').trim().toLowerCase();
    }

    function compactModelSearchText(value) {
      return normalizeModelSearchText(value).replace(/[\s_./:-]+/g, '');
    }

    function isSubsequenceMatch(sourceText, queryText) {
      if (!queryText) {
        return true;
      }

      let queryIndex = 0;
      for (let sourceIndex = 0; sourceIndex < sourceText.length; sourceIndex += 1) {
        if (sourceText[sourceIndex] === queryText[queryIndex]) {
          queryIndex += 1;
          if (queryIndex >= queryText.length) {
            return true;
          }
        }
      }

      return false;
    }

    function getModelMatchScore(model, queryText) {
      if (!queryText) {
        return 1;
      }

      const modelIdText = normalizeModelSearchText(model.id);
      const displayNameText = normalizeModelSearchText(model.displayName || '');
      const combinedText = [modelIdText, displayNameText].filter(Boolean).join(' ');
      const compactQueryText = compactModelSearchText(queryText);
      const compactModelIdText = compactModelSearchText(model.id);
      const compactDisplayNameText = compactModelSearchText(model.displayName || '');
      const compactCombinedText = [compactModelIdText, compactDisplayNameText].filter(Boolean).join('');

      if (modelIdText === queryText) {
        return 900;
      }
      if (displayNameText && displayNameText === queryText) {
        return 860;
      }
      if (modelIdText.startsWith(queryText)) {
        return 760;
      }
      if (displayNameText && displayNameText.startsWith(queryText)) {
        return 720;
      }
      if (modelIdText.includes(queryText)) {
        return 620;
      }
      if (displayNameText && displayNameText.includes(queryText)) {
        return 600;
      }
      if (combinedText.includes(queryText)) {
        return 560;
      }
      if (compactModelIdText.startsWith(compactQueryText)) {
        return 520;
      }
      if (compactDisplayNameText && compactDisplayNameText.startsWith(compactQueryText)) {
        return 500;
      }
      if (compactCombinedText.includes(compactQueryText)) {
        return 460;
      }
      if (isSubsequenceMatch(compactModelIdText, compactQueryText)) {
        return 360;
      }
      if (compactDisplayNameText && isSubsequenceMatch(compactDisplayNameText, compactQueryText)) {
        return 340;
      }
      if (isSubsequenceMatch(compactCombinedText, compactQueryText)) {
        return 300;
      }

      return -1;
    }

    function filterModelOptions(models, searchText) {
      const queryText = normalizeModelSearchText(searchText);
      if (!queryText) {
        return models;
      }

      return models
        .map(function(model, index) {
          return {
            model: model,
            index: index,
            score: getModelMatchScore(model, queryText)
          };
        })
        .filter(function(item) {
          return item.score >= 0;
        })
        .sort(function(left, right) {
          if (right.score !== left.score) {
            return right.score - left.score;
          }
          return left.index - right.index;
        })
        .map(function(item) {
          return item.model;
        });
    }

    function buildModelGroupStateKey(roleId, providerId) {
      return String(roleId || '') + '::' + String(providerId || '');
    }

    function isModelGroupOpen(roleId, providerId, currentProviderId, searchText) {
      if (String(searchText || '').trim()) {
        return true;
      }

      const stateKey = buildModelGroupStateKey(roleId, providerId);
      if (Object.prototype.hasOwnProperty.call(draft.modelGroupOpenState, stateKey)) {
        return Boolean(draft.modelGroupOpenState[stateKey]);
      }

      return providerId === currentProviderId;
    }

    function buildModelGroupMarkup(provider, roleId, currentProviderId, selectedModelId, searchText) {
      const providerId = provider.id;
      const models = draft.config.modelCatalog[providerId] || [];
      const filteredModels = filterModelOptions(models, searchText);
      const hasSearch = Boolean(String(searchText || '').trim());

      if (hasSearch && !filteredModels.length) {
        return '';
      }

      const open = isModelGroupOpen(roleId, providerId, currentProviderId, searchText);
      const optionMarkup = filteredModels.length
        ? filteredModels.map(function(model) {
            const displayName = model.displayName && model.displayName !== model.id
              ? model.displayName
              : '';
            return [
              '<button type="button" class="model-option ' + (model.id === selectedModelId ? 'active' : '') + '" data-model-option="' + escapeAttr(model.id) + '" data-model-role-id="' + escapeAttr(roleId) + '" data-model-provider-id="' + escapeAttr(providerId) + '">',
              '  <span>' + escapeHtml(model.id) + '</span>',
              displayName ? '  <small>' + escapeHtml(displayName) + '</small>' : '',
              '</button>'
            ].join('');
          }).join('')
        : '<div class="empty">当前 AI 配置还没有模型目录，请先保存访问密钥并刷新模型目录。</div>';

      return [
        '<details class="model-group" data-model-group-role-id="' + escapeAttr(roleId) + '" data-model-group-provider-id="' + escapeAttr(providerId) + '" ' + (open ? 'open' : '') + '>',
        '  <summary class="model-group-summary">',
        '    <div class="model-group-copy">',
        '      <span class="model-group-title">' + escapeHtml(getProviderLabel(providerId)) + '</span>',
        '      <small>' + escapeHtml(getProviderVendorLabel(providerId)) + '</small>',
        '    </div>',
        '    <div class="model-group-side">',
        providerId === currentProviderId ? '      <span class="pill ok">当前配置</span>' : '      <span class="pill">可切换</span>',
        '      <small>' + filteredModels.length + ' 个结果</small>',
        '    </div>',
        '  </summary>',
        '  <div class="model-group-body">',
             optionMarkup,
        '  </div>',
        '</details>'
      ].join('');
    }

    function buildModelMenuOptions(providerId, roleId, selectedModelId, searchText) {
      const groupMarkup = (draft.config.providers || []).map(function(provider) {
        return buildModelGroupMarkup(provider, roleId, providerId, selectedModelId, searchText);
      }).filter(Boolean).join('');

      if (groupMarkup) {
        return groupMarkup;
      }

      const hasSearch = Boolean(String(searchText || '').trim());
      if (hasSearch) {
        return '<div class="empty">没有找到与“' + escapeHtml(String(searchText || '').trim()) + '”匹配的模型，可继续手动输入完整模型 ID。</div>';
      }

      return '<div class="empty">当前还没有可选模型，请先保存访问密钥并刷新模型目录。</div>';
    }

    function getModelMenuElement(roleId) {
      return Array.from(document.querySelectorAll('[data-model-menu]')).find(function(element) {
        return element.getAttribute('data-model-menu') === roleId;
      });
    }

    function bindModelOptionButtons(scope) {
      if (!scope) {
        return;
      }

      scope.querySelectorAll('[data-model-option]').forEach(function(button) {
        button.addEventListener('click', function(event) {
          event.preventDefault();
          event.stopPropagation();
          const roleId = button.getAttribute('data-model-role-id');
          const providerId = button.getAttribute('data-model-provider-id');
          const role = getRoleById(roleId);
          if (!role) {
            return;
          }
          if (providerId) {
            role.providerConnectionId = providerId;
          }
          role.modelId = button.getAttribute('data-model-option') || '';
          draft.modelPickerRoleId = '';
          showClientNote('模型已更新到编辑草稿，请点击“保存当前角色”或“保存配置”完成持久化。');
          renderRoles();
        });
      });
    }

    function bindModelGroupToggles(scope) {
      if (!scope) {
        return;
      }

      scope.querySelectorAll('.model-group').forEach(function(detailsEl) {
        detailsEl.addEventListener('toggle', function() {
          const roleId = detailsEl.getAttribute('data-model-group-role-id');
          const providerId = detailsEl.getAttribute('data-model-group-provider-id');
          if (!roleId || !providerId) {
            return;
          }
          draft.modelGroupOpenState[buildModelGroupStateKey(roleId, providerId)] = detailsEl.open;
        });
      });
    }

    function renderModelMenuForRole(roleId, searchText) {
      if (!roleId) {
        return;
      }

      const role = getRoleById(roleId);
      const menu = getModelMenuElement(roleId);
      if (!role || !menu) {
        return;
      }

      const provider = getProviderById(role.providerConnectionId) || draft.config.providers[0];
      const providerId = provider ? provider.id : role.providerConnectionId;
      const nextSearchText = typeof searchText === 'string' ? searchText : role.modelId;
      menu.innerHTML = buildModelMenuOptions(providerId, role.id, role.modelId, nextSearchText);
      bindModelOptionButtons(menu);
      bindModelGroupToggles(menu);
    }

    function syncModelMenuVisibility() {
      document.querySelectorAll('.model-combobox').forEach(function(box) {
        box.classList.toggle(
          'open',
          box.getAttribute('data-model-combobox') === draft.modelPickerRoleId
        );
      });
    }

    function closeModelMenu() {
      if (!draft.modelPickerRoleId) {
        return;
      }
      draft.modelPickerRoleId = '';
      syncModelMenuVisibility();
    }

    function resolveSecretBadge(providerId) {
      if (draft.secretUpdates[providerId] === '__DELETE__') {
        return { tone: 'warn', text: '本次保存后清空密钥' };
      }
      if (draft.secretUpdates[providerId]) {
        return { tone: 'ok', text: '本次保存后更新密钥' };
      }
      if (serverState.secretStatus[providerId]) {
        return { tone: 'ok', text: '已保存密钥' };
      }
      return { tone: 'warn', text: '尚未保存密钥' };
    }

    function getSecretPlaceholder(providerId) {
      if (draft.secretUpdates[providerId] === '__DELETE__') {
        return '已标记清空，重新输入即可改为更新';
      }
      if (serverState.secretStatus[providerId]) {
        return '留空表示保留现有密钥';
      }
      return '请输入当前 AI 配置的访问密钥';
    }

    function applyVendorPreset(provider) {
      const preset = vendorPresets[provider.vendorType];
      if (!preset) {
        return;
      }
      provider.baseUrl = preset.baseUrl;
      provider.authScheme = preset.authScheme;
      provider.discoveryStrategy = preset.discoveryStrategy;
      if (!provider.name || provider.name.includes('默认') || provider.name.includes('自定义')) {
        provider.name = preset.defaultName;
      }
    }

    function getDiscoveryLabel(value) {
      const matched = discoveryOptions.find(function(item) {
        return item.value === value;
      });
      return matched ? matched.label : value;
    }

    function getExecutionModeLabel(value) {
      const matched = executionModes.find(function(item) {
        return item.value === value;
      });
      return matched ? matched.label : value;
    }

    function getExecutionModeHelp(value) {
      const writeApprovalText = draft.config.settings.requireApprovalBeforeWrite
        ? '写文件节点仍会等待人工确认。'
        : '写文件节点会直接继续执行。';
      const commandApprovalText = draft.config.settings.requireApprovalBeforeRunCommand
        ? '命令节点仍会进入等待态，需人工放行。'
        : '命令节点会直接执行。';

      if (value === 'autopilot') {
        return {
          title: '全自动模式：尽量一次跑完，减少中途停顿。',
          detail: '适合你已经明确要让工作流直接推进到底的场景。角色、审查、修复和命令节点都会继续执行，命令审批开关会被临时绕过。' + writeApprovalText,
        };
      }

      if (value === 'auto') {
        return {
          title: '自动模式：会连续推进工作流，减少人工点击。',
          detail: '适合流程已经比较稳定、只想在关键审批点拦截的场景。角色、审查、修复和命令节点都会继续推进。' + writeApprovalText + commandApprovalText,
        };
      }

      return {
        title: '审批模式：先把能跑的都跑完，在命令节点停下来等你确认。',
        detail: '适合你希望看到真实分析输出，同时保留命令执行控制权的场景。角色、审查和修复节点会继续推进；命令节点会进入等待态，确认后再执行。' + writeApprovalText + commandApprovalText,
      };
    }

    function buildOptions(options, selectedValue) {
      return options.map(function(option) {
        const selected = option.value === selectedValue ? 'selected' : '';
        return '<option value="' + escapeAttr(option.value) + '" ' + selected + '>' + escapeHtml(option.label) + '</option>';
      }).join('');
    }

    function uniqueId(prefix) {
      return prefix + '-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8);
    }

    function sanitizeId(value) {
      return String(value || '').replace(/[^a-zA-Z0-9_-]/g, '_');
    }

    function deepClone(value) {
      return JSON.parse(JSON.stringify(value));
    }

    function escapeHtml(value) {
      return String(value || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function escapeAttr(value) {
      return escapeHtml(value).replace(/\`/g, '&#96;');
    }
  </script>
</body>
</html>`;
  }
}
