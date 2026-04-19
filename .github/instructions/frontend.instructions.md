---
applyTo: "src/**"
---

# 前端编码规范（Vue3 + Element Plus）

适用范围：`src/` 目录下的所有 Vue、JS、TS 文件。

## 强制规则

### 注释与文档
- 所有组件和函数【必须】包含中文注释，说明功能、参数和返回值。
- 禁止任何英文注释。

### 组件规范
- 【强制】所有 UI 交互组件必须使用 **Element Plus**：
  - 按钮：`<el-button>`
  - 输入：`<el-input>`、`<el-select>`、`<el-date-picker>` 等
  - 表格：`<el-table>` + `<el-table-column>`
  - 弹窗：`<el-dialog>`
  - 表单：`<el-form>` + `<el-form-item>`
- 【严禁】使用原生 HTML 交互标签，如 `<button>`、`<input>`、`<select>`、`<textarea>`。

### 文件组织
- 所有后端接口请求函数统一写在 `src/api/` 对应目录下，禁止在 `.vue` 文件中直接调用 axios。
- 新增页面组件必须同步在 `src/router/index.js` 中注册路由，缺少路由注册视为未完成。

### 配置
- 后端接口地址等配置统一从 `src/settings.js` 读取，禁止硬编码 URL 或端口。

### 代码质量红线（ESLint / TypeScript 零容忍）
- 【强制】所有前端代码必须通过 ESLint **零警告、零错误**才可视为完成，提交前必须执行校验。
- 【严禁空声明】禁止仅声明但从未使用的 `ref`、`computed`、`function`、`import`。声明后必须确保在 `<template>` 或 `<script>` 中有实际引用。
- 【严禁未定义引用】模板（`<template>`）中使用的任何变量、函数、组件，在 `<script setup>` 中【必须】有对应的 `ref`/`reactive`/`computed`/`function` 定义或 `import`，不可遗漏。
- 【try/catch 闭合】所有 `try` 块必须包含 `catch` 或 `finally` 子句，禁止裸 `try`。
- 【未使用导入清理】从外部库或本地模块导入的符号，若在当前文件中未使用，必须立即移除。
- 【前端开发子 Agent 交付前自检】：前端开发完成编码后，必须对所改文件执行 `get_errors` 检查，确认 0 错误后方可回传；若有报错，必须先修复再回传。
