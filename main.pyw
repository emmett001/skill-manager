#!python3.11
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
import webview

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(HERE, "config.json")
ICON_FILE = os.path.join(HERE, "favicon.ico")

TR = {
    "en": {
        "title": "Skill Manager",
        "nav.claude": "Claude Code", "nav.hermes": "Hermes", "nav.settings": "Settings",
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
        "confirm.del_plugin": "Remove this plugin and all its discovered skills?",
        "info.plugin_skill": "This skill is from a plugin. Remove the plugin to delete it.",
    },
    "zh": {
        "title": "Skill 管理器",
        "nav.claude": "Claude Code", "nav.hermes": "Hermes", "nav.settings": "设置",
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
        "confirm.del_plugin": "确认删除此插件及其发现的所有 skill？",
        "info.plugin_skill": "此 skill 来自插件，请删除对应插件来移除它。",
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


class SkillManager:
    def __init__(self):
        self.data = self._load()

    def _default(self):
        return {"claude": {"skills": [], "plugins": []}, "hermes": {"skills": [], "plugins": []}}

    def _load(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            data = self._default()
        for agent in ("claude", "hermes"):
            data.setdefault(agent, {"skills": [], "plugins": []})
            data[agent].setdefault("skills", [])
            data[agent].setdefault("plugins", [])
        data.setdefault("language", "en")
        data.setdefault("appearance_mode", "Light")
        return data

    def save(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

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

    def get_state(self, agent):
        return {
            "agent": agent,
            "skills": self.data[agent]["skills"],
            "plugins": self.data[agent]["plugins"],
            "language": self.language,
            "appearance_mode": self.appearance_mode,
        }

    def add_skill(self, agent, path, source="manual", plugin_path=None):
        path = os.path.normpath(path)
        name = os.path.basename(path)
        skill = {"name": name, "path": path, "source": source}
        if plugin_path:
            skill["plugin_path"] = plugin_path
        self.data[agent]["skills"].append(skill)
        self.save()

    def remove_skill(self, agent, index):
        del self.data[agent]["skills"][index]
        self.save()

    def add_plugin(self, agent, path):
        path = os.path.normpath(path)
        name = os.path.basename(path)
        self.data[agent]["plugins"].append({"name": name, "path": path})
        self._sync_plugin_skills(agent, path)
        self.save()

    def remove_plugin(self, agent, index):
        plugin_path = self.data[agent]["plugins"][index]["path"]
        del self.data[agent]["plugins"][index]
        self.data[agent]["skills"] = [
            s for s in self.data[agent]["skills"]
            if s.get("source") != "plugin" or s.get("plugin_path") != plugin_path
        ]
        self.save()

    def refresh_plugin(self, agent, plugin_path):
        self.data[agent]["skills"] = [
            s for s in self.data[agent]["skills"]
            if not (s.get("source") == "plugin" and s.get("plugin_path") == plugin_path)
        ]
        self._sync_plugin_skills(agent, plugin_path)
        self.save()

    def _sync_plugin_skills(self, agent, plugin_path):
        discovered = scan_plugin_for_skills(plugin_path)
        for skill in discovered:
            self.data[agent]["skills"].append({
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
        """Auto-add skills from all agents into global_skills, skipping user-removed ones."""
        self._ensure_global()
        removed = self.data["removed_paths"]
        existing = {s["path"] for s in self.data["global_skills"]}
        for agent in ("claude", "hermes"):
            for s in self.data[agent]["skills"]:
                if s["path"] in removed:
                    continue
                if s["path"] not in existing:
                    self.data["global_skills"].append({
                        "name": s["name"], "path": s["path"],
                        "description": "", "icon": "",
                        "agents": [agent],
                    })
                    existing.add(s["path"])
                else:
                    for gs in self.data["global_skills"]:
                        if gs["path"] == s["path"] and agent not in gs.get("agents", []):
                            gs.setdefault("agents", []).append(agent)

    def get_gallery_skills(self):
        self._ensure_global()
        self._sync_gallery()
        self.save()
        return self.data["global_skills"]

    def add_gallery_skill(self, path, description=""):
        path = os.path.normpath(path)
        name = os.path.basename(path)
        self._ensure_global()
        # Restore from removed_paths if previously deleted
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
        # Record deletion history
        self.data["deleted_history"].append({
            "name": skill["name"] if skill else os.path.basename(path),
            "path": path,
            "deleted_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        # Keep last 100 entries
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


def set_window_icon(title, icon_path):
    """在 pywebview 窗口创建后设置任务栏图标（Windows）。"""
    icon_path = os.path.abspath(icon_path)
    for _ in range(30):  # 最多等待 3 秒
        time.sleep(0.1)
        hwnd = ctypes.windll.user32.FindWindowW(None, title)
        if hwnd:
            break
    else:
        return
    # IMAGE_ICON=1, LR_LOADFROMFILE=0x10
    hicon = ctypes.windll.user32.LoadImageW(0, icon_path, 1, 0, 0, 0x00000010)
    if hicon:
        WM_SETICON = 0x0080
        ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 1, hicon)   # ICON_BIG
        ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 0, hicon)   # ICON_SMALL


# ── API exposed to JavaScript ───────────────────────────
class Api:
    def __init__(self):
        self.manager = SkillManager()
        self._agent = "claude"

    def get_state(self):
        return self.manager.get_state(self._agent)

    def switch_agent(self, agent):
        self._agent = agent
        return self.manager.get_state(agent)

    def add_skill(self, path):
        path = os.path.normpath(path)
        if not is_skill_dir(path):
            return {"error": self.t("err.invalid_skill")}
        self.manager.add_skill(self._agent, path)
        return self.manager.get_state(self._agent)

    def delete_skill(self, index):
        skills = self.manager.data[self._agent]["skills"]
        if index < len(skills):
            if skills[index].get("source") == "plugin":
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
        plugins = self.manager.data[self._agent]["plugins"]
        if index < len(plugins):
            self.manager.remove_plugin(self._agent, index)
        return self.manager.get_state(self._agent)

    def refresh_plugins(self):
        for plugin in self.manager.data[self._agent]["plugins"]:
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
        self.manager.remove_gallery_skill(path)
        return self.manager.get_gallery_skills()

    def update_gallery_skill(self, path, field, value):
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
        if hasattr(w, 'is_maximized') and w.is_maximized():
            w.restore()
        else:
            w.maximize()

    def close_window(self):
        webview.windows[0].destroy()

    def t(self, key):
        return TR.get(self.manager.language, TR["en"]).get(key, key)


def load_html():
    html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    with open(html_path, "r", encoding="utf-8") as f:
        return f.read()


def get_center(win_w, win_h):
    """Return (x, y) to center a window of size win_w × win_h on the primary monitor."""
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
        html=load_html(),
        js_api=api,
        width=W, height=H,
        x=x, y=y,
        min_size=(900, 560),
        frameless=True,
    )
    threading.Thread(target=set_window_icon, args=("Skill Manager", ICON_FILE), daemon=True).start()
    webview.start()
