# Skill Manager

桌面端 AI Agent Skill 与 Plugin 管理工具。支持 Claude Code 和 Hermes 的 skill 增删、总览分组、拖拽排序、MCP 远程操控。

## 快速开始

```powershell
# 1. 进入项目目录
cd skill-manager

# 2. 安装依赖
pip install pywebview

# 3. 启动
python main.pyw
```

首次启动自动生成 `config.json`。之后双击 `main.pyw` 或 `启动.bat` 即可。

## 功能概览

### Agent 管理

每个 Agent 页面提供双面板布局：左侧 Skills，右侧 Plugins。

- **添加 Skill**：粘贴 skill 目录路径，自动校验 SKILL.md 存在
- **添加 Plugin**：粘贴 plugin 目录路径，自动扫描子目录下的 skill 并批量导入
- **双击打开**：双击任意 skill 或 plugin，在资源管理器中打开对应目录
- **删除/刷新**：支持手动删除手动添加的 skill，插件 skill 随插件一同管理

### 总览

所有 skill 的聚合视图。自动从 Claude Code 和 Hermes 收集 skill 并去重。

- **卡片式网格**：两列布局，每张卡片展示图标、名称、描述、归属标签
- **行内编辑**：单击或右键描述区域直接编辑，Enter 保存、Esc 取消
- **自定义分组**：创建分组标签，将 skill 归入不同分组
- **拖拽排序**：拖拽卡片到新位置，支持跨分组移动，排序持久化
- **右键菜单**：右键卡片弹出操作菜单，快速添加至分组、打开目录

### 快捷键

| 操作 | 方式 |
|------|------|
| 编辑描述 | 左键或右键点击描述区域 |
| 打开目录 | 双击卡片 |
| 删除卡片 | 悬停后点击 Remove |
| 拖拽排序 | 拖拽卡片至目标位置 |
| 更换图标 | 点击卡片图标打开 emoji 选择器 |
| 右键菜单 | 右键卡片空白区域 |

### 设置

点击右上角齿轮图标进入设置。

- **语言**：中文 / English
- **外观**：浅色 / 深色模式

设置即时生效，自动持久化。

## MCP 接口

项目内置 MCP stdio 服务器，CLI Agent 可直接操控软件数据。

### 注册

在项目根目录下创建 `.mcp.json`：

```json
{
  "mcpServers": {
    "skill-manager": {
      "command": "python",
      "args": ["./mcp_server.py"]
    }
  }
}
```

### 可用工具

| 工具 | 参数 | 说明 |
|------|------|------|
| `list_skills` | `agent` | 列出 agent 的所有 skill |
| `add_skill` | `agent`, `path` | 添加 skill |
| `remove_skill` | `agent`, `name_or_path` | 删除 skill |
| `list_plugins` | `agent` | 列出 agent 的所有 plugin |
| `add_plugin` | `agent`, `path` | 添加 plugin（自动扫描 skill） |
| `remove_plugin` | `agent`, `name_or_path` | 删除 plugin |
| `get_gallery` | — | 获取总览页所有 skill |
| `add_to_gallery` | `path`, `description?` | 添加 skill 至总览 |
| `list_groups` | — | 列出所有分组 |
| `open_explorer` | `path` | 在资源管理器中打开目录 |

### 使用示例

```python
# 添加 skill 到 Claude Code
mcp__skill-manager__add_skill({"agent": "claude", "path": "/path/to/my-skill"})

# 查看总览
mcp__skill-manager__get_gallery({})

# 打开某个 skill 目录
mcp__skill-manager__open_explorer({"path": "/path/to/my-skill"})
```

## 配置

所有数据存储在 `config.json`，应用程序启动时自动读取、操作后自动保存。

```json
{
  "claude": {"skills": [...], "plugins": [...]},
  "hermes": {"skills": [...], "plugins": [...]},
  "global_skills": [...],
  "groups": [...],
  "language": "zh",
  "appearance_mode": "Light"
}
```

## 打包分发

项目使用 PyInstaller 打包为单文件可执行程序。

```powershell
pyinstaller --noconsole --onefile --name "Skill Manager" \
  --add-data "index.html;." \
  --hidden-import bottle \
  main.pyw
```

生成 `dist/Skill Manager.exe`（约 20MB），无需 Python 环境即可运行。

## 技术架构

```
┌─ 展示层 ──────────────────────────────────────┐
│  pywebview frameless window (1400×900)        │
│  index.html — 侧边栏 + 顶部栏 + 面板 + 弹窗   │
├─ API 桥接层 ──────────────────────────────────┤
│  window.pywebview.api ↔ Api 类                │
├─ 业务逻辑层 ──────────────────────────────────┤
│  SkillManager — skills / plugins / groups CRUD │
│  config.json — JSON 持久化                    │
├─ 外部接口 ────────────────────────────────────┤
│  文件系统、PyInstaller 打包、MCP stdio 服务   │
└──────────────────────────────────────────────┘
```

详见 [`skill-manager-architecture.html`](../skill-manager-architecture.html)。
