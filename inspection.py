"""On-demand visible message text. Never attach results to the inventory or store."""
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

if __name__ != "__main__":
    from scan import snapshot, timestamp
    from settings import ROOT

UUID = re.compile(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}")
CONTEXT = ("<environment_context>", "<turn_aborted>", "# AGENTS.md instructions",
           "<permissions instructions>", "<user_instructions>", "<INSTRUCTIONS>", "<skill>")
MAX_LINE = 16 * 1024**2


def content_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        if content.get("content_type") not in (None, "text", "multimodal_text"):
            return ""
        content = content.get("parts", [])
    if not isinstance(content, list):
        return ""
    parts = []
    for part in content:
        if isinstance(part, dict) and part.get("type") in ("text", "input_text", "output_text"):
            part = part.get("text")
        if isinstance(part, str):
            parts.append(part)
    return "\n".join(parts)


def message(role, body, when, phase=None):
    if role not in ("user", "assistant") or phase not in (None, "final_answer", "final", "commentary"):
        return None
    text = content_text(body).strip()
    if not text or (role == "user" and text.startswith(CONTEXT)):
        return None
    return dict(role=role, text=text, time=timestamp(when) if when else "",
                update=role == "assistant" and phase == "commentary")


def result(origin, messages, note=""):
    # Bound what a single request can send to the browser. Do not silently
    # present a truncated transcript as complete.
    records = []
    remaining = 12 * 1024**2
    for m in messages:
        if not m:
            continue
        if len(m["text"]) > remaining or len(records) >= 20000:
            note += " Display limit reached. Later messages omitted."
            break
        remaining -= len(m["text"])
        records.append(m)
    return dict(origin=origin, messages=records, note=note.strip())


def db_messages(db, uid):
    query = """SELECT item_type, item_json, created_at_ms FROM thread_items
               WHERE thread_id=? AND item_type IN ('userMessage','agentMessage')
               ORDER BY rollout_ordinal"""
    for kind, raw, when in db.execute(query, (uid,)):
        try:
            item = json.loads(raw)
        except (ValueError, TypeError, RecursionError):
            continue
        if not isinstance(item, dict) or item.get("type") != kind:
            continue
        if kind == "userMessage":
            yield message("user", item.get("content"), when)
        else:
            yield message("assistant", item.get("text"), when, item.get("phase"))


def rollout(file, uid):
    # Old CLI files contain only response items. Newer files can repeat the
    # same messages in events. Pick one representation per speaker.
    rows, speakers = [], set()
    skipped = False
    with file.open("rb") as f:
        h = json.loads(f.readline(MAX_LINE))
        meta = h.get("payload") if h.get("type") == "session_meta" else h
        if (not isinstance(meta, dict) or meta.get("id") != uid or
                ("type" in h and h["type"] != "session_meta") or
                "subagent" in str(meta.get("source")).lower()):
            raise ValueError("Mismatched header")
        while raw := f.readline(MAX_LINE):
            if len(raw) == MAX_LINE:
                while raw and not raw.endswith(b"\n"):
                    raw = f.readline(MAX_LINE)
                skipped = True
                continue
            try:
                row = json.loads(raw)
            except (ValueError, RecursionError):
                skipped = True
                continue
            if not isinstance(row, dict):
                continue
            p = row.get("payload", row)
            if not isinstance(p, dict):
                continue
            event = row.get("type") == "event_msg"
            if event and p.get("type") in ("user_message", "agent_message"):
                role = "user" if p["type"] == "user_message" else "assistant"
                body = p.get("message")
            elif (row.get("type") in ("response_item", "message") and p.get("type") == "message"
                  and p.get("recipient") in (None, "all") and p.get("channel") in (None, "commentary", "final")):
                role, body = p.get("role"), p.get("content")
            else:
                continue
            m = message(role, body, row.get("timestamp"), p.get("phase"))
            if m:
                if event:
                    speakers.add(role)
                rows.append((event, m))
    return result("Codex transcript (.jsonl)", (m for event, m in rows if event or m["role"] not in speakers),
                  "Some lines were unreadable or too large." if skipped else "")


def read_profile(home, uid, scratch=None, history_only=False):
    if not UUID.fullmatch(uid):
        return result("Codex profile", [], "This ID has no supported local transcript format.")
    errors = []
    found = False
    history = home / "thread_history_1.sqlite"
    for name in (() if history_only else ("sessions", "archived_sessions")):
        root = home / name
        if not root.is_dir() or root.is_symlink() or not root.resolve().is_relative_to(home.resolve()):
            continue
        for file in root.rglob("rollout-*-" + uid + ".jsonl"):
            try:
                if file.is_symlink() or not file.is_file() or not file.resolve().is_relative_to(root.resolve()):
                    raise ValueError()
                data = rollout(file, uid)
                if data["messages"]:
                    data["hasHistory"] = history.is_file() and not history.is_symlink()
                    return data
                found = True
            except (OSError, ValueError, AttributeError, RecursionError):
                errors.append("A transcript could not be read or its ID did not match.")
    if history.is_file():
        try:
            with snapshot(history, scratch) as db:
                data = result("Codex history / " + history.name, db_messages(db, uid), " ".join(errors))
                if data["messages"]:
                    return data
                found = True
        except (OSError, sqlite3.Error, ValueError):
            errors.append("History is busy, unreadable or unsupported. Retry after activity stops.")
    if not errors:
        errors.append("No readable user or assistant text for this ID." if found else
                      "No matching transcript or supported history database in this profile.")
    return result("Codex history" if history_only else "Codex profile", [], " ".join(errors))


def inspect_session(scans, settings, key, index, history_only=False):
    # Only observed profile IDs can trigger filesystem reads. Imported paths,
    # project folders and caller-supplied filenames are never used here.
    if type(history_only) is not bool or type(index) is not int or not scans or not 0 <= index < len(scans):
        raise ValueError()
    source = scans[index]
    uid = next((r["uid"] for r in source["rows"] if r["kind"] == "Session" and
                r["family"] == "Codex" and "Session/Codex/" + r["uid"] == key), None)
    if not uid or source.get("platform") not in ("windows", "native", "wsl"):
        raise ValueError()
    if source["platform"] == "wsl" and sys.platform == "win32":
        if not settings.wsl_enabled or not UUID.fullmatch(uid):
            raise ValueError()
        distro = source.get("distro") or settings.wsl_distro
        target = ["-d", distro] if distro else []
        # Supply the same snapshot and timestamp helpers to isolated WSL Python.
        program = (ROOT / "scan.py").read_bytes() + b"\n" + (ROOT / "inspection.py").read_bytes()
        output = subprocess.run(["wsl.exe", *target, "--exec", "python3", "-I", "-B", "-",
                                 "--inspect", source["location"], uid, *(["--history"] if history_only else [])],
                                input=program, capture_output=True, timeout=60, check=True)
        return json.loads(output.stdout)
    return read_profile(Path(settings.codex_home), uid, settings.data_dir, history_only)


if __name__ == "__main__" and sys.argv[1:2] == ["--inspect"]:
    print(json.dumps(read_profile(Path(sys.argv[2]), sys.argv[3], history_only=sys.argv[4:] == ["--history"])))
