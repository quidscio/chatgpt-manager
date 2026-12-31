"""Read only known inventory metadata. Also runs independently under WSL Python."""
import datetime as dt
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.parse import urlsplit


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def clean(x):
    return str(x).strip() if type(x) in (int, str) else ""


def title(x):
    x = clean(x)
    return x if len(x) <= 240 and len(x.splitlines()) <= 1 else ""


def repo(value):
    """Discard userinfo, query strings and fragments from git remotes."""
    v = clean(value)
    if not v:
        return ""
    try:
        if "://" in v:
            url = urlsplit(v)
            return (url.hostname or "") + url.path
        return re.split(r"[?#]", v.rsplit("@", 1)[-1])[0].replace(":", "/", 1)
    except ValueError:
        return ""


def timestamp(x):
    try:
        n = float(x)
        return dt.datetime.fromtimestamp(n / 1000 if n > 1e11 else n, dt.timezone.utc).isoformat()
    except (ValueError, TypeError, OSError, OverflowError):
        try:
            return dt.datetime.fromisoformat(str(x).replace("Z", "+00:00")).astimezone(dt.timezone.utc).isoformat()
        except (ValueError, OverflowError, OSError):
            return ""


def source(label, location, status="Snapshot"):
    return dict(label=label, location=str(location), checked=now(), status=status,
                notes=[], rows=[])


def freshness(s, *files, field="fileTime"):
    times = [f.stat().st_mtime for p in files for f in (p, Path(str(p) + "-wal"))
             if f.is_file() and f.stat().st_size]
    if times:
        s[field] = timestamp(max(times))


def add(s, kind, family, uid, name, via, *, folders=(), updated=None, account="",
        links=(), archived=None, unassigned=False, origin="", repository="", hint="",
        aliases=(), backing="", workspace="", desktop=""):
    if clean(uid):
        s["rows"].append(dict(kind=kind, family=family, uid=clean(uid), name=title(name),
                              via=via, folders=[clean(f) for f in folders if clean(f)],
                              updated=timestamp(updated), account=clean(account),
                              links=sorted(set(clean(v) for v in links if clean(v))),
                              archived=archived, unassigned=unassigned, origin=clean(origin),
                              repo=repo(repository), hint=clean(hint), aliases=list(aliases),
                              backing=clean(backing), workspace=clean(workspace), desktop=desktop))


@contextmanager
def snapshot(file, scratch=None):
    # Even SQLite mode=ro can create or update shared memory. Open only a copy.
    wal = Path(str(file) + "-wal")
    journal = Path(str(file) + "-journal")

    def mark():
        return [(st.st_size, st.st_mtime_ns, st.st_ino)
                for f in (file, wal) if f.exists() for st in [f.stat()]]

    with tempfile.TemporaryDirectory(prefix="inventory-", dir=scratch) as tmp:
        target = Path(tmp) / file.name
        for _ in range(3):
            if any(p.is_symlink() for p in (file, wal)) or journal.exists():
                raise OSError("Unsafe or busy source")
            before = mark()
            shutil.copyfile(file, target)
            copy_wal = Path(str(target) + "-wal")
            if len(before) == 2:
                shutil.copyfile(wal, copy_wal)
            else:
                copy_wal.unlink(missing_ok=True)
            if mark() == before and not journal.exists():
                break
        else:
            raise OSError("Source changed during copy")
        with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.row_factory = sqlite3.Row
            yield db


def rows(db, table, fields, required="id"):
    columns = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
    if required not in columns:
        raise ValueError("Unknown schema")
    fields = [k for k in fields.split() if k in columns]
    for row in db.execute(f"SELECT {','.join(fields)} FROM {table}"):
        yield dict(row)


SETTINGS = ("local-projects", "app-server-project-id-by-legacy-project-id-by-host",
            "thread-project-assignments", "projectless-thread-ids",
            "chatgpt-sidebar-state-v2", "chatgpt-sidebar-state-v1")
SECTION_KEYS = ("sidebar-custom-sections-v3", "pinned-project-ids", "pinned-thread-ids")


def desktop(home, s, scratch):
    file = home / ".codex-global-state.sqlite"
    if file.is_file():
        data = {}
        with snapshot(file, scratch) as db:
            keys = SETTINGS + SECTION_KEYS
            for key, val in db.execute("SELECT key,value FROM settings WHERE key IN ("
                                       + ",".join("?" for _ in keys) + ")", keys):
                if key in SECTION_KEYS:
                    try:
                        data[key] = json.loads(val)
                    except (ValueError, TypeError):
                        s["notes"].append("Unreadable desktop section settings.")
                    continue
                if key in data:
                    raise ValueError("Ambiguous settings scope")
                data[key] = json.loads(val)
        return data, file.name
    old = home / ".codex-global-state.json"
    if old.is_file() and not old.is_symlink():
        s["notes"].append("Legacy desktop JSON only. Assignments may be stale.")
        data = json.loads(old.read_bytes())
        return {k: data[k] for k in SETTINGS if k in data}, old.name
    s["notes"].append("No desktop assignment settings found.")
    return {}, ""


def sidebar_groups(settings, windows, cache):
    """Resolve only known sidebar keys. Section placement never assigns a project."""
    known, pins = {}, set()
    for s in (windows, cache):
        for row in s["rows"]:
            if row["kind"] == "Project" and not row["desktop"]:
                continue
            product = row["family"].lower()
            prefix = product + (":project:" if row["kind"] == "Project" else ":thread:")
            key = "/".join((row["kind"], row["family"], row["uid"]))
            for uid in [row["uid"], *row["aliases"]]:
                known[prefix + uid] = key
                if prefix == "codex:thread:":
                    known[prefix + "local:" + uid] = key
            if row["desktop"] == "pinned" or row.get("pinned"):
                pins.add(key)

    for setting, prefix in (("pinned-project-ids", "codex:project:"),
                            ("pinned-thread-ids", "codex:thread:")):
        for uid in settings.get(setting, []):
            if prefix + uid in known:
                pins.add(known[prefix + uid])
    groups = []
    for scope, sidebar in settings.get(SECTION_KEYS[0], {}).items():
        for section in sidebar["sections"]:
            keys = set(section["itemKeys"])
            groups.append(dict(id=scope + "/" + section["id"], name=section["name"],
                               keys=sorted({known[k] for k in keys if k in known}),
                               missing=len(keys - known.keys())))
    if pins:
        groups.append(dict(id="pinned", name="Pinned", keys=sorted(pins), missing=0))
    windows["sections"] = groups


def chatgpt(home, settings, windows, scratch):
    s = source("ChatGPT cache", home / "sqlite/codex.db", "Partial")
    s["platform"] = "chatgpt"
    s["settingsTime"] = windows.get("settingsTime", "")
    s["notes"].append("Desktop sidebar and local_thread_catalog only. Archive coverage unknown. "
                      "A missing project ID here is inconclusive. Cache freshness is unknown.")
    version = next((k for k in SETTINGS[-2:] if k in settings), None)
    if version:
        for account, data in settings[version].items():
            pinned = [i["project"] for i in data.get("pinnedProjects", [])]
            pinned_ids = {p["id"] for p in pinned}
            for p in data.get("projects", []) + pinned:
                add(s, "Project", "ChatGPT", p["id"], p["name"], version,
                    account=account, updated=p.get("updatedAt"), desktop="sidebar")
                if p["id"] in pinned_ids:
                    s["rows"][-1]["pinned"] = True
            for item in data.get("pinnedConversations", []):
                t = item["conversation"]
                add(s, "Session", "ChatGPT", t["id"], t.get("title"), version + " pinned",
                    account=account, updated=t.get("updatedAt"), links=[t.get("projectId")],
                    desktop="pinned")
    else:
        s["notes"].append("No recognized ChatGPT sidebar.")
    try:
        with snapshot(home / "sqlite/codex.db", scratch) as db:
            # Exact thread IDs only. The catalog is evidence of indexing, not a
            # second source of Codex sessions or a guarantee of UI visibility.
            catalog = {r[0] for r in db.execute(
                """SELECT thread_id FROM local_thread_catalog
                   WHERE source_kind IN ('cli','vscode') AND missing_candidate=0
                   AND (host_id='local' OR host_id IS NULL)""")}
            windows["catalogChecked"] = True
            for row in windows["rows"]:
                if row["kind"] == "Session" and row["uid"] in catalog:
                    row["desktop"] = "catalog"
            windows["unmatchedCatalog"] = len(catalog - {
                r["uid"] for r in windows["rows"] if r["kind"] == "Session"})
            missing = 0
            for t in db.execute("""SELECT thread_id, display_title, source_updated_at, project_id,
                                    host_id, missing_candidate FROM local_thread_catalog
                                    WHERE source_kind='chatgpt'"""):
                if t["missing_candidate"]:
                    missing += 1
                    continue
                host = t["host_id"].split(":")
                account = host[1] if len(host) == 3 and host[0] == "chatgpt" else ""
                pid = t["project_id"] or ""
                valid = pid.startswith("g-p-")
                add(s, "Session", "ChatGPT", t["thread_id"], t["display_title"],
                    "local_thread_catalog.project_id" if valid else "local_thread_catalog",
                    updated=t["source_updated_at"], account=account,
                    links=[pid] if valid else [], hint="" if valid else pid, desktop="catalog")
            s["notes"].append(f"Excluded {missing} rows marked missing_candidate.")
    except (sqlite3.Error, OSError):
        s["notes"].append("Local chat catalog unavailable or schema changed.")
    try:
        sidebar_groups(settings, windows, s)
    except (TypeError, KeyError, ValueError, AttributeError):
        windows["notes"].append("Desktop sidebar sections unavailable or schema changed.")
    if not s["rows"]:
        s["status"] = "Unavailable"
    freshness(s, home / "sqlite/codex.db")
    windows["catalogTime"] = s.get("fileTime", "")
    return s


def wsl_cli():
    """Look for a Linux launcher without running a command from the user's PATH."""
    # A non-interactive WSL PATH can find the Windows npm shim first.
    try:
        binary = Path.home() / ".local/bin/codex"
        if (binary.is_file() and os.access(binary, os.X_OK)
                and not os.path.realpath(binary).startswith("/mnt/")):
            return "home"
        found = shutil.which("codex")
        if found and not os.path.realpath(found).startswith("/mnt/"):
            return "path"
    except (OSError, RuntimeError):
        pass
    return "unknown"


def local(home, label, include_chat=False, *, platform="windows", scratch=None):
    home = Path(home).absolute()
    s = source(label, home)
    s["platform"] = platform
    if platform == "wsl":
        s["distro"] = os.getenv("WSL_DISTRO_NAME", "")
        s["wslCli"] = wsl_cli()
    errors = (OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError, RecursionError)
    settings, via = {}, ""
    try:
        settings, via = desktop(home, s, scratch)
        if via:
            freshness(s, home / via, field="settingsTime")
    except errors:
        s["notes"].append("Desktop settings unreadable or unsupported.")
        s["status"] = "Partial"
    projects, threads, excluded = {}, {}, set()
    candidates = [p for p in home.glob("state_*.sqlite") if re.fullmatch(r"state_\d+\.sqlite", p.name)]
    for file in sorted(candidates, key=lambda f: int(f.stem[6:]), reverse=True):
        try:
            with snapshot(file, scratch) as db:
                fields = ("id name title updated_at_ms updated_at created_at archived archived_at "
                          "source cwd git_origin_url project_id originator creator_account_id "
                          "deleted_at deleted_at_ms")
                for t in rows(db, "threads", fields):
                    uid = t["id"]
                    if (t.get("deleted_at") or t.get("deleted_at_ms") or
                            "subagent" in re.sub("[-_]", "", str(t.get("source")).lower())):
                        excluded.add(uid)
                    else:
                        t["via"] = file.name + " threads"
                        threads[uid] = t
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='projects'").fetchone():
                    for p in rows(db, "projects", "id name metadata updated_at_ms deleted_at deleted_at_ms"):
                        if not (p.get("deleted_at") or p.get("deleted_at_ms")):
                            projects[p["id"]] = dict(p, roots=[], aliases=[])
                    if db.execute("SELECT 1 FROM sqlite_master WHERE name='project_roots'").fetchone():
                        for r in rows(db, "project_roots", "project_id path", "project_id"):
                            if r["project_id"] in projects:
                                projects[r["project_id"]]["roots"].append(r["path"])
            freshness(s, file)
            s["notes"].append(f"{file.name} / {len(excluded)} child or deleted threads excluded.")
            break
        except errors:
            s["notes"].append(f"{file.name} busy, unreadable or unsupported.")
            projects.clear()
            threads.clear()
            excluded.clear()
            s["status"] = "Partial"
    else:
        s["notes"].append("No usable thread database.")
        s["status"] = "Partial"

    names, bad, fallback = {}, 0, 0
    index = home / "session_index.jsonl"
    if index.is_file() and not index.is_symlink():
        try:
            with index.open("rb") as stream:
                for line in stream:
                    try:
                        row = json.loads(line)
                        names[row["id"]] = title(row.get("thread_name"))
                    except errors:
                        bad += 1
        except OSError:
            bad += 1
    for folder in ("sessions", "archived_sessions"):
        root = home / folder
        if root.is_symlink():
            continue
        for file in root.rglob("rollout-*.jsonl"):
            if file.stem[-36:] in threads or file.stem[-36:] in excluded or file.is_symlink():
                continue
            try:
                with file.open("rb") as stream:
                    header = json.loads(stream.readline(4 * 1024 * 1024))
                if header.get("type") == "session_meta":
                    t = header["payload"]
                elif ("type" not in header and header.get("timestamp") and
                      header.get("id") == file.stem[-36:] and
                      re.fullmatch("[a-fA-F0-9-]{36}", header["id"])):
                    t = header  # Older CLI rollout with a flat, filename-confirmed ID.
                else:
                    raise ValueError()
                uid = t["id"]
                if uid in threads or uid in excluded or "subagent" in str(t.get("source")).lower():
                    continue
                threads[uid] = dict(name=t.get("thread_name"), source=t.get("source"), cwd=t.get("cwd"),
                                    project_id=t.get("project_id"), archived=folder.startswith("archived"),
                                    updated_at=file.stat().st_mtime, via="Rollout header (file date estimate)",
                                    git_origin_url=(t.get("git") or {}).get("repository_url"))
                fallback += 1
            except errors:
                bad += 1
    orphan = len(names.keys() - threads.keys() - excluded)
    s["notes"].append(f"{fallback} extra rollout headers. {bad} unreadable index rows or headers. "
                      f"{orphan} index-only IDs excluded.")
    if bad or orphan:
        s["status"] = "Partial"

    mappings = {}
    for mapping in settings.get(SETTINGS[1], {}).values():
        for old, new in mapping.items():
            mappings.setdefault(old, set()).add(new)
    aliases = {k: next(iter(v)) for k, v in mappings.items()
               if len(v) == 1 and v <= projects.keys() and k not in projects}
    for old, p in settings.get("local-projects", {}).items():
        pid = aliases.get(old, old)
        obj = projects.setdefault(pid, dict(name=p.get("name"), roots=p.get("rootPaths", []), aliases=[]))
        if old != pid:
            obj["aliases"].append(old)
        obj["backing"] = p.get("chatGptBacking")
        obj["desktop"] = "local-projects" if via.endswith(".sqlite") else "legacy"
    for pid, p in projects.items():
        backing = p.get("backing") or {}
        if not backing and p.get("metadata"):
            try:
                v = json.loads(p["metadata"]).get("codex.chatGptBacking")
                if v:
                    backing = json.loads(v) if isinstance(v, str) else v
            except errors:
                s["notes"].append("Unable to read the ChatGPT project reference.")
        add(s, "Project", "Codex", pid, p["name"], "projects / project_roots" if "id" in p else via,
            folders=p["roots"], aliases=p["aliases"], updated=p.get("updated_at_ms"),
            backing=backing.get("projectId"), account=backing.get("accountId"),
            desktop=p.get("desktop", ""))

    assigned = settings.get("thread-project-assignments", {})
    projectless = set(settings.get("projectless-thread-ids", []))
    if via:
        s["notes"].append(f"{via} / {len(assigned.keys() - threads.keys())} assignments without "
                          "an included thread ignored. Explicit legacy ID mappings applied.")
    for uid, t in threads.items():
        entry = assigned.get(uid)
        legacy = entry.get("projectId") if isinstance(entry, dict) else entry
        if isinstance(entry, dict) and entry.get("projectKind", "local") != "local":
            legacy = None
            s["status"] = "Partial"
            if "Unsupported assignment kind." not in s["notes"]:
                s["notes"].append("Unsupported assignment kind.")
        links = [aliases.get(i, i) for i in (legacy, t.get("project_id")) if i]
        evidence = t["via"]
        if t.get("project_id"):
            evidence += ".project_id"
        if legacy:
            evidence += " / thread-project-assignments " + legacy
        if uid in projectless:
            evidence += " / projectless-thread-ids"
        arc = t.get("archived")
        if arc is None and "archived_at" in t:
            arc = bool(t["archived_at"])
        add(s, "Session", "Codex", uid, title(t.get("name")) or names.get(uid) or title(t.get("title")),
            evidence, folders=[t.get("cwd")], account=t.get("creator_account_id"),
            origin=t.get("originator") or (t.get("source") if t.get("source") in ("cli", "vscode") else ""),
            updated=t.get("updated_at_ms") or t.get("updated_at") or t.get("created_at"),
            repository=t.get("git_origin_url"), links=links, unassigned=uid in projectless,
            archived=None if arc is None else bool(arc))
        if t.get("source") in ("cli", "vscode"):
            s["rows"][-1]["sourceKind"] = t["source"]
    if not s["rows"] and not candidates:
        s["status"] = "Unavailable"
    results = [s]
    if include_chat:
        try:
            results.append(chatgpt(home, settings, s, scratch))
        except errors:
            results.append(source("ChatGPT cache", home, "Unsupported"))
    return results


if __name__ == "__main__" and sys.argv[1:2] != ["--inspect"]:
    home = sys.argv[1] if len(sys.argv) > 1 else os.getenv("CODEX_HOME") or Path.home() / ".codex"
    results = local(home, "WSL", platform="wsl")
    print(json.dumps(results))
