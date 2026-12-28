"""Account metadata import. Filename and streaming logic adapted from the handoff."""
import io
import json
import re
import stat
import zipfile

from scan import source, add, clean
from inspection import message, result

def identify(rel):
    parts = rel.replace("\\", "/").lower().split("/")
    if ".." in parts or "" in parts or any(s.startswith(".") for s in parts):
        return None
    name = parts[-1].replace("-", "_")
    match = re.fullmatch(r"(?:(codex|chatgpt)(?:_cloud)?_)?"
                         r"(conversations|chats|projects|tasks|threads|gizmos)"
                         r"(?:_(?:part_?)?[0-9]+)?\.(jsonl?)", name)
    if not match:
        return None
    prefix, what, ext = match.groups()
    codex = prefix == "codex" or any(
        d in ("codex", "codex-cloud", "codex_cloud") for d in parts[:-1])
    if what in ("threads", "tasks") and not codex:
        return None  # Generic tasks can be scheduled ChatGPT tasks or unrelated data.
    return ("Codex" if codex else "ChatGPT", what, ext)

def entries(stream, what, ext):
    # Standard conversation exports have a top-level array. Grow the read
    # size geometrically only when one record spans the current buffer.
    if ext == "jsonl":
        while line := stream.readline(128 * 1024 * 1024):
            if line.strip():
                try:
                    yield json.loads(line)
                except (ValueError, RecursionError):
                    yield None
        return
    buf = stream.read(65536).lstrip()
    while not buf:
        block = stream.read(65536)
        if not block:
            raise ValueError
        buf = block.lstrip()
    if buf.startswith("{"):
        # Smaller metadata exports can contain a list in a named wrapper.
        obj = json.loads(buf + stream.read(128 * 1024 * 1024))
        if stream.read(1):
            raise ValueError
        for k in (what, "items", "data", "results"):
            if isinstance(obj.get(k), list):
                yield from obj[k]
                return
        yield obj
        return
    if not buf.startswith("["):
        raise ValueError
    dec = json.JSONDecoder()
    pos, first = 1, True
    while True:
        while True:
            while pos < len(buf) and buf[pos] in " \r\t\n":
                pos += 1
            if pos < len(buf):
                break
            buf, pos = stream.read(65536), 0
            if not buf:
                raise ValueError
        if buf[pos] == "]":
            if buf[pos + 1:].strip() or any(s.strip() for s in stream):
                raise ValueError
            return
        if not first:
            if buf[pos] != ",":
                raise ValueError
            pos += 1
        first = False
        while True:
            while pos < len(buf) and buf[pos] in " \r\t\n":
                pos += 1
            try:
                row, pos = dec.raw_decode(buf, pos)
                break
            except json.JSONDecodeError:
                buf, pos = buf[pos:], 0
                if len(buf) >= 256 * 1024 * 1024:
                    raise ValueError
                block = stream.read(max(65536, len(buf)))
                if not block:
                    raise ValueError
                buf += block
        yield row
        del row

def pick(obj, *keys):
    for key in keys:
        val = obj.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
        if type(val) is int:
            return str(val)
    return ""


def session_id(r):
    return pick(r, "thread_id", "threadId", "conversation_id", "conversationId", "task_id", "taskId", "id")


def accept(s, r, family, what, file):
    if not isinstance(r, dict):
        return False
    scope = dict(account=pick(r, "account_id", "accountId"),
                 workspace=pick(r, "workspace_id", "workspaceId"))
    updated = next((r[k] for k in ("update_time", "updated_at", "updatedAt", "updated_at_ms",
                                   "last_message_at", "last_activity_at") if r.get(k)), None)
    name = pick(r, "title", "name", "thread_name", "display_name", "displayName", "project_name")
    if what in ("projects", "gizmos"):
        pid = pick(r, "project_id", "projectId", "id", "gizmo_id")
        if not pid or (what == "gizmos" and not pid.startswith("g-p-")):
            return False
        add(s, "Project", family, pid, name, file, updated=updated, **scope)
        return True
    uid = session_id(r)
    if not uid:
        return False
    nested = r.get("project") if isinstance(r.get("project"), dict) else {}
    links = [pick(r, "project_id", "projectId"), pick(nested, "id", "project_id")]
    ref = pick(r, "gizmo_id", "gizmoId", "conversation_template_id", "conversationTemplateId")
    if ref.startswith("g-p-"):
        links.append(ref)
        ref = ""
    pid = next(filter(bool, links), "")
    project_name = pick(r, "project_name", "projectName") or pick(nested, "title", "name")
    if pid and project_name:
        add(s, "Project", family, pid, project_name, file + " project reference", **scope)
    archive = next((str(r[k]).lower() for k in ("archived", "is_archived", "isArchived") if k in r), "")
    archived = {"true": True, "false": False, "0": False, "1": True}.get(archive)
    if archived is None and r.get("archived_at"):
        archived = True
    explicit = not pid and not ref and any(k in r and r[k] is None for k in ("project_id", "projectId"))
    add(s, "Session", family, uid, name, file + (" project reference" if pid else ""),
        links=links, hint=ref or (project_name if not pid else ""), unassigned=explicit,
        archived=archived, updated=updated, folders=[pick(r, "cwd", "working_directory", "workingDirectory")],
        repository=pick(r, "git_origin_url", "repository_url"), **scope)
    return True


def visit_files(stream, filename, read):
    size = 0
    if filename.lower().endswith(".zip"):
        with zipfile.ZipFile(stream) as z:
            for item in z.infolist():
                spec = identify(item.filename)
                if spec and not item.is_dir() and not stat.S_ISLNK(item.external_attr >> 16):
                    size += item.file_size
                    if size > 4 * 1024**3:
                        raise ValueError("Recognized files exceed 4 GiB.")
                    with z.open(item) as raw:
                        if found := read(raw, spec, item.filename.split("/")[-1]):
                            return found
    elif spec := identify(filename):
        return read(stream, spec, filename)


def read_export(stream, filename, scope):
    s = source("Export / " + scope, filename, "Imported")
    skipped = files = 0
    families = set()

    def read(raw, spec, name):
        nonlocal files, skipped
        files += 1
        family, what, ext = spec
        families.add(what)
        with io.TextIOWrapper(raw, encoding="utf-8-sig") as text:
            for r in entries(text, what, ext):
                if not accept(s, r, family, what, name):
                    skipped += 1

    visit_files(stream, filename, read)
    if not s["rows"]:
        raise ValueError("No recognized records. Select an account ZIP or a supported JSON file.")
    s["notes"].append(f"{files} recognized files. {skipped} unsupported records. "
                      "Snapshot only. Reimport under the same label to replace.")
    if skipped or not families.intersection({"projects", "gizmos"}) or not families - {"projects", "gizmos"}:
        s["status"] = "Partial"
        s["notes"].append("Incomplete coverage. Project lists, chats or assignments may be missing.")
    return s


def active_messages(row):
    mapping = row.get("mapping")
    if not isinstance(mapping, dict):
        return row["messages"] if isinstance(row.get("messages"), list) else []
    node = row.get("current_node")
    branch, seen = [], set()
    while node:
        if node in seen or not isinstance(mapping.get(node), dict):
            raise ValueError("Invalid branch")
        seen.add(node)
        branch.append(mapping[node].get("message"))
        node = mapping[node].get("parent")
    return reversed(branch)


def export_message(m):
    if not isinstance(m, dict):
        return None
    meta = m.get("metadata") or {}
    if (meta.get("is_visually_hidden_from_conversation") or m.get("recipient") not in (None, "all")
            or m.get("channel") not in (None, "final", "commentary")):
        return None
    role = (m.get("author") or {}).get("role", m.get("role"))
    return message(role, m.get("content"), m.get("create_time"), m.get("channel"))


def inspect_export(stream, filename, key):
    """One-time lookup by product and session ID. Never import the file."""
    def read(raw, spec, name):
        family, what, ext = spec
        if what in ("projects", "gizmos") or not key.startswith("Session/" + family + "/"):
            return None
        with io.TextIOWrapper(raw, encoding="utf-8-sig") as text:
            for row in entries(text, what, ext):
                if isinstance(row, dict) and "Session/" + family + "/" + session_id(row) == key:
                    data = result("Account export / " + name,
                                  (export_message(m) for m in active_messages(row)))
                    if not data["messages"]:
                        data["note"] = "ID found, but no supported text on the active branch."
                    return data

    return visit_files(stream, filename, read) or result(
        "Account export", [], "No matching product and conversation ID in recognized files.")
