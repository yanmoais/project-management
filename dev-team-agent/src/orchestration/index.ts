/**
 * 编排层统一导出。
 *
 * 本模块包含 v2.1 架构设计中的核心编排组件：
 * - AIManagerService：AI Manager 智能编排服务（M2）
 * - DynamicWorkflowBuilder：动态工作流生成器（M2）
 * - OrchestrationEngine：编排引擎双模式入口（M2）
 * - ArtifactRepository：工件仓库（M3）
 * - ContextManager：上下文管理器（M3）
 * - HooksManager：Hooks 质量门禁系统（M4）
 * - ParallelExecutionEnhancer：并行执行增强器（M5）
 * - PipelineStateManager：流水线状态持久化（M7）
 * - GlobalPreferencesManager：全局偏好管理器（M7）
 * - ContextCompactor：上下文压缩器（M7）
 * - SkillManager：技能管理器（M9）
 * - KeywordDetector：关键词检测器（M9）
 */

export { AIManagerService } from './aiManagerService.js';
export type { IntentAnalysisResult, MissingCapabilityInfo } from './aiManagerService.js';

export { DynamicWorkflowBuilder } from './dynamicWorkflowBuilder.js';

export { OrchestrationEngine } from './orchestrationEngine.js';
export type { OrchestrationMode, OrchestrationContext } from './orchestrationEngine.js';

export { ArtifactRepository } from './artifactRepository.js';

export { ContextManager, injectArtifacts } from './contextManager.js';

export { HooksManager } from './hooksManager.js';
export type { HookHandler, HookExecutionResult } from './hooksManager.js';

export { ParallelExecutionEnhancer } from './parallelExecutionEnhancer.js';
export type { FileLockConflict, ProviderAssignment } from './parallelExecutionEnhancer.js';

export { PipelineStateManager } from './pipelineStateManager.js';
export type { PersistedPipelineState, PersistedNodeState, ArtifactRef } from './pipelineStateManager.js';

export { GlobalPreferencesManager } from './globalPreferencesManager.js';
export type { GlobalPreferences } from './globalPreferencesManager.js';

export { ContextCompactor } from './contextCompactor.js';
export type { CompactContext, CompactResult } from './contextCompactor.js';

export { SkillManager, buildBuiltinSkills } from './skillManager.js';

export { KeywordDetector } from './keywordDetector.js';
export type { KeywordDetectionResult } from './keywordDetector.js';
