#!/usr/bin/env python3
"""MCP stdio server for Skill Manager — operates on the same config.json as the desktop app."""

import json, os, sys, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(HERE, "config.json")


def load():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"claude": {"skills": [], "plugins": []}, "hermes": {"skills": [], "plugins": []}}


def save(data):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def is_skill_dir(path):
    return os.path.isdir(path) and os.path.isfile(os.path.join(path, "SKILL.md"))


def scan_plugin(plugin_path):
    skills = []
    if os.path.isdir(plugin_path):
        for entry in os.listdir(plugin_path):
            full = os.path.join(plugin_path, entry)
            if is_skill_dir(full):
                skills.append({"name": entry, "path": full})
    return skills


# ── Tool implementations ──

def list_skills(agent="claude"):
    data = load()
    return data.get(agent, {}).get("skills", [])


def add_skill(agent, path):
    path = os.path.normpath(path)
    if not is_skill_dir(path):
        return {"error": f"Invalid skill directory: {path}"}
    data = load()
    name = os.path.basename(path)
    data.setdefault(agent, {}).setdefault("skills", [])
    # Prevent duplicates
    if any(s["path"] == path for s in data[agent]["skills"]):
        return {"status": "already_exists", "name": name}
    data[agent]["skills"].append({"name": name, "path": path, "source": "manual"})
    save(data)
    return {"status": "added", "name": name}


def remove_skill(agent, name_or_path):
    data = load()
    skills = data.get(agent, {}).get("skills", [])
    match = next((s for s in skills if s["name"] == name_or_path or s["path"] == name_or_path), None)
    if not match:
        return {"error": f"Skill not found: {name_or_path}"}
    skills.remove(match)
    save(data)
    return {"status": "removed", "name": match["name"]}


def list_plugins(agent="claude"):
    data = load()
    return data.get(agent, {}).get("plugins", [])


def add_plugin(agent, path):
    path = os.path.normpath(path)
    if not os.path.isdir(path):
        return {"error": f"Invalid directory: {path}"}
    data = load()
    name = os.path.basename(path)
    data.setdefault(agent, {}).setdefault("plugins", [])
    if any(p["path"] == path for p in data[agent]["plugins"]):
        return {"status": "already_exists", "name": name}
    data[agent]["plugins"].append({"name": name, "path": path})
    # Auto-sync skills
    discovered = scan_plugin(path)
    data[agent].setdefault("skills", [])
    for d in discovered:
        if not any(s["path"] == d["path"] for s in data[agent]["skills"]):
            data[agent]["skills"].append({"name": d["name"], "path": d["path"], "source": "plugin", "plugin_path": path})
    save(data)
    return {"status": "added", "name": name, "skills_found": len(discovered)}


def remove_plugin(agent, name_or_path):
    data = load()
    plugins = data.get(agent, {}).get("plugins", [])
    match = next((p for p in plugins if p["name"] == name_or_path or p["path"] == name_or_path), None)
    if not match:
        return {"error": f"Plugin not found: {name_or_path}"}
    plugins.remove(match)
    # Remove associated plugin skills
    data[agent]["skills"] = [s for s in data[agent].get("skills", [])
                             if s.get("plugin_path") != match["path"]]
    save(data)
    return {"status": "removed", "name": match["name"]}


def get_gallery():
    data = load()
    # Sync global skills from agents
    data.setdefault("global_skills", [])
    existing = {s["path"] for s in data["global_skills"]}
    for agent in ("claude", "hermes"):
        for s in data.get(agent, {}).get("skills", []):
            if s["path"] not in existing:
                data["global_skills"].append({
                    "name": s["name"], "path": s["path"],
                    "description": "", "icon": "", "agents": [agent],
                })
                existing.add(s["path"])
            else:
                for gs in data["global_skills"]:
                    if gs["path"] == s["path"] and agent not in gs.get("agents", []):
                        gs.setdefault("agents", []).append(agent)
    save(data)
    return data.get("global_skills", [])


def add_to_gallery(path, description=""):
    path = os.path.normpath(path)
    data = load()
    data.setdefault("global_skills", [])
    name = os.path.basename(path)
    for s in data["global_skills"]:
        if s["path"] == path:
            s["description"] = description or s["description"]
            save(data)
            return {"status": "updated", "name": name}
    data["global_skills"].append({"name": name, "path": path, "description": description, "icon": "", "agents": []})
    data.setdefault("removed_paths", {}).pop(path, None)
    save(data)
    return {"status": "added", "name": name}


def list_groups():
    data = load()
    return data.get("groups", [])


def open_explorer(path):
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])
    return {"status": "opened"}


# ── Tool registry ──
TOOLS = [
    {"name": "list_skills", "description": "List all skills for an agent (claude or hermes)",
     "inputSchema": {"type": "object", "properties": {"agent": {"type": "string", "enum": ["claude", "hermes"], "default": "claude"}}}},

    {"name": "add_skill", "description": "Add a skill to an agent by directory path",
     "inputSchema": {"type": "object", "required": ["agent", "path"], "properties": {"agent": {"type": "string", "enum": ["claude", "hermes"]}, "path": {"type": "string"}}}},

    {"name": "remove_skill", "description": "Remove a skill from an agent by name or path",
     "inputSchema": {"type": "object", "required": ["agent", "name_or_path"], "properties": {"agent": {"type": "string", "enum": ["claude", "hermes"]}, "name_or_path": {"type": "string"}}}},

    {"name": "list_plugins", "description": "List all plugins for an agent",
     "inputSchema": {"type": "object", "properties": {"agent": {"type": "string", "enum": ["claude", "hermes"], "default": "claude"}}}},

    {"name": "add_plugin", "description": "Add a plugin directory to an agent and auto-scan for skills",
     "inputSchema": {"type": "object", "required": ["agent", "path"], "properties": {"agent": {"type": "string", "enum": ["claude", "hermes"]}, "path": {"type": "string"}}}},

    {"name": "remove_plugin", "description": "Remove a plugin from an agent by name or path",
     "inputSchema": {"type": "object", "required": ["agent", "name_or_path"], "properties": {"agent": {"type": "string", "enum": ["claude", "hermes"]}, "name_or_path": {"type": "string"}}}},

    {"name": "get_gallery", "description": "Get all skills in the gallery overview (deduplicated across agents)",
     "inputSchema": {"type": "object", "properties": {}}},

    {"name": "add_to_gallery", "description": "Add a skill to the gallery by path, with optional description",
     "inputSchema": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}, "description": {"type": "string"}}}},

    {"name": "list_groups", "description": "List all custom groups in the gallery",
     "inputSchema": {"type": "object", "properties": {}}},

    {"name": "open_explorer", "description": "Open a skill directory in system file explorer",
     "inputSchema": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}}}},
]


def handle_request(req):
    method = req.get("method")
    rpc_id = req.get("id")

    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rpc_id,
                "result": {"protocolVersion": "2024-11-05", "serverInfo": {"name": "skill-manager", "version": "1.0"}, "capabilities": {"tools": {}}}}

    if method == "notifications/initialized":
        return None

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        tool_name = req["params"]["name"]
        args = req["params"].get("arguments", {})
        fn = globals().get(tool_name)
        if not fn:
            result = {"error": f"Unknown tool: {tool_name}"}
        else:
            try:
                result = fn(**args)
            except Exception as e:
                result = {"error": str(e)}
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=2)}]}}


if __name__ == "__main__":
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            req = json.loads(line)
            resp = handle_request(req)
            if resp:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
        except json.JSONDecodeError:
            continue
        except KeyboardInterrupt:
            break
