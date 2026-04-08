/**
 * 扩展版本常量。
 *
 * 用于统一扩展打包版本与动态 MCP 服务版本，避免宿主继续复用旧缓存。
 */
export const EXTENSION_VERSION = '0.1.1';

/**
 * 动态 MCP 服务定义版本。
 *
 * 当 MCP 工具集合或定义结构发生变化时，需要同步更新该版本以触发宿主重新识别。
 */
export const MCP_SERVER_VERSION = '0.1.1';