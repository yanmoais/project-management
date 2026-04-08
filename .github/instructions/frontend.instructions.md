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
