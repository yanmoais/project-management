import re

css_path = r'D:\project-management-platform\src\assets\css\AITestCase\AITestCaseView.css'

with open(css_path, 'r', encoding='utf-8') as f:
    css = f.read()

# Make layout-container styling exactly like zink-50 Tailwind
css = re.sub(r'(\.ai-testcase-view\s*{([^}]*)})', r'\1\n.ai-testcase-view {\n  background: #fafafa;\n}', css)

# Make main content area
css = re.sub(r'(\.layout-container\s*{([^}]*)})', r'\1\n.layout-container {\n  background: #fafafa;\n}', css)

css = css.replace('background-color: var(--el-bg-color);', 'background-color: transparent;')
css = css.replace('background-color: #ffffff;', 'background-color: #ffffff;')

# Enhance Chat wrapper borders
css = css.replace('border: 1px solid #e5e6eb;', 'border: 1px solid #e4e4e7;')
css = css.replace('border-bottom: 1px solid #e5e6eb;', 'border-bottom: 1px solid #e4e4e7;')
css = css.replace('border-right: 1px solid #e5e6eb;', 'border-right: 1px solid #e4e4e7;')
css = css.replace('background: #f7f8fa;', 'background: #fafafa;')

# Subtler sidebar background
css = re.sub(r'\.sidebar\s*{([^}]*)}',
             r".sidebar {\n  display: flex;\n  flex-direction: column;\n  height: 100%;\n  border-right: 1px solid #e4e4e7;\n  background-color: rgba(250, 250, 250, 0.5);\n  transition: width 0.3s ease-in-out;\n  position: relative;\n  z-index: 10;\n  overflow: visible;\n}", css)

# Context selector
css = re.sub(r'\.context-selector\s*{([^}]*)}',
             r".context-selector {\n  padding: 0 18px 12px 24px;\n}", css)

# New session code (larger, tighter tracking)
css = re.sub(r'\.header-session-code\s*{([^}]*)}',
             r".header-session-code {\n  font-weight: 700;\n  font-size: 15px;\n  color: #27272a;\n  letter-spacing: -0.01em;\n}", css)

# Buttons like save/download (secondary buttons)
css = re.sub(r'(\.el-button\s*(?:(?:--default)|(?:--small))?(?:\.is-round|\.is-circle)?\s*{([^}]*)})', r'', css)

# Unified content (agent chat panel area) - transparent or fainter
css = re.sub(r'\.unified-content\s*{([^}]*)}',
             r".unified-content {\n  background: rgba(250, 250, 250, 0.3);\n  color: #27272a;\n  border-radius: 0;\n  padding: 0;\n  height: 100%;\n  display: flex;\n  flex-direction: column;\n  overflow: hidden;\n  box-shadow: none;\n}", css)

# Agent Chat message bubbles
css = re.sub(r'\.right-content\s*{([^}]*)}',
             r".right-content {\n  padding: 0;\n  background-color: rgba(250, 250, 250, 0.3);\n  display: flex;\n  flex-direction: column;\n}", css)
css = re.sub(r'\.chat-messages\s*{([^}]*)}',
             r".chat-messages {\n  flex: 1;\n  overflow-y: auto;\n  padding: 24px 0;\n  scroll-behavior: smooth;\n  background: rgba(250, 250, 250, 0.3);\n}", css)
css = re.sub(r'\.agent-chat-panel\s*{([^}]*)}',
             r".agent-chat-panel {\n  display: flex;\n  flex-direction: column;\n  height: 100%;\n  background: rgba(250, 250, 250, 0.3);\n  color: #27272a;\n  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;\n  overflow: hidden;\n}", css)
          
# Input bottom section
css = re.sub(r'\.chat-input-toolbar\s*{([^}]*)}',
             r".chat-input-toolbar {\n  display: flex;\n  justify-content: space-between;\n  align-items: center;\n  padding: 8px 16px;\n  background: rgba(255,255,255,0.8);\n  backdrop-filter: blur(8px);\n}", css)
css = re.sub(r'\.el-textarea__inner\s*{([^}]*)}',
             r".el-textarea__inner {\n  font-size: 14px;\n  color: #27272a;\n  line-height: 1.6;\n}", css)

with open(css_path, 'w', encoding='utf-8') as f:
    f.write(css)
print("CSS injected advanced styles!")
