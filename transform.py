import re

css_path = r'D:\project-management-platform\src\assets\css\AITestCase\AITestCaseView.css'

with open(css_path, 'r', encoding='utf-8') as f:
    css = f.read()

# Make layout-container styling more Tailwind-like (Zinc backgrounds)
css = re.sub(r'\.layout-container\s*{([^}]*)}', r'.layout-container {\1 background-color: #fafafa;}', css)

# Make sidebars have clean borders and faint shadows
css = re.sub(r'border-right: 1px solid #e5e6eb;', r'border-right: 1px solid #e4e4e7; z-index: 10;', css)

# Header tweaks
css = re.sub(r'background: #ffffff;\s*box-shadow: 0 1px 4px rgba\(0, 0, 0, 0\.05\);', 
             r'background: #ffffff; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);', css)
             
# Buttons (New Session / Submit)
btn_regex = r'\.sidebar-create-btn\s*{([^}]*)}'
new_btn = r'.sidebar-create-btn {\n  border-radius: 9999px;\n  background: linear-gradient(to right, #3b82f6, #6366f1);\n  border: 1px solid rgba(99, 102, 241, 0.3);\n  color: white;\n  font-weight: 600;\n  box-shadow: 0 2px 12px rgba(99, 102, 241, 0.25);\n  transition: all 0.2s;\n}'
css = re.sub(btn_regex, new_btn, css)

btn_hover_regex = r'\.sidebar-create-btn:hover\s*{([^}]*)}'
new_btn_hover = r'.sidebar-create-btn:hover {\n  background: linear-gradient(to right, #2563eb, #4f46e5);\n  box-shadow: 0 4px 16px rgba(99, 102, 241, 0.35);\n  transform: translateY(-0.5px);\n}'
css = re.sub(btn_hover_regex, new_btn_hover, css)

# Context selector input styles
css = re.sub(r'border-radius: 4px;(\s*)border: 1px solid #e5e5e5;(\s*)background-color: #f7f8fa;',
             r'border-radius: 8px;\1border: 1px solid #e4e4e7;\2background-color: #fafafa;', css)
             
# Welcome icon
css = re.sub(r'\.welcome-icon\s*{([^}]*)}',
             r".welcome-icon {\n  width: 96px;\n  height: 96px;\n  border-radius: 24px;\n  background: #eff6ff;\n  display: flex;\n  align-items: center;\n  justify-content: center;\n  margin-bottom: 32px;\n  box-shadow: inset 0 0 0 1px rgba(191,219,254,0.5);\n}", css)
css = re.sub(r'\.welcome-icon \.el-icon\s*{([^}]*)}',
             r".welcome-icon .el-icon {\n  color: #3b82f6 !important;\n  font-size: 48px !important;\n}", css)
             
# Welcome titles
css = re.sub(r'\.welcome-title\s*{([^}]*)}',
             r".welcome-title {\n  font-size: 24px;\n  font-weight: 700;\n  color: #27272a;\n  margin-bottom: 12px;\n  letter-spacing: -0.02em;\n}", css)
css = re.sub(r'\.welcome-desc\s*{([^}]*)}',
             r".welcome-desc {\n  font-size: 15px;\n  color: #71717a;\n  margin-bottom: 32px;\n  font-weight: 500;\n}", css)
             
# User/Chat bubble styles
css = re.sub(r'\.message-bubble\.user-bubble\s*{([^}]*)}',
             r".message-bubble.user-bubble {\n  background: #3b82f6;\n  border: none;\n  border-radius: 16px 4px 16px 16px;\n  padding: 12px 16px;\n  color: #ffffff;\n  box-shadow: 0 1px 3px rgba(59, 130, 246, 0.2);\n  font-size: 14px;\n  line-height: 1.6;\n}", css)

css = re.sub(r'\.message-bubble\.ai-bubble\s*{([^}]*)}',
             r".message-bubble.ai-bubble {\n  background: #ffffff;\n  border: 1px solid rgba(228, 228, 231, 0.6);\n  border-radius: 16px 16px 16px 4px;\n  padding: 12px 16px;\n  color: #27272a;\n  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);\n  font-size: 14px;\n  line-height: 1.6;\n}", css)

# Input container 
css = re.sub(r'\.chat-input-container\s*{([^}]*)}',
             r".chat-input-container {\n  padding: 16px 24px;\n  background: transparent;\n  position: relative;\n  z-index: 10;\n}", css)

css = re.sub(r'\.chat-input-wrapper\s*{([^}]*)}',
             r".chat-input-wrapper {\n  background: #ffffff;\n  border-radius: 16px;\n  border: 1px solid rgba(228, 228, 231, 1);\n  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);\n  padding: 8px 16px;\n  display: flex;\n  flex-direction: column;\n  transition: border-color 0.2s, box-shadow 0.2s;\n}\n.chat-input-wrapper:focus-within {\n  border-color: #3b82f6;\n  box-shadow: 0 4px 16px rgba(59, 130, 246, 0.1);\n}", css)

# Save the changed CSS
with open(css_path, 'w', encoding='utf-8') as f:
    f.write(css)

print("CSS transformed successfully!")
