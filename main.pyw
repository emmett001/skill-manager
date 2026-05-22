import json
import os
import subprocess
import sys
import customtkinter as ctk
from tkinter import messagebox

# ── Config ──────────────────────────────────────────────
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

# ── Theme ───────────────────────────────────────────────
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

SIDEBAR_W = 170
ITEM_H = 44
ACCENT = "#3B8ED0"
BG_MAIN = "#1E1E1E"
BG_CARD = "#252525"
BG_HOVER = "#2D2D2D"
TEXT_PRIMARY = "#E4E4E7"
TEXT_SECONDARY = "#8A8A8E"
BORDER = "#3A3A3A"

TR = {
    "en": {
        "title": "Skill Manager",
        "nav.claude": "Claude Code",
        "nav.hermes": "Hermes",
        "nav.settings": "Settings",
        "skills": "Skills",
        "plugins": "Plugins",
        "col.name": "Name",
        "col.path": "Path",
        "col.src": "Source",
        "src.manual": "Manual",
        "src.plugin": "Plugin",
        "add_skill": "+ Add Skill",
        "delete": "Delete",
        "add_plugin": "+ Add Plugin",
        "refresh": "Refresh",
        "settings": "Settings",
        "dlg.add_skill": "Add Skill",
        "dlg.add_skill_prompt": "Paste skill directory path:",
        "dlg.add_plugin": "Add Plugin",
        "dlg.add_plugin_prompt": "Paste plugin directory path:",
        "err.invalid_skill": "Invalid Skill",
        "err.invalid_skill_msg": "Not a valid skill directory (missing SKILL.md):",
        "err.invalid_path": "Invalid Path",
        "err.invalid_path_msg": "Not a valid directory:",
        "info.plugin_skill": "This skill is from a plugin. Remove the plugin to delete it.",
        "confirm.del_plugin": "Remove this plugin and all its discovered skills?",
        "settings.title": "Settings",
        "settings.language": "Language",
        "settings.save": "Save",
        "settings.cancel": "Cancel",
    },
    "zh": {
        "title": "Skill 管理器",
        "nav.claude": "Claude Code",
        "nav.hermes": "Hermes",
        "nav.settings": "设置",
        "skills": "Skills",
        "plugins": "Plugins",
        "col.name": "名称",
        "col.path": "路径",
        "col.src": "来源",
        "src.manual": "手动",
        "src.plugin": "插件",
        "add_skill": "+ 添加 Skill",
        "delete": "删除",
        "add_plugin": "+ 添加 Plugin",
        "refresh": "刷新",
        "settings": "设置",
        "dlg.add_skill": "添加 Skill",
        "dlg.add_skill_prompt": "粘贴 skill 目录路径:",
        "dlg.add_plugin": "添加 Plugin",
        "dlg.add_plugin_prompt": "粘贴 plugin 目录路径:",
        "err.invalid_skill": "无效 Skill",
        "err.invalid_skill_msg": "不是有效的 skill 目录（缺少 SKILL.md）:",
        "err.invalid_path": "无效路径",
        "err.invalid_path_msg": "不是有效的目录:",
        "info.plugin_skill": "此 skill 来自插件，请删除对应插件来移除它。",
        "confirm.del_plugin": "确认删除此插件及其发现的所有 skill？",
        "settings.title": "设置",
        "settings.language": "语言",
        "settings.save": "保存",
        "settings.cancel": "取消",
    },
}


# ── Utilities ───────────────────────────────────────────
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


# ── Data Model ──────────────────────────────────────────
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

    def get_skills(self, agent):
        return self.data[agent]["skills"]

    def get_plugins(self, agent):
        return self.data[agent]["plugins"]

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
                "name": skill["name"],
                "path": skill["path"],
                "source": "plugin",
                "plugin_path": plugin_path,
            })


# ── List Item Widgets ───────────────────────────────────
class SkillItem(ctk.CTkFrame):
    def __init__(self, parent, skill, app, manager, agent):
        super().__init__(parent, fg_color=BG_CARD, corner_radius=6, height=ITEM_H)
        self.skill = skill
        self.path = skill["path"]
        self.app = app
        self.manager = manager
        self.agent = agent
        self.pack(fill="x", padx=2, pady=1)
        self.pack_propagate(False)

        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=10, pady=4)

        name_text = skill["name"]
        path_text = skill["path"]
        if len(path_text) > 60:
            path_text = "..." + path_text[-57:]

        name_lbl = ctk.CTkLabel(inner, text=name_text, font=ctk.CTkFont(size=13, weight="bold"),
                                text_color=TEXT_PRIMARY, anchor="w")
        name_lbl.pack(side="left", padx=(0, 10))

        path_lbl = ctk.CTkLabel(inner, text=path_text, font=ctk.CTkFont(size=11),
                                text_color=TEXT_SECONDARY, anchor="w")
        path_lbl.pack(side="left", fill="x", expand=True)

        t = app.t
        src_text = t("src.plugin") if skill.get("source") == "plugin" else t("src.manual")
        src_color = ACCENT if skill.get("source") == "plugin" else TEXT_SECONDARY
        src_lbl = ctk.CTkLabel(inner, text=src_text, font=ctk.CTkFont(size=10),
                               text_color=src_color, anchor="e")
        src_lbl.pack(side="right", padx=(10, 0))

        # Hover + click
        for w in (self, inner, name_lbl, path_lbl, src_lbl):
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)
            w.bind("<Double-1>", self._on_double)

    def _on_enter(self, e):
        self.configure(fg_color=BG_HOVER)

    def _on_leave(self, e):
        self.configure(fg_color=BG_CARD)

    def _on_double(self, e):
        open_explorer(self.path)


class PluginItem(ctk.CTkFrame):
    def __init__(self, parent, plugin, app, manager, agent):
        super().__init__(parent, fg_color=BG_CARD, corner_radius=6, height=ITEM_H)
        self.plugin = plugin
        self.path = plugin["path"]
        self.app = app
        self.manager = manager
        self.agent = agent
        self.pack(fill="x", padx=2, pady=1)
        self.pack_propagate(False)

        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=10, pady=4)

        name_text = plugin["name"]
        path_text = plugin["path"]
        if len(path_text) > 70:
            path_text = "..." + path_text[-67:]

        name_lbl = ctk.CTkLabel(inner, text=name_text, font=ctk.CTkFont(size=13, weight="bold"),
                                text_color=TEXT_PRIMARY, anchor="w")
        name_lbl.pack(side="left", padx=(0, 10))

        path_lbl = ctk.CTkLabel(inner, text=path_text, font=ctk.CTkFont(size=11),
                                text_color=TEXT_SECONDARY, anchor="w")
        path_lbl.pack(side="left", fill="x", expand=True)

        for w in (self, inner, name_lbl, path_lbl):
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)
            w.bind("<Double-1>", self._on_double)

    def _on_enter(self, e):
        self.configure(fg_color=BG_HOVER)

    def _on_leave(self, e):
        self.configure(fg_color=BG_CARD)

    def _on_double(self, e):
        open_explorer(self.path)


# ── Dialogs ─────────────────────────────────────────────
class PathInputDialog(ctk.CTkToplevel):
    """Custom path input dialog with dark styling."""
    def __init__(self, parent, title, prompt):
        super().__init__(parent)
        self.title(title)
        self.result = None
        self.geometry("500x150")
        self.resizable(False, False)
        self.after(200, self.lift)

        ctk.CTkLabel(self, text=prompt, font=ctk.CTkFont(size=13),
                     text_color=TEXT_PRIMARY).pack(padx=20, pady=(16, 6), anchor="w")
        self.entry = ctk.CTkEntry(self, placeholder_text="C:\\Users\\...")
        self.entry.pack(padx=20, pady=(0, 12), fill="x")
        self.entry.focus_set()

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(padx=20, pady=(0, 16), fill="x")
        ctk.CTkButton(btn_frame, text="Cancel", fg_color="transparent", border_width=1,
                      border_color=BORDER, text_color=TEXT_PRIMARY, width=80,
                      command=self.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_frame, text="OK", width=80,
                      command=self._ok).pack(side="right")

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())

    def _ok(self):
        path = self.entry.get().strip().strip('"')
        if path:
            self.result = path
        self.destroy()


class SettingsDialog(ctk.CTkToplevel):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.t = app.t
        self.title(self.t("settings.title"))
        self.geometry("300x160")
        self.resizable(False, False)
        self.after(200, self.lift)

        ctk.CTkLabel(self, text=self.t("settings.language"),
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=TEXT_PRIMARY).pack(padx=20, pady=(16, 10), anchor="w")

        self.lang_var = ctk.StringVar(value=app.manager.language)
        lang_frame = ctk.CTkFrame(self, fg_color="transparent")
        lang_frame.pack(padx=20, fill="x")
        ctk.CTkRadioButton(lang_frame, text="English", variable=self.lang_var,
                           value="en").pack(anchor="w", pady=2)
        ctk.CTkRadioButton(lang_frame, text="中文", variable=self.lang_var,
                           value="zh").pack(anchor="w", pady=2)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(padx=20, pady=(14, 16), fill="x")
        ctk.CTkButton(btn_frame, text=self.t("settings.cancel"), fg_color="transparent",
                      border_width=1, border_color=BORDER, text_color=TEXT_PRIMARY,
                      width=80, command=self.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_frame, text=self.t("settings.save"), width=80,
                      command=self._save).pack(side="right")

    def _save(self):
        if self.lang_var.get() != self.app.manager.language:
            self.app.manager.language = self.lang_var.get()
            self.app.rebuild()
        self.destroy()


# ── Content Panel (Skills + Plugins for one agent) ──────
class ContentPanel(ctk.CTkFrame):
    def __init__(self, parent, agent, manager, app):
        super().__init__(parent, fg_color="transparent")
        self.agent = agent
        self.manager = manager
        self.app = app
        self.selected_skill_idx = None
        self.selected_plugin_idx = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build()

    def t(self, key):
        return self.app.t(key)

    def _build(self):
        for w in self.winfo_children():
            w.destroy()

        t = self.app.t

        # ── Header ──
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(12, 6))

        agent_names = {"claude": t("nav.claude"), "hermes": t("nav.hermes")}
        ctk.CTkLabel(header, text=agent_names[self.agent],
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=TEXT_PRIMARY).pack(side="left")

        # info label
        skills = self.manager.get_skills(self.agent)
        plugins = self.manager.get_plugins(self.agent)
        info_text = f"{len(skills)} skills · {len(plugins)} plugins"
        ctk.CTkLabel(header, text=info_text, font=ctk.CTkFont(size=12),
                     text_color=TEXT_SECONDARY).pack(side="left", padx=12)

        # ── Skills Section ──
        skill_section = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=10)
        skill_section.grid(row=1, column=0, sticky="nsew", padx=(12, 6), pady=(0, 12))
        skill_section.grid_columnconfigure(0, weight=1)
        skill_section.grid_rowconfigure(0, weight=0)
        skill_section.grid_rowconfigure(1, weight=1)
        skill_section.grid_rowconfigure(2, weight=0)

        skill_header = ctk.CTkFrame(skill_section, fg_color="transparent")
        skill_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        ctk.CTkLabel(skill_header, text=t("skills"), font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=TEXT_PRIMARY).pack(side="left")

        self.skill_list = ctk.CTkScrollableFrame(skill_section, fg_color="transparent")
        self.skill_list.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)

        skill_btns = ctk.CTkFrame(skill_section, fg_color="transparent")
        skill_btns.grid(row=2, column=0, sticky="ew", padx=12, pady=(4, 10))
        ctk.CTkButton(skill_btns, text=t("add_skill"), width=120, height=30,
                      command=self._add_skill).pack(side="left", padx=(0, 6))
        ctk.CTkButton(skill_btns, text=t("delete"), width=70, height=30,
                      fg_color="transparent", border_width=1, border_color=BORDER,
                      text_color=TEXT_PRIMARY, command=self._delete_skill).pack(side="left")

        # ── Plugins Section ──
        plugin_section = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=10)
        plugin_section.grid(row=1, column=1, sticky="nsew", padx=(6, 12), pady=(0, 12))
        plugin_section.grid_columnconfigure(0, weight=1)
        plugin_section.grid_rowconfigure(0, weight=0)
        plugin_section.grid_rowconfigure(1, weight=1)
        plugin_section.grid_rowconfigure(2, weight=0)

        plugin_header = ctk.CTkFrame(plugin_section, fg_color="transparent")
        plugin_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        ctk.CTkLabel(plugin_header, text=t("plugins"), font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=TEXT_PRIMARY).pack(side="left")

        self.plugin_list = ctk.CTkScrollableFrame(plugin_section, fg_color="transparent")
        self.plugin_list.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)

        plugin_btns = ctk.CTkFrame(plugin_section, fg_color="transparent")
        plugin_btns.grid(row=2, column=0, sticky="ew", padx=12, pady=(4, 10))
        ctk.CTkButton(plugin_btns, text=t("add_plugin"), width=120, height=30,
                      command=self._add_plugin).pack(side="left", padx=(0, 6))
        ctk.CTkButton(plugin_btns, text=t("delete"), width=70, height=30,
                      fg_color="transparent", border_width=1, border_color=BORDER,
                      text_color=TEXT_PRIMARY, command=self._delete_plugin).pack(side="left", padx=(0, 6))
        ctk.CTkButton(plugin_btns, text=t("refresh"), width=70, height=30,
                      fg_color="transparent", border_width=1, border_color=BORDER,
                      text_color=TEXT_PRIMARY, command=self._refresh_plugins).pack(side="left")

        self._populate()

    def _populate(self):
        for w in self.skill_list.winfo_children():
            w.destroy()
        for w in self.plugin_list.winfo_children():
            w.destroy()

        for skill in self.manager.get_skills(self.agent):
            SkillItem(self.skill_list, skill, self.app, self.manager, self.agent)

        for plugin in self.manager.get_plugins(self.agent):
            PluginItem(self.plugin_list, plugin, self.app, self.manager, self.agent)

    def _add_skill(self):
        t = self.app.t
        dlg = PathInputDialog(self, t("dlg.add_skill"), t("dlg.add_skill_prompt"))
        self.wait_window(dlg)
        if dlg.result:
            path = os.path.normpath(dlg.result)
            if not is_skill_dir(path):
                messagebox.showwarning(t("err.invalid_skill"),
                                       f"{t('err.invalid_skill_msg')}\n{path}")
                return
            self.manager.add_skill(self.agent, path)
            self._populate()

    def _delete_skill(self):
        t = self.app.t
        skills = self.manager.get_skills(self.agent)
        skill_items = [w for w in self.skill_list.winfo_children() if isinstance(w, SkillItem)]
        for i, item in enumerate(skill_items):
            if item.cget("fg_color") == BG_HOVER:
                if skills[i].get("source") == "plugin":
                    messagebox.showinfo("Info", t("info.plugin_skill"))
                    return
                self.manager.remove_skill(self.agent, i)
                self._populate()
                return
        messagebox.showinfo("Info", "Select a skill first (hover over it).")

    def _add_plugin(self):
        t = self.app.t
        dlg = PathInputDialog(self, t("dlg.add_plugin"), t("dlg.add_plugin_prompt"))
        self.wait_window(dlg)
        if dlg.result:
            path = os.path.normpath(dlg.result)
            if not os.path.isdir(path):
                messagebox.showwarning(t("err.invalid_path"),
                                       f"{t('err.invalid_path_msg')}\n{path}")
                return
            self.manager.add_plugin(self.agent, path)
            self._populate()

    def _delete_plugin(self):
        t = self.app.t
        plugins = self.manager.get_plugins(self.agent)
        plugin_items = [w for w in self.plugin_list.winfo_children() if isinstance(w, PluginItem)]
        for i, item in enumerate(plugin_items):
            if item.cget("fg_color") == BG_HOVER:
                if messagebox.askyesno("Confirm", t("confirm.del_plugin")):
                    self.manager.remove_plugin(self.agent, i)
                    self._populate()
                return
        messagebox.showinfo("Info", "Select a plugin first (hover over it).")

    def _refresh_plugins(self):
        for plugin in self.manager.get_plugins(self.agent):
            self.manager.refresh_plugin(self.agent, plugin["path"])
        self._populate()

    def refresh(self):
        self._build()


# ── Main App ────────────────────────────────────────────
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.manager = SkillManager()
        self.title("Skill Manager")
        self.geometry("900x540")
        self.minsize(800, 420)
        self.configure(fg_color=BG_MAIN)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build()

    def t(self, key):
        return TR.get(self.manager.language, TR["en"]).get(key, key)

    def _build(self):
        for w in self.winfo_children():
            w.destroy()

        t = self.t

        # ── Sidebar ──
        sidebar = ctk.CTkFrame(self, width=SIDEBAR_W, corner_radius=0, fg_color=BG_CARD)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)

        ctk.CTkLabel(sidebar, text="Skill Manager",
                     font=ctk.CTkFont(size=15, weight="bold"),
                     text_color=TEXT_PRIMARY).pack(pady=(20, 24))

        nav_agents = [
            ("claude", t("nav.claude")),
            ("hermes", t("nav.hermes")),
        ]

        self.nav_btns = {}
        for key, label in nav_agents:
            is_active = (key == self._current_agent())
            btn = ctk.CTkButton(
                sidebar, text=label, width=SIDEBAR_W - 20, height=36,
                corner_radius=8, anchor="w",
                fg_color=ACCENT if is_active else "transparent",
                hover_color=BG_HOVER,
                text_color=TEXT_PRIMARY,
                font=ctk.CTkFont(size=13),
                command=lambda k=key: self._switch_agent(k),
            )
            btn.pack(pady=2)
            self.nav_btns[key] = btn

        # separator
        sep = ctk.CTkFrame(sidebar, height=1, fg_color=BORDER)
        sep.pack(fill="x", padx=16, pady=(20, 8))

        btn_settings = ctk.CTkButton(
            sidebar, text=t("nav.settings"), width=SIDEBAR_W - 20, height=36,
            corner_radius=8, anchor="w",
            fg_color="transparent", hover_color=BG_HOVER,
            text_color=TEXT_SECONDARY,
            font=ctk.CTkFont(size=13),
            command=self._open_settings,
        )
        btn_settings.pack(pady=2)

        # ── Content area ──
        self.content_frame = ctk.CTkFrame(self, fg_color=BG_MAIN)
        self.content_frame.grid(row=0, column=1, sticky="nsew")
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)

        self.panels = {}
        for agent in ("claude", "hermes"):
            panel = ContentPanel(self.content_frame, agent, self.manager, self)
            panel.grid(row=0, column=0, sticky="nsew")
            self.panels[agent] = panel

        self._show_panel(self._current_agent())

    def _current_agent(self):
        if hasattr(self, '_agent'):
            return self._agent
        return "claude"

    def _show_panel(self, agent):
        self._agent = agent
        for a, panel in self.panels.items():
            if a == agent:
                panel.lift()
                panel.refresh()
            else:
                panel.lower()
        for key, btn in self.nav_btns.items():
            if key == agent:
                btn.configure(fg_color=ACCENT)
            else:
                btn.configure(fg_color="transparent")

    def _switch_agent(self, agent):
        self._show_panel(agent)

    def _open_settings(self):
        SettingsDialog(self, self)

    def rebuild(self):
        current = self._current_agent()
        self._build()
        self._show_panel(current)


if __name__ == "__main__":
    app = App()
    app.mainloop()
