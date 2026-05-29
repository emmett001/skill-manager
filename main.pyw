#!python3.11
import ctypes
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webview
from tkinter import filedialog

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(HERE, "config.json")
ICON_FILE = os.path.join(HERE, "favicon.ico")
ICONS_DIR = os.path.join(HERE, "icons")
os.makedirs(ICONS_DIR, exist_ok=True)

TR = {
    "en": {
        "title": "Skill Manager",
        "nav.settings": "Settings",
        "skills": "Skills", "plugins": "Plugins",
        "src.manual": "Manual", "src.plugin": "Plugin",
        "add_skill": "Add Skill", "add_plugin": "Add Plugin",
        "delete": "Delete", "refresh": "Refresh",
        "empty.skills": "No skills yet", "empty.plugins": "No plugins yet",
        "settings.title": "Settings", "settings.language": "Language",
        "settings.appearance": "Appearance", "settings.light": "Light",
        "settings.dark": "Dark", "settings.save": "Save", "settings.cancel": "Cancel",
        "nav.gallery": "Overview", "gallery.title": "Skill Overview",
        "gallery.empty": "No skills in gallery yet", "gallery.add": "Add Skill to Overview",
        "gallery.add_btn": "Add Skill to Overview", "gallery.add_title": "Add to Overview",
        "gallery.path_placeholder": "Absolute path",
        "gallery.desc_placeholder": "Short description (optional)",
        "gallery.edit_icon": "Change Icon",
        "gallery.deleted_history": "Delete History",
        "dlg.add_skill": "Add Skill", "dlg.add_skill_prompt": "Paste skill directory path",
        "dlg.add_plugin": "Add Plugin", "dlg.add_plugin_prompt": "Paste plugin directory path",
        "err.invalid_skill": "Not a valid skill directory (missing SKILL.md)",
        "err.invalid_path": "Not a valid directory",
        "err.last_agent": "Cannot delete the last agent",
        "confirm.del_plugin": "Remove this plugin and all its discovered skills?",
        "confirm.del_agent": "Delete this agent and all its skills/plugins?",
        "info.plugin_skill": "This skill is from a plugin. Remove the plugin to delete it.",
        "settings.agents": "Agent Management",
        "agents.add": "Add Agent",
        "agents.name_placeholder": "Agent Name",
    },
    "zh": {
        "title": "Skill 管理器",
        "nav.settings": "设置",
        "skills": "Skills", "plugins": "Plugins",
        "src.manual": "手动", "src.plugin": "插件",
        "add_skill": "添加 Skill", "add_plugin": "添加 Plugin",
        "delete": "删除", "refresh": "刷新",
        "empty.skills": "暂无 skill", "empty.plugins": "暂无 plugin",
        "settings.title": "设置", "settings.language": "语言",
        "settings.appearance": "外观", "settings.light": "浅色",
        "settings.dark": "深色", "settings.save": "保存", "settings.cancel": "取消",
        "nav.gallery": "总览", "gallery.title": "Skill 总览",
        "gallery.empty": "暂无 skill", "gallery.add": "添加skill至总览",
        "gallery.add_btn": "添加skill至总览", "gallery.add_title": "添加至总览",
        "gallery.path_placeholder": "绝对地址",
        "gallery.desc_placeholder": "简短描述（可选）",
        "gallery.edit_icon": "更换图标",
        "gallery.deleted_history": "删除记录",
        "dlg.add_skill": "添加 Skill", "dlg.add_skill_prompt": "粘贴 skill 目录路径",
        "dlg.add_plugin": "添加 Plugin", "dlg.add_plugin_prompt": "粘贴 plugin 目录路径",
        "err.invalid_skill": "不是有效的 skill 目录（缺少 SKILL.md）",
        "err.invalid_path": "不是有效的目录",
        "err.last_agent": "至少保留一个 Agent",
        "confirm.del_plugin": "确认删除此插件及其发现的所有 skill？",
        "confirm.del_agent": "确认删除此 Agent 及其所有 skill 和 plugin？",
        "info.plugin_skill": "此 skill 来自插件，请删除对应插件来移除它。",
        "settings.agents": "Agent 管理",
        "agents.add": "添加 Agent",
        "agents.name_placeholder": "Agent 名称",
    },
}


def open_explorer(path):
    path = os.path.normpath(path)
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def is_skill_dir(path):
    if not os.path.isdir(path):
        return False
    return os.path.isfile(os.path.join(path, "SKILL.md"))


def scan_plugin_for_skills(plugin_path):
    skills = []
    if not os.path.isdir(plugin_path):
        return skills
    try:
        for entry in os.listdir(plugin_path):
            full = os.path.join(plugin_path, entry)
            if is_skill_dir(full):
                skills.append({"name": entry, "path": full})
    except PermissionError:
        pass
    return skills


ICON_POOL = ['🧠','🔧','📦','⚡','🎯','🔮','🛠️','💡','🚀','✨','🔌','📋','🔍','📡','🔄','⭐','🎨','🐍','🖥️','💻']


class SkillManager:
    def __init__(self):
        self.data = self._load()

    def _default(self):
        return {
            "agents": [
                {"id": "claude", "name": "Claude Code", "icon": "🧠", "skills": [], "plugins": []},
                {"id": "hermes", "name": "Hermes", "icon": "🔮", "skills": [], "plugins": []},
            ],
            "language": "en",
            "appearance_mode": "Light",
        }

    def _migrate(self, data):
        """将旧格式（agent 作为顶层 key）迁移为 agents 数组。"""
        if "agents" in data:
            return data
        agents = []
        for agent_id in ("claude", "hermes"):
            entry = data.pop(agent_id, None)
            if isinstance(entry, dict):
                name = "Claude Code" if agent_id == "claude" else "Hermes"
                icon = "🧠" if agent_id == "claude" else "🔮"
                agents.append({
                    "id": agent_id, "name": name, "icon": icon,
                    "skills": entry.get("skills", []),
                    "plugins": entry.get("plugins", []),
                })
        data["agents"] = agents
        return data

    def _load(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            data = self._default()
        data = self._migrate(data)
        data.setdefault("language", "en")
        data.setdefault("appearance_mode", "Light")
        for agent in data["agents"]:
            agent.setdefault("skills", [])
            agent.setdefault("plugins", [])
        return data

    def save(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def _agent(self, agent_id):
        """返回 agent 数据字典，找不到返回 None。"""
        for a in self.data["agents"]:
            if a["id"] == agent_id:
                return a
        return None

    @property
    def language(self):
        return self.data.get("language", "en")

    @language.setter
    def language(self, value):
        self.data["language"] = value
        self.save()

    @property
    def appearance_mode(self):
        return self.data.get("appearance_mode", "Light")

    @appearance_mode.setter
    def appearance_mode(self, value):
        self.data["appearance_mode"] = value
        self.save()

    # ── Agents CRUD ──────────────────────────────────
    def get_agents(self):
        return [{"id": a["id"], "name": a["name"], "icon": a["icon"]} for a in self.data["agents"]]

    def add_agent(self, name, icon="🧠"):
        agent_id = name.lower().replace(" ", "-")
        self.data["agents"].append({
            "id": agent_id, "name": name, "icon": icon,
            "skills": [], "plugins": [],
        })
        self.save()
        return self.get_agents()

    def update_agent(self, agent_id, field, value):
        agent = self._agent(agent_id)
        if agent:
            agent[field] = value
            self.save()
        return self.get_agents()

    def remove_agent(self, agent_id):
        if len(self.data["agents"]) <= 1:
            return {"error": "last_agent"}
        self.data["agents"] = [a for a in self.data["agents"] if a["id"] != agent_id]
        # 清除该 agent 在 global_skills 中的记录
        self._ensure_global()
        for gs in self.data["global_skills"]:
            gs["agents"] = [ag for ag in gs.get("agents", []) if ag != agent_id]
        self.save()
        return self.get_agents()

    # ── Agent state ──────────────────────────────────
    def get_state(self, agent_id):
        agent = self._agent(agent_id)
        if not agent:
            return None
        return {
            "agent": agent_id,
            "agent_name": agent["name"],
            "agent_icon": agent["icon"],
            "skills": agent["skills"],
            "plugins": agent["plugins"],
            "agents": self.get_agents(),
            "language": self.language,
            "appearance_mode": self.appearance_mode,
        }

    def add_skill(self, agent_id, path, source="manual", plugin_path=None):
        path = os.path.normpath(path)
        name = os.path.basename(path)
        skill = {"name": name, "path": path, "source": source}
        if plugin_path:
            skill["plugin_path"] = plugin_path
        agent = self._agent(agent_id)
        if agent:
            agent["skills"].append(skill)
            self.save()

    def remove_skill(self, agent_id, index):
        agent = self._agent(agent_id)
        if agent and index < len(agent["skills"]):
            del agent["skills"][index]
            self.save()

    def add_plugin(self, agent_id, path):
        path = os.path.normpath(path)
        name = os.path.basename(path)
        agent = self._agent(agent_id)
        if agent:
            agent["plugins"].append({"name": name, "path": path})
            self._sync_plugin_skills(agent_id, path)
            self.save()

    def remove_plugin(self, agent_id, index):
        agent = self._agent(agent_id)
        if agent and index < len(agent["plugins"]):
            plugin_path = agent["plugins"][index]["path"]
            del agent["plugins"][index]
            agent["skills"] = [
                s for s in agent["skills"]
                if s.get("source") != "plugin" or s.get("plugin_path") != plugin_path
            ]
            self.save()

    def refresh_plugin(self, agent_id, plugin_path):
        agent = self._agent(agent_id)
        if agent:
            agent["skills"] = [
                s for s in agent["skills"]
                if not (s.get("source") == "plugin" and s.get("plugin_path") == plugin_path)
            ]
            self._sync_plugin_skills(agent_id, plugin_path)
            self.save()

    def _sync_plugin_skills(self, agent_id, plugin_path):
        agent = self._agent(agent_id)
        if not agent:
            return
        discovered = scan_plugin_for_skills(plugin_path)
        for skill in discovered:
            agent["skills"].append({
                "name": skill["name"], "path": skill["path"],
                "source": "plugin", "plugin_path": plugin_path,
            })

    # ── Global skills (gallery) ──────────────────────
    def _ensure_global(self):
        self.data.setdefault("global_skills", [])
        self.data.setdefault("removed_paths", {})
        self.data.setdefault("deleted_history", [])
        self.data.setdefault("groups", [])

    def _sync_gallery(self):
        self._ensure_global()
        removed = self.data["removed_paths"]
        existing = {s["path"] for s in self.data["global_skills"]}
        for agent in self.data["agents"]:
            for s in agent["skills"]:
                if s["path"] in removed:
                    continue
                if s["path"] not in existing:
                    self.data["global_skills"].append({
                        "name": s["name"], "path": s["path"],
                        "description": "", "icon": "",
                        "agents": [agent["id"]],
                    })
                    existing.add(s["path"])
                else:
                    for gs in self.data["global_skills"]:
                        if gs["path"] == s["path"] and agent["id"] not in gs.get("agents", []):
                            gs.setdefault("agents", []).append(agent["id"])

    def get_gallery_skills(self):
        self._ensure_global()
        self._sync_gallery()
        self.save()
        return self.data["global_skills"]

    def add_gallery_skill(self, path, description=""):
        path = os.path.normpath(path)
        name = os.path.basename(path)
        self._ensure_global()
        self.data["removed_paths"].pop(path, None)
        for s in self.data["global_skills"]:
            if s["path"] == path:
                s["description"] = description or s["description"]
                self.save()
                return
        self.data["global_skills"].append({
            "name": name, "path": path,
            "description": description, "icon": "",
            "agents": [],
        })
        self.save()

    def remove_gallery_skill(self, path):
        self._ensure_global()
        import datetime
        skill = next((s for s in self.data["global_skills"] if s["path"] == path), None)
        self.data["global_skills"] = [
            s for s in self.data["global_skills"] if s["path"] != path
        ]
        self.data["removed_paths"][path] = True
        self.data["deleted_history"].append({
            "name": skill["name"] if skill else os.path.basename(path),
            "path": path,
            "deleted_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        if len(self.data["deleted_history"]) > 100:
            self.data["deleted_history"] = self.data["deleted_history"][-100:]
        self.save()

    def update_gallery_skill(self, path, field, value):
        self._ensure_global()
        for s in self.data["global_skills"]:
            if s["path"] == path:
                s[field] = value
                self.save()
                return True
        return False

    def reorder_gallery_skill(self, from_idx, to_idx):
        self._ensure_global()
        skills = self.data["global_skills"]
        if 0 <= from_idx < len(skills) and 0 <= to_idx < len(skills):
            item = skills.pop(from_idx)
            skills.insert(to_idx, item)
            self.save()

    # ── Groups ─────────────────────────────────────
    def get_groups(self):
        self._ensure_global()
        return self.data["groups"]

    def add_group(self, name, icon="📁"):
        self._ensure_global()
        self.data["groups"].append({"name": name, "icon": icon, "skill_paths": []})
        self.save()

    def remove_group(self, idx):
        self._ensure_global()
        if 0 <= idx < len(self.data["groups"]):
            del self.data["groups"][idx]
            self.save()

    def update_group(self, idx, field, value):
        self._ensure_global()
        if 0 <= idx < len(self.data["groups"]):
            self.data["groups"][idx][field] = value
            self.save()

    def add_skill_to_group(self, group_idx, path):
        self._ensure_global()
        if 0 <= group_idx < len(self.data["groups"]):
            paths = self.data["groups"][group_idx]["skill_paths"]
            if path not in paths:
                paths.append(path)
                self.save()

    def remove_skill_from_group(self, group_idx, path):
        self._ensure_global()
        if 0 <= group_idx < len(self.data["groups"]):
            self.data["groups"][group_idx]["skill_paths"] = [
                p for p in self.data["groups"][group_idx]["skill_paths"] if p != path
            ]
            self.save()

    def reorder_group_skill(self, group_idx, from_idx, to_idx):
        self._ensure_global()
        if 0 <= group_idx < len(self.data["groups"]):
            paths = self.data["groups"][group_idx]["skill_paths"]
            if 0 <= from_idx < len(paths) and 0 <= to_idx < len(paths):
                item = paths.pop(from_idx)
                paths.insert(to_idx, item)
                self.save()


def configure_window(title, icon_path):
    """pywebview frameless 窗口后处理：修复任务栏最小化 + 图标。"""
    icon_path = os.path.abspath(icon_path)
    our_pid = ctypes.windll.kernel32.GetCurrentProcessId()
    found = []

    def enum_callback(hwnd, _lparam):
        pid = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == our_pid and ctypes.windll.user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    for _ in range(30):
        time.sleep(0.1)
        found.clear()
        ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_callback), 0)
        if found:
            break
    if not found:
        return
    hwnd = found[0]

    GWL_STYLE = -16
    GWL_EXSTYLE = -20
    WS_MINIMIZEBOX = 0x00020000
    WS_SYSMENU = 0x00080000
    WS_POPUP = 0x80000000
    WS_MAXIMIZEBOX = 0x00010000

    style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
    if style & WS_POPUP:
        style &= ~WS_POPUP
        style |= WS_MINIMIZEBOX | WS_SYSMENU | WS_MAXIMIZEBOX
    else:
        style |= WS_MINIMIZEBOX | WS_SYSMENU

    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, style)

    exstyle = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    exstyle |= 0x00040000
    exstyle &= ~0x00000080
    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, exstyle)

    ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0020)

    hicon = ctypes.windll.user32.LoadImageW(0, icon_path, 1, 0, 0, 0x00000010)
    if hicon:
        WM_SETICON = 0x0080
        ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 1, hicon)
        ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 0, hicon)


# ── API exposed to JavaScript ───────────────────────────
class Api:
    def __init__(self):
        self.manager = SkillManager()
        self._agent = self.manager.data["agents"][0]["id"]

    def get_state(self):
        return self.manager.get_state(self._agent)

    def switch_agent(self, agent_id):
        self._agent = agent_id
        return self.manager.get_state(agent_id)

    def add_skill(self, path):
        path = os.path.normpath(path)
        if not is_skill_dir(path):
            return {"error": self.t("err.invalid_skill")}
        self.manager.add_skill(self._agent, path)
        return self.manager.get_state(self._agent)

    def delete_skill(self, index):
        agent = self.manager._agent(self._agent)
        if agent and index < len(agent["skills"]):
            if agent["skills"][index].get("source") == "plugin":
                return {"error": self.t("info.plugin_skill")}
            self.manager.remove_skill(self._agent, index)
        return self.manager.get_state(self._agent)

    def add_plugin(self, path):
        path = os.path.normpath(path)
        if not os.path.isdir(path):
            return {"error": self.t("err.invalid_path")}
        self.manager.add_plugin(self._agent, path)
        return self.manager.get_state(self._agent)

    def delete_plugin(self, index):
        agent = self.manager._agent(self._agent)
        if agent and index < len(agent["plugins"]):
            self.manager.remove_plugin(self._agent, index)
        return self.manager.get_state(self._agent)

    def refresh_plugins(self):
        agent = self.manager._agent(self._agent)
        if agent:
            for plugin in agent["plugins"]:
                self.manager.refresh_plugin(self._agent, plugin["path"])
        return self.manager.get_state(self._agent)

    def set_language(self, lang):
        self.manager.language = lang
        return {"t": TR.get(lang, TR["en"]), "language": lang}

    def set_appearance(self, mode):
        self.manager.appearance_mode = mode
        return {"appearance_mode": mode}

    def get_translations(self, lang):
        return TR.get(lang, TR["en"])

    def open_in_explorer(self, path):
        open_explorer(path)

    # ── Icon file ────────────────────────────────────
    @staticmethod
    def _is_image_icon(value):
        return bool(value and any(value.lower().endswith(ext) for ext in ('.png', '.jpg', '.jpeg', '.gif', '.svg')))

    @staticmethod
    def _cleanup_icon(icon_value):
        """删除图标文件（仅图片路径，不删 emoji）。"""
        if Api._is_image_icon(icon_value):
            fpath = os.path.join(HERE, icon_value.replace("/", os.sep))
            try:
                os.remove(fpath)
            except OSError:
                pass

    def pick_icon_file(self):
        """打开文件对话框选图，复制到 icons/ 并返回相对路径。"""
        path = filedialog.askopenfilename(
            title="选择图标图片",
            filetypes=[("Image files", "*.png;*.jpg;*.jpeg;*.gif;*.svg"), ("All files", "*.*")],
        )
        if not path:
            return ""
        ext = os.path.splitext(path)[1].lower() or ".png"
        new_name = uuid.uuid4().hex[:12] + ext
        dest = os.path.join(ICONS_DIR, new_name)
        shutil.copy2(path, dest)
        return "icons/" + new_name

    def delete_icon_file(self, icon_path):
        Api._cleanup_icon(icon_path)

    # ── Agents ───────────────────────────────────────
    def get_agents(self):
        return self.manager.get_agents()

    def add_agent(self, name, icon="🧠"):
        return self.manager.add_agent(name, icon)

    def update_agent(self, agent_id, field, value):
        if field == "icon":
            agent = self.manager._agent(agent_id)
            if agent and agent.get("icon") != value:
                Api._cleanup_icon(agent.get("icon", ""))
        return self.manager.update_agent(agent_id, field, value)

    def remove_agent(self, agent_id):
        # 清除该 agent 的图片图标
        agent = self.manager._agent(agent_id)
        if agent:
            Api._cleanup_icon(agent.get("icon", ""))
        result = self.manager.remove_agent(agent_id)
        if isinstance(result, dict) and "error" in result:
            return {"error": self.t("err.last_agent")}
        if agent_id == self._agent:
            self._agent = self.manager.data["agents"][0]["id"]
        return result

    # ── Gallery ──────────────────────────────────────
    def get_gallery_state(self):
        skills = self.manager.get_gallery_skills()
        return {"skills": skills, "language": self.manager.language,
                "appearance_mode": self.manager.appearance_mode}

    def add_gallery_skill(self, path, description=""):
        if not os.path.isdir(path):
            return {"error": self.t("err.invalid_path")}
        self.manager.add_gallery_skill(path, description)
        return self.manager.get_gallery_skills()

    def remove_gallery_skill(self, path):
        # 清除图片图标
        self.manager._ensure_global()
        skill = next((s for s in self.manager.data["global_skills"] if s["path"] == path), None)
        if skill:
            Api._cleanup_icon(skill.get("icon", ""))
        self.manager.remove_gallery_skill(path)
        return self.manager.get_gallery_skills()

    def update_gallery_skill(self, path, field, value):
        # 更换图标时清除旧图片文件
        if field == "icon":
            self.manager._ensure_global()
            old = next((s for s in self.manager.data["global_skills"] if s["path"] == path), None)
            if old and old.get("icon") != value:
                Api._cleanup_icon(old.get("icon", ""))
        self.manager.update_gallery_skill(path, field, value)
        return self.manager.get_gallery_skills()

    def reorder_gallery_skill(self, from_idx, to_idx):
        self.manager.reorder_gallery_skill(from_idx, to_idx)
        return self.manager.get_gallery_skills()

    # ── Groups ──────────────────────────────────────
    def get_groups(self):
        return self.manager.get_groups()

    def add_group(self, name, icon):
        self.manager.add_group(name, icon)
        return self.manager.get_groups()

    def remove_group(self, idx):
        self.manager.remove_group(idx)
        return self.manager.get_groups()

    def update_group(self, idx, field, value):
        self.manager.update_group(idx, field, value)
        return self.manager.get_groups()

    def add_skill_to_group(self, group_idx, path):
        self.manager.add_skill_to_group(group_idx, path)

    def remove_skill_from_group(self, group_idx, path):
        self.manager.remove_skill_from_group(group_idx, path)

    def reorder_group_skill(self, group_idx, from_idx, to_idx):
        self.manager.reorder_group_skill(group_idx, from_idx, to_idx)

    def get_deleted_history(self):
        self.manager._ensure_global()
        return list(reversed(self.manager.data.get("deleted_history", [])))

    def minimize_window(self):
        webview.windows[0].minimize()

    def maximize_window(self):
        w = webview.windows[0]
        import datetime
        log_path = os.path.join(HERE, "max_log.txt")
        now = datetime.datetime.now().strftime("%H:%M:%S")
        if hasattr(w, '_is_maximized') and w._is_maximized:
            if hasattr(w, '_saved_rect') and w._saved_rect:
                x, y, ww, wh = w._saved_rect
                if sys.platform == 'win32':
                    import ctypes
                    hwnd = ctypes.windll.user32.FindWindowW(None, "Skill Manager")
                    if not hwnd: hwnd = ctypes.windll.user32.GetForegroundWindow()
                    if hwnd:
                        SWP_NOZORDER = 0x0004
                        ctypes.windll.user32.SetWindowPos(hwnd, 0, x, y, ww, wh, SWP_NOZORDER)
                else:
                    w.resize(ww, wh)
                    w.move(x, y)
                del w._saved_rect
            else:
                w.restore()
            w._is_maximized = False
            w.evaluate_js('document.querySelector(".win-ctrls button:nth-child(2)").innerHTML="&#xE922;"')
            return
        if sys.platform == 'win32':
            import ctypes
            from ctypes import wintypes
            # Try multiple methods to get the window handle
            hwnd = ctypes.windll.user32.FindWindowW(None, "Skill Manager")
            # Also try without title
            if not hwnd:
                hwnd = ctypes.windll.user32.GetForegroundWindow()
            if hwnd:
                # Save current rect before maximizing
                cr = wintypes.RECT()
                ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(cr))
                w._saved_rect = (cr.left, cr.top, cr.right - cr.left, cr.bottom - cr.top)
                # Get work area
                monitor = ctypes.windll.user32.MonitorFromWindow(hwnd, 2)
                class MONITORINFO(ctypes.Structure):
                    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
                mi_info = MONITORINFO()
                mi_info.cbSize = ctypes.sizeof(MONITORINFO)
                ctypes.windll.user32.GetMonitorInfoW(monitor, ctypes.byref(mi_info))
                rc = mi_info.rcWork
                HWND_TOP = 0
                SWP_NOZORDER = 0x0004
                SWP_SHOWWINDOW = 0x0040
                ctypes.windll.user32.SetWindowPos(hwnd, HWND_TOP, rc.left, rc.top,
                    rc.right - rc.left, rc.bottom - rc.top, SWP_NOZORDER | SWP_SHOWWINDOW)
                w._is_maximized = True
                w.evaluate_js('document.querySelector(".win-ctrls button:nth-child(2)").innerHTML="&#xE923;"')
                return
            else:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(f"[{now}] No hwnd found\n")
        w.maximize()
        w._is_maximized = True
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(f"[{now}] fallback w.maximize()\n")
        return

    def test_log(self):
        log_path = os.path.join(HERE, "max_log.txt")
        import datetime
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] test_log called OK\n")
        return "ok"

    def close_window(self):
        webview.windows[0].destroy()

    def t(self, key):
        return TR.get(self.manager.language, TR["en"]).get(key, key)


def load_html():
    base = sys._MEIPASS if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
    html_path = os.path.join(base, "index.html")
    with open(html_path, "r", encoding="utf-8") as f:
        return f.read()

def html_url():
    base = sys._MEIPASS if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
    return "file:///" + os.path.join(base, "index.html").replace("\\", "/")


def get_center(win_w, win_h):
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    root.destroy()
    return (screen_w - win_w) // 2, (screen_h - win_h) // 2


if __name__ == "__main__":
    W, H = 1400, 900
    x, y = get_center(W, H)
    api = Api()
    window = webview.create_window(
        title="Skill Manager",
        url=html_url(),
        js_api=api,
        width=W, height=H,
        x=x, y=y,
        min_size=(900, 560),
        frameless=True,
        resizable=True,
    )
    threading.Thread(target=configure_window, args=("Skill Manager", ICON_FILE), daemon=True).start()

    # Enable resize on frameless window by patching window style
    def enable_resize():
        import time, ctypes
        time.sleep(0.5)
        for _ in range(20):
            hwnd = ctypes.windll.user32.FindWindowW(None, "Skill Manager")
            if hwnd:
                GWL_STYLE = -16
                WS_THICKFRAME = 0x00040000
                style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
                ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, style | WS_THICKFRAME)
                SWP_FRAMECHANGED = 0x0020
                ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0,
                    SWP_FRAMECHANGED | 0x0002 | 0x0001)  # SWP_NOMOVE | SWP_NOSIZE
                break
            time.sleep(0.3)

    threading.Thread(target=enable_resize, daemon=True).start()
    webview.start()
