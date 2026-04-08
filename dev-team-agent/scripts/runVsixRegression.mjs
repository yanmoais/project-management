import { spawnSync } from 'node:child_process';
import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

const currentDir = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(currentDir, '..');
const manifestPath = path.join(projectRoot, 'package.json');
const manifest = JSON.parse(await fs.readFile(manifestPath, 'utf8'));
const packageVersion = manifest.version;
const vsixPath = path.join(projectRoot, `dev-team-agent-${packageVersion}.vsix`);
const toolNamesModule = await import(
  pathToFileURL(path.join(projectRoot, 'dist', 'mcp', 'toolNames.js')).href
);
const { DEVTEAM_MCP_TOOL_NAMES } = toolNamesModule;
const runToken = `${Date.now()}-${process.pid}`;
const regressionRoot = path.join(
  os.tmpdir(),
  'dev-team-agent-regression',
  `run-${runToken}`,
);
const userDataDir = path.join(regressionRoot, 'user-data');
const extensionsDir = path.join(regressionRoot, 'extensions');
const workspaceDir = path.join(regressionRoot, 'workspace');
const runtimeLogFilePath = path.join(regressionRoot, 'runtime-events.ndjson');
const runRecordFilePath = path.join(regressionRoot, 'workflow-runs.json');
const regressionCommand = 'node -e "process.stdout.write(\'build-ok\')"';
const vscodeCliCommand = process.platform === 'win32' ? 'code.cmd' : 'code';

/**
 * 运行单个外部命令。
 *
 * Args:
 * command: 命令名称。
 * args: 参数数组。
 *
 * Returns:
 * 返回标准输出文本。
 */
function runCommand(command, args) {
  const result = spawnSync(command, args, {
    cwd: projectRoot,
    encoding: 'utf8',
    shell: process.platform === 'win32',
  });

  if (result.status !== 0) {
    throw new Error(
      `命令执行失败：${command} ${args.join(' ')}\n` +
        `标准输出：${result.stdout || '无'}\n` +
        `错误输出：${result.stderr || '无'}`,
    );
  }

  return result.stdout || '';
}

/**
 * 断言条件成立。
 *
 * Args:
 * condition: 布尔条件。
 * message: 失败提示。
 *
 * Returns:
 * 无返回值。
 */
function assert(condition, message) {
  if (!condition) {
    throw new Error(message);
  }
}

/**
 * 从工具结果中提取纯文本。
 *
 * Args:
 * result: MCP 工具调用结果。
 *
 * Returns:
 * 返回拼接后的文本内容。
 */
function extractText(result) {
  return (result.content || [])
    .filter((item) => item.type === 'text')
    .map((item) => item.text)
    .join('\n');
}

/**
 * 安装 VSIX 到隔离的扩展目录。
 *
 * Returns:
 * 无返回值。
 */
async function installVsix() {
  assert(
    await pathExists(vsixPath),
    `未找到 VSIX 文件：${vsixPath}`,
  );

  runCommand(vscodeCliCommand, [
    '--install-extension',
    vsixPath,
    '--force',
    '--extensions-dir',
    extensionsDir,
    '--user-data-dir',
    userDataDir,
  ]);
}

/**
 * 查找已安装的扩展目录。
 *
 * Returns:
 * 返回安装目录绝对路径。
 */
async function findInstalledExtensionDir() {
  const entries = await fs.readdir(extensionsDir, { withFileTypes: true });
  const match = entries.find(
    (entry) =>
      entry.isDirectory() &&
      entry.name.startsWith('project-management-platform.dev-team-agent-'),
  );

  assert(Boolean(match), '未在隔离扩展目录中找到已安装的扩展。');
  return path.join(extensionsDir, match.name);
}

/**
 * 检查安装后的 manifest 与产物。
 *
 * Args:
 * extensionDir: 安装目录。
 *
 * Returns:
 * 无返回值。
 */
async function validateInstalledPackage(extensionDir) {
  const manifestPath = path.join(extensionDir, 'package.json');
  const raw = await fs.readFile(manifestPath, 'utf8');
  const manifest = JSON.parse(raw);
  const commands = (manifest.contributes?.commands || []).map((item) => item.command);
  const viewContainers = manifest.contributes?.viewsContainers?.activitybar || [];
  const sidebarViews = manifest.contributes?.views?.devTeamSidebar || [];

  assert(commands.includes('devTeam.openConfig'), '安装包缺少打开配置中心命令。');
  assert(commands.includes('devTeam.runDefaultWorkflow'), '安装包缺少运行默认工作流命令。');
  assert(commands.includes('devTeam.discoverModels'), '安装包缺少模型刷新命令。');
  assert(commands.includes('devTeam.showDiagnostics'), '安装包缺少环境诊断命令。');
  assert(commands.includes('devTeam.clearRuntimeLogs'), '安装包缺少清空日志命令。');
  assert(
    viewContainers.some((item) => item.id === 'devTeamSidebar'),
    '安装包缺少活动栏容器。',
  );
  assert(
    sidebarViews.some((item) => item.id === 'devTeam.mainView'),
    '安装包缺少主工作状态视图。',
  );
  assert(
    sidebarViews.some((item) => item.id === 'devTeam.runtimeLogs'),
    '安装包缺少运行日志视图。',
  );
  assert(
    await pathExists(path.join(extensionDir, 'dist', 'extension.js')),
    '安装包缺少扩展入口文件。',
  );
  assert(
    await pathExists(path.join(extensionDir, 'dist', 'mcp', 'serverMain.js')),
    '安装包缺少 MCP 服务入口文件。',
  );
}

/**
 * 构造最小化运行时配置。
 *
 * Returns:
 * 返回回归使用的运行时配置对象。
 */
function buildRuntimePayload() {
  return {
    version: packageVersion,
    providers: [
      {
        id: 'mock-main',
        name: '本地模拟连接',
        vendorType: 'openrouter',
        baseUrl: 'https://mock.invalid/v1',
        authScheme: 'bearer',
        secretRef: 'provider:mock-main',
        discoveryStrategy: 'manual',
        enabled: true,
        apiKey: 'mock-key',
      },
    ],
    roles: [
      {
        id: 'requirements-designer',
        name: '需求设计师',
        description: '回归脚本中的模拟需求角色。',
        promptTemplate: '请输出结构化需求。',
        providerConnectionId: 'mock-main',
        modelId: 'mock-model',
        temperature: 0.2,
        maxTokens: 2048,
        enabled: true,
      },
      {
        id: 'prd-reviewer',
        name: 'PRD 审查员',
        description: '回归脚本中的模拟审查角色。',
        promptTemplate: '请返回审查 JSON。',
        providerConnectionId: 'mock-main',
        modelId: 'mock-model',
        temperature: 0.1,
        maxTokens: 2048,
        reviewTargets: ['prd'],
        enabled: true,
      },
    ],
    workflows: [
      {
        id: 'vsix-regression-workflow',
        name: 'VSIX 回归工作流',
        description: '用于验证安装后的 MCP 工作流、审批与补丁桥接。',
        triggerHints: ['回归'],
        entryToolDescription: 'VSIX 自动回归工作流。',
        nodes: [
          { id: 'start', type: 'start', name: '开始' },
          {
            id: 'prd_design',
            type: 'role',
            name: '需求设计',
            roleId: 'requirements-designer',
            outputArtifactType: 'prd',
          },
          {
            id: 'prd_review',
            type: 'review',
            name: 'PRD 审查',
            roleId: 'prd-reviewer',
            outputArtifactType: 'review-report',
          },
          {
            id: 'command_build',
            type: 'command',
            name: '执行构建',
            command: regressionCommand,
            outputArtifactType: 'test-report',
            maxRetries: 0,
          },
          { id: 'end', type: 'end', name: '结束' },
        ],
        edges: [
          { from: 'start', to: 'prd_design', condition: 'always' },
          { from: 'prd_design', to: 'prd_review', condition: 'success' },
          { from: 'prd_review', to: 'command_build', condition: 'approved' },
          { from: 'command_build', to: 'end', condition: 'tests-passed' },
        ],
        runtimePolicy: {
          executionMode: 'auto',
          requireApprovalBeforeWrite: false,
          requireApprovalBeforeRunCommand: true,
          commandAllowList: [regressionCommand],
          maxWorkflowIterations: 6,
        },
      },
    ],
    modelCatalog: {
      'mock-main': [
        {
          id: 'mock-model',
          providerConnectionId: 'mock-main',
          displayName: '本地模拟模型',
          supportsChat: true,
          supportsStreaming: true,
          discoverySource: 'manual',
        },
      ],
    },
    settings: {
      defaultWorkflowId: 'vsix-regression-workflow',
      executionMode: 'auto',
      requireApprovalBeforeWrite: false,
      requireApprovalBeforeRunCommand: true,
      commandAllowList: [regressionCommand],
    },
    generatedAt: new Date().toISOString(),
    workspaceFolders: [workspaceDir],
    isWorkspaceTrusted: true,
  };
}

/**
 * 调用 MCP 工具。
 *
 * Args:
 * client: MCP 客户端。
 * name: 工具名称。
 * args: 工具参数。
 *
 * Returns:
 * 返回工具结果纯文本。
 */
async function callTool(client, name, args) {
  const result = await client.callTool({
    name,
    arguments: args,
  });

  assert(!result.isError, `工具 ${name} 返回错误：${extractText(result)}`);
  return extractText(result);
}

/**
 * 执行 MCP 全链路回归。
 *
 * Args:
 * extensionDir: 安装后的扩展目录。
 *
 * Returns:
 * 返回回归结果摘要数组。
 */
async function runInstalledMcpRegression(extensionDir) {
  const serverScript = path.join(extensionDir, 'dist', 'mcp', 'serverMain.js');
  const payload = buildRuntimePayload();
  const transport = new StdioClientTransport({
    command: process.execPath,
    args: [serverScript],
    cwd: extensionDir,
    stderr: 'pipe',
    env: {
      ...process.env,
      DEVTEAM_RUNTIME_CONFIG_B64: Buffer.from(
        JSON.stringify(payload),
        'utf8',
      ).toString('base64'),
      DEVTEAM_RUNTIME_LOG_FILE: runtimeLogFilePath,
      DEVTEAM_RUN_RECORD_FILE: runRecordFilePath,
      DEVTEAM_USE_MOCK_LLM: '1',
    },
  });

  const stderrChunks = [];
  if (transport.stderr) {
    transport.stderr.on('data', (chunk) => {
      stderrChunks.push(String(chunk));
    });
  }

  const client = new Client(
    {
      name: 'devteam-vsix-regression',
      version: packageVersion,
    },
    {
      capabilities: {},
    },
  );

  try {
    await client.connect(transport);
    const tools = await client.listTools();
    const toolNames = (tools.tools || []).map((item) => item.name);
    assert(
      toolNames.includes(DEVTEAM_MCP_TOOL_NAMES.runWorkflow),
      `未发现运行工作流工具，当前工具清单：${toolNames.join('、')}`,
    );
    assert(
      toolNames.includes(DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow),
      `未发现继续工作流工具，当前工具清单：${toolNames.join('、')}`,
    );
    assert(
      toolNames.includes(DEVTEAM_MCP_TOOL_NAMES.previewWorkspacePatch),
      `未发现补丁预览工具，当前工具清单：${toolNames.join('、')}`,
    );
    assert(
      toolNames.includes(DEVTEAM_MCP_TOOL_NAMES.applyWorkspacePatch),
      `未发现补丁应用工具，当前工具清单：${toolNames.join('、')}`,
    );

    const runText = await callTool(client, DEVTEAM_MCP_TOOL_NAMES.runWorkflow, {
      goal: '验证 VSIX 安装后的工作流与审批链路。',
      mode: 'auto',
    });
    assert(runText.includes('状态：等待继续'), '工作流首次执行未进入等待审批状态。');
    const runIdMatch = runText.match(/运行 ID：([0-9a-fA-F-]+)/);
    assert(Boolean(runIdMatch), '未能从工作流结果中解析运行 ID。');
    const runId = runIdMatch[1];

    const statusText = await callTool(client, DEVTEAM_MCP_TOOL_NAMES.getWorkflowStatus, {
      runId,
    });
    assert(statusText.includes('状态：等待继续'), '状态查询未返回等待继续。');

    const resumeText = await callTool(client, DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow, {
      runId,
      instruction: '允许执行回归命令。',
    });
    assert(resumeText.includes('状态：已完成'), '继续执行后未完成。');

    const previewText = await callTool(client, DEVTEAM_MCP_TOOL_NAMES.previewWorkspacePatch, {
      path: 'bridge-target.txt',
      content: '第一行\n第二行\n',
      contextLines: 2,
    });
    assert(previewText.includes('是否有差异：是'), '补丁预览未识别出差异。');
    const patchIndex = previewText.indexOf('补丁内容：\n');
    assert(patchIndex >= 0, '补丁预览结果中缺少补丁正文。');
    const patch = previewText.slice(patchIndex + '补丁内容：\n'.length);

    const applyText = await callTool(client, DEVTEAM_MCP_TOOL_NAMES.applyWorkspacePatch, {
      path: 'bridge-target.txt',
      patch,
      createIfMissing: true,
      confirmed: true,
    });
    assert(applyText.includes('是否新建文件：是'), '补丁应用未创建目标文件。');

    const readText = await callTool(client, DEVTEAM_MCP_TOOL_NAMES.readWorkspaceFile, {
      path: 'bridge-target.txt',
      maxChars: 200,
    });
    assert(readText.includes('第一行') && readText.includes('第二行'), '读取文件结果不符合预期。');

    const logText = await fs.readFile(runtimeLogFilePath, 'utf8');
    assert(logText.includes('workflow-started'), '运行日志缺少 workflow-started 事件。');
    assert(logText.includes('node-started'), '运行日志缺少 node-started 事件。');
    assert(logText.includes('workflow-waiting'), '运行日志缺少 workflow-waiting 事件。');
    assert(logText.includes('workflow-completed'), '运行日志缺少 workflow-completed 事件。');
    assert(logText.includes('patch-previewed'), '运行日志缺少 patch-previewed 事件。');
    assert(logText.includes('patch-applied'), '运行日志缺少 patch-applied 事件。');

    return [
      'VSIX 安装：通过',
      'Manifest 入口：通过',
      'MCP 工具链：通过',
      '工作流等待与恢复：通过',
      '补丁预览与应用：通过',
      '运行日志记录：通过',
    ];
  } finally {
    await transport.close();

    if (stderrChunks.length > 0) {
      const stderrText = stderrChunks.join('').trim();
      if (stderrText) {
        console.log('MCP 服务标准错误输出：');
        console.log(stderrText);
      }
    }
  }
}

/**
 * 判断路径是否存在。
 *
 * Args:
 * targetPath: 目标路径。
 *
 * Returns:
 * 若存在则返回 true。
 */
async function pathExists(targetPath) {
  try {
    await fs.access(targetPath);
    return true;
  } catch {
    return false;
  }
}

/**
 * 主执行入口。
 *
 * Returns:
 * 返回执行完成后的 Promise。
 */
async function main() {
  await fs.mkdir(workspaceDir, { recursive: true });
  await fs.writeFile(
    path.join(workspaceDir, 'seed.txt'),
    '用于验证补丁桥接的种子文件。\n',
    'utf8',
  );

  await installVsix();
  const extensionDir = await findInstalledExtensionDir();
  await validateInstalledPackage(extensionDir);
  const summary = await runInstalledMcpRegression(extensionDir);

  console.log('VSIX 回归结果：');
  for (const line of summary) {
    console.log(`- ${line}`);
  }
}

await main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});