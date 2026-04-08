/**
 * DevTeam MCP 工具名常量。
 *
 * Copilot 当前要求工具名只能包含小写字母、数字、下划线与短横线，
 * 因此这里统一使用下划线命名，避免因命名不合法导致工具被过滤。
 */
export const DEVTEAM_MCP_TOOL_NAMES = {
  runWorkflow: 'devteam_run_workflow',
  getWorkflowStatus: 'devteam_get_workflow_status',
  resumeWorkflow: 'devteam_resume_workflow',
  runSingleRole: 'devteam_run_single_role',
  readWorkspaceFile: 'devteam_read_workspace_file',
  writeWorkspaceFile: 'devteam_write_workspace_file',
  previewWorkspacePatch: 'devteam_preview_workspace_patch',
  applyWorkspacePatch: 'devteam_apply_workspace_patch',
} as const;