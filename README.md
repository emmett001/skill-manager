# Skill Manager

桌面端 AI Agent Skill 与 Plugin 管理工具。支持多 Agent、拖拽排序、自定义分组、MCP 远程操控。

![主界面](screenshot.png)

## 运行

```bash
pip install pywebview
python main.pyw
```

或双击 `启动.bat`。

## 功能

- **多 Agent 管理** — Claude Code、Hermes，支持自定义扩展
- **Skill / Plugin 管理** — 粘贴路径自动校验 SKILL.md，Plugin 自动扫描子目录
- **总览** — 跨 Agent 聚合，两列卡片网格，拖拽排序，自定义分组，行内编辑描述
- **MCP 接口** — CLI Agent 可直接操控数据

## 打包

```bash
pyinstaller --noconsole --onefile --name "Skill Manager" \
  --add-data "index.html;." --add-data "icon-light.png;." \
  --hidden-import bottle --icon icon2.ico main.pyw
```

## 技术栈

Python 3.11 + pywebview + HTML/CSS/JS

[文档](docs/index.html) &middot; [架构图](skill-manager-architecture.html)
