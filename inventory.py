"""Join source observations without turning resemblance into membership."""
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from itertools import combinations
import json
import os
import posixpath
import re
import sqlite3
import subprocess
import sys
import uuid

from scan import add, clean, local, now, source
from settings import ROOT
from visibility import INTERFACES, matrix, verification_key


def folder_key(path):
    path = path.replace("\\", "/")
    if path.lower().startswith("//?/unc/"):
        path = "//" + path[8:]
    elif path.startswith("//?/"):
        path = path[4:]
    path = re.sub(r"^/mnt/([a-zA-Z])(?=/|$)", r"\1:", path)
    if re.match("^[a-zA-Z]:($|/)", path) or path.startswith("//"):
        path = path.casefold()
    return posixpath.normpath(path).rstrip("/") or "/"


def history(settings):
    if not settings.reference_file:
        return source("Reference", "No historical report configured", "Skipped")
    day = settings.reference_date
    s = source(f"{day:%b} {day.day} reference", settings.reference_file, "Historical")
    s["referenceDate"] = day.isoformat()
    try:
        page = settings.reference_file.read_text(encoding="utf-8-sig")
        names = json.loads(re.search(r'id="data">(.*?)</script>', page, re.S)[1])["history"]
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise ValueError("Invalid historical list")
        for i, name in enumerate(names, 1):
            add(s, "Reference", "Historical", f"{day.isoformat()}/{i}", name,
                "Menu row " + str(i) + (" (clipped)" if name.endswith("...") else ""))
        s["notes"].append(f"{len(names)} names only. Excluded from project and session totals.")
    except (OSError, ValueError, KeyError, TypeError):
        s["status"] = "Unavailable"
    return s


def scan_wsl(settings):
    distro = settings.wsl_distro
    if settings.wsl_enabled:
        target = ["-d", distro] if distro else []
        home = [settings.wsl_home] if settings.wsl_home else []
        try:
            output = subprocess.run(["wsl.exe", *target, "--exec", "python3", "-I", "-B", "-", *home],
                                    input=(ROOT / "scan.py").read_bytes(), capture_output=True,
                                    timeout=50, check=True)
            wsl = json.loads(output.stdout)[0]
            wsl["label"] = "WSL / " + (wsl.get("distro") or distro or "default")
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            wsl = source("WSL / " + (distro or "default"), "WSL", "Unavailable")
            wsl["notes"].append("Check the distribution name, WSL access and python3.")
    else:
        wsl = source("WSL", "Disabled in settings or at startup", "Skipped")
    wsl["platform"] = "wsl"
    return wsl


def scan_all(settings):
    if sys.platform == "win32":
        label, platform = "Windows", "windows"
    elif sys.platform == "linux" and os.getenv("WSL_DISTRO_NAME"):
        label, platform = "WSL / " + os.environ["WSL_DISTRO_NAME"], "wsl"
    else:
        label, platform = "Local / " + sys.platform, "native"
    results = local(settings.codex_home, label, True, platform=platform, scratch=settings.data_dir)
    if platform == "windows":
        results.append(scan_wsl(settings))
    return results + [history(settings)]


class Store:
    """Only user-owned data and sanitized export observations persist."""
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)  # Serialized by Manager.lock
        self.db.execute("CREATE TABLE IF NOT EXISTS items (kind TEXT, id TEXT, data TEXT, PRIMARY KEY(kind,id))")

    def put(self, kind, key, data):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO items VALUES(?,?,?)", (kind, key, json.dumps(data)))

    def get(self, kind):
        return {k: json.loads(v) for k, v in self.db.execute("SELECT id,data FROM items WHERE kind=?", (kind,))}

    def manual(self, name, folder, scope):
        if not name or len(name) > 240 or len(name.splitlines()) != 1:
            raise ValueError("Enter a short project name.")
        uid = str(uuid.uuid4())
        self.put("manual", uid, [name, folder, scope])
        return "Project/Manual/" + uid

    def review(self, data):
        if data["decision"] not in ("Unreviewed", "Keep", "Separate", "Consolidate", "Revisit"):
            raise ValueError("Unknown decision.")
        self.put("review", data["key"], {k: clean(data.get(k)) for k in
                                        ("decision", "preferred", "aliases", "notes")})

    def confirm(self, inventory, data):
        interface = data["interface"]
        record = next(r for r in inventory["items"] if r["key"] == data["key"])
        cell = record["visibility"][interface]
        k = verification_key(record, interface, inventory["sources"])
        if data["seen"] is True and not cell.get("relatedOnly") and cell["status"] not in ("Unavailable", "Confirmed"):
            self.put("seen", k, now())
        elif data["seen"] is False and cell.get("seen"):
            with self.db:
                self.db.execute("DELETE FROM items WHERE kind='seen' AND id=?", (k,))
        else:
            raise ValueError("Invalid visibility check.")

    def build(self, scans):
        manual = source("Manual", "Local entries", "Local")
        for uid, (name, folder, scope) in self.get("manual").items():
            add(manual, "Project", "Manual", uid, name, "User entry", folders=[folder], workspace=scope)
        exports = list(self.get("export").values())
        if not exports:
            exports.append(source("Account export", "No export selected", "Skipped"))
        return assemble(scans + exports + [manual], self.get("review"), self.get("seen"))


def key(kind, family, uid):
    return "/".join((kind, family, uid))


def unique(values):
    return list(dict.fromkeys(v for v in values if v))


def assemble(sources, reviews, checks=None):
    grouped = defaultdict(list)
    stats = []
    for i, s in enumerate(sources):
        local_rows = defaultdict(list)
        for row in s["rows"]:
            k = key(row["kind"], row["family"], row["uid"])
            obs = dict(row, source=i)
            local_rows[k].append(obs)
            grouped[k].append(obs)
            for pid in row["links"]:
                pk = key("Project", row["family"], pid)
                if pk not in local_rows:
                    stub = dict(obs, kind="Project", uid=pid, name="", via="Referenced ID only",
                                desktop="", referenceOnly=True,
                                links=[], folders=[], repo="", origin="", updated="", archived=None,
                                unassigned=False, hint="")
                    local_rows[pk].append(stub)
                    grouped[pk].append(stub)
        stats.append(dict({k: v for k, v in s.items() if k != "rows"}, **counts(local_rows)))
        if s.get("platform") in ("windows", "wsl", "native"):
            origins = defaultdict(dict)
            for k, entries in local_rows.items():
                r = entries[0]
                if r["kind"] == "Session":
                    origins[r["origin"] or "Unknown"][k] = entries
            stats[-1]["origins"] = {name: counts(group) for name, group in sorted(origins.items())}

    items = {}
    for k, group in grouped.items():
        group.sort(key=lambda r: r["updated"], reverse=True)
        r = group[0]
        names = unique(x["name"] for x in group)
        folders = unique(f for x in group for f in x["folders"])
        links, state, arc = classify(group)
        items[k] = dict(key=k, kind=r["kind"], family=r["family"], uid=r["uid"],
                        name=names[0] if names else "Unnamed " + r["family"] + " / " + r["uid"][:12],
                        folders=folders, paths=unique(folder_key(f) for f in folders),
                        observations=group, updated=r["updated"], last="", links=links,
                        state=state, archive=arc, linked=[], hints=[], related={}, flags=[],
                        review=reviews.get(k, {}))
    projects = [x for x in items.values() if x["kind"] == "Project"]
    for t in items.values():
        if t["kind"] != "Session":
            continue
        if t["state"] == "Linked":
            p = items[t["links"][0]]
            p["linked"].append(t["key"])
            p["last"] = max(p["last"], t["updated"])
        for p in projects:
            if p["key"] in t["links"]:
                continue
            if any(path == root or path.startswith(root + "/") for path in t["paths"] for root in p["paths"]):
                p["hints"].append(t["key"])
                t["hints"].append(p["key"])

    def relate(a, b, reason):
        for x, y in ((a, b), (b, a)):
            x["related"].setdefault(y["key"], []).append(reason)

    for p in projects:
        if len(p["linked"]) <= 1:
            p["flags"].append("Low count")
        for b in unique(x["backing"] for x in p["observations"]):
            other = items.get(key("Project", "ChatGPT", b))
            if other:
                p["related"].setdefault(other["key"], []).append("Refers to")
                other["related"].setdefault(p["key"], []).append("Referred to by")
    candidates = [x for x in items.values() if x["kind"] != "Session"]
    for a, b in combinations(candidates, 2):
        if set(a["paths"]).intersection(b["paths"]):
            relate(a, b, "Shared folder")
        x, y = sorted((re.sub(r"[\W_]", "", p["name"].casefold()) for p in (a, b)), key=len)
        if any(p["name"].startswith("Unnamed ") for p in (a, b)):
            continue
        if x == y or (len(x) >= 5 and (y.startswith(x) or SequenceMatcher(None, x, y).ratio() >= .86)):
            relate(a, b, "Same name" if x == y else "Similar name")
    for p in candidates:
        if p["related"]:
            p["flags"].append("Overlap")
        if re.match(r"jobs?[\s_-]", p["name"], re.I):
            p["flags"].append("Job prefix")
    for item in items.values():
        item["visibility"] = matrix(item, stats, checks)
    return dict(items=list(items.values()), sources=stats, totals=counts(grouped), interfaces=INTERFACES,
                missingReviews=sum(k not in grouped for k in reviews))


def classify(group):
    links = unique(key("Project", r["family"], pid) for r in group for pid in r["links"])
    empty = any(r["unassigned"] for r in group)
    state = ("Conflict" if len(links) > 1 or links and empty else
             "Linked" if links else "Unassigned" if empty else "Unknown")
    arcs = {r["archived"] for r in group if r["archived"] is not None}
    arc = ("Unknown" if not arcs else "Conflict" if len(arcs) > 1 else
           "Archived" if True in arcs else "Active")
    return links, state, arc


def counts(groups):
    c = Counter()
    for group in groups.values():
        kind = group[0]["kind"]
        c[kind] += 1
        if kind == "Session":
            _, state, arc = classify(group)
            c[state] += 1
            c["archive" + arc] += 1
    return {k: c[k] for k in ("Project", "Session", "Reference", "Unassigned", "Unknown", "Linked",
                               "Conflict", "archiveArchived", "archiveUnknown", "archiveConflict")}
