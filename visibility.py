"""Explain where to look. Source metadata never creates a user confirmation."""
import json

CHAT, APP, WEB, WSL, WINDOWS = INTERFACES = (
    "ChatGPT App", "Codex App", "ChatGPT Web", "Codex CLI (WSL)", "Codex CLI (Windows)"
)
CLI = {WSL: "wsl", WINDOWS: "windows"}


def verification_key(record, interface, sources):
    """A check applies to this ID, interface and known account/profile context."""
    scope = sorted({(o["account"], o["workspace"]) for o in record["observations"]
                    if o["account"] or o["workspace"]})
    hosts = {CLI[interface]} if interface in CLI else ({"windows", "native"} if interface in (APP, CHAT) else set())
    profiles = [(s["label"], s["location"]) for s in sources
                if s.get("platform") in hosts]
    return json.dumps([record["key"], interface, scope, sorted(profiles)])


def assess(record, sources):
    project = record["kind"] == "Project"
    family = record["family"]
    observations = record["observations"]

    def local(platform):
        return next((o for o in observations if sources[o["source"]].get("platform") == platform
                     and not o.get("referenceOnly")), None)

    def cell(status, reason, obs=None, clock="fileTime"):
        result = dict(status=status, reason=reason)
        if obs is not None:
            result["source"] = obs["source"]
            result["modified"] = sources[obs["source"]].get(clock, "")
        return result

    def unknown(reason):
        return cell("Unknown", reason)

    def unsupported(reason):
        return cell("Unavailable", reason)

    def estimate(reason, obs, clock="fileTime", conditional=False):
        return cell("Possible" if conditional else "Expected", reason, obs, clock)

    def cli(interface):
        if project:
            return unsupported("The CLI opens a working directory. It has no named project list. "
                               "Using a folder does not open the project or its chats.")
        if family == "ChatGPT":
            return unsupported("Codex resume searches Codex sessions. It cannot open a ChatGPT conversation.")
        platform = CLI[interface]
        obs = local(platform)
        if not obs:
            scanned = next((s for s in sources if s.get("platform") == platform), None)
            if not scanned or scanned["status"] in ("Skipped", "Unavailable", "Unsupported"):
                return unknown("This CLI profile was not scanned successfully. Histories are local to each profile.")
            return unknown("This ID was not found in the " + scanned["label"] + " scan. "
                           "Windows and WSL keep separate histories even when they open the same files.")
        if record["archive"] in ("Archived", "Conflict"):
            return estimate("The ID is in this profile, but its archive status may hide it from resume. "
                            "Check archived chats first.", obs, conditional=True)
        if obs["origin"] in ("cli", "codex_cli_rs", "codex-tui"):
            return estimate("This profile contains the session with CLI origin " + obs["origin"] +
                            ". Search all directories in the resume picker. Resume was not tested.", obs)
        return estimate("This profile contains the ID, but CLI compatibility is unverified. "
                        "Search all directories in the resume picker.", obs, conditional=True)

    def chatgpt(interface):
        if interface == APP:
            if not project:
                return unsupported("ChatGPT conversations have separate history from Codex sessions.")
            if paired:
                return dict(status="Possible", relatedOnly=True,
                            reason="A matching project ID links to a separate Codex project. "
                                   "Check that project's own listing and sessions.")
            return unknown("This ChatGPT project has no matched Codex project ID. "
                           "The combined desktop Projects view alone cannot establish Codex access.")
        cache = local("chatgpt")
        if not cache:
            exported = next((o for o in observations if not o.get("referenceOnly")), None)
            if not exported:
                return unknown("Only a project ID reference was found. No project listing was observed.")
            return cell("Possible", "An export records this item at export time. Check the same account "
                        "and workspace. Its current listing was not verified.", exported, "checked")
        if interface == WEB:
            return estimate("ChatGPT projects and regular chats normally sync within the same account "
                            "and workspace. The desktop cache is the evidence. The website was not checked.",
                            cache, "settingsTime" if project else "fileTime")
        if cache.get("desktop") in ("sidebar", "pinned"):
            return estimate("The desktop sidebar cache contains this exact " +
                            ("project ID." if project else "pinned chat ID.") +
                            " The current sidebar may have changed.", cache, "settingsTime")
        return estimate("The desktop chat catalog contains this conversation ID. "
                        "Search the matching account and workspace.", cache)

    def codex(interface):
        host, wsl = local("windows") or local("native"), local("wsl")
        if not project and interface == CHAT:
            if host and host.get("desktop") == "catalog":
                return estimate("The desktop index includes this Codex session. It may appear in the "
                                "shared sidebar under a project, pin or section in ChatGPT view. "
                                "Check on this computer. Reopen the original in Codex.", host,
                                "catalogTime", conditional=True)
            return unknown("No desktop index match was found for this Codex session. "
                           "Its placement in the ChatGPT desktop sidebar is unknown.")
        if not project and interface == WEB:
            return unsupported("Codex sessions have separate history from regular ChatGPT chats. "
                               "A connected project does not sync these sessions.")
        if interface == WEB:
            if paired or any(o["backing"] for o in observations):
                return dict(status="Possible", relatedOnly=True,
                            reason="Only the linked ChatGPT project may appear on the web. "
                                   "Codex recorded its ChatGPT project ID. Local folders and "
                                   "Codex sessions stay separate.")
            if host or wsl:
                return unsupported("Web Projects does not list local Codex folders. "
                                   "No linked ChatGPT project ID was found.")
            return unknown("No local project record or ChatGPT project reference was verified for this ID.")
        if not host:
            if wsl:
                return estimate("This ID was found in WSL. Desktop access depends on the connected "
                                "host and Codex profile. Changing the terminal alone does not connect it.",
                                wsl, conditional=True)
            return unknown("Only an export or ID reference is available. No matching local record was found.")
        if project:
            if host.get("desktop") == "local-projects":
                view = "the combined desktop Projects view" if interface == CHAT else "Codex Projects"
                return estimate("Desktop settings list this local project ID. Look in " + view +
                                ". ChatGPT and Codex keep separate chat histories.", host, "settingsTime")
            return estimate("The local profile has this project record. Current desktop settings did not "
                            "confirm a listing.", host, conditional=True)
        if host.get("desktop") == "catalog":
            return estimate("The desktop catalog indexes this exact Codex session ID. "
                            "Search Codex history on this computer.", host, "catalogTime")
        if host["origin"] == "Codex Desktop":
            return estimate("The local profile records Codex Desktop as the origin. The current catalog listing "
                            "is unverified.", host, conditional=True)
        return estimate("The session is stored in the local profile. No matching desktop catalog "
                        "entry was verified.", host, conditional=True)

    if family == "Manual":
        return {i: unknown("Manual entry. Its name and folder cannot establish visibility in this interface.")
                for i in INTERFACES}

    paired = any("Refers to" in reasons or "Referred to by" in reasons
                 for reasons in record["related"].values())
    cells = {}
    for interface in INTERFACES:
        if interface in CLI:
            result = cli(interface)
        elif family == "ChatGPT":
            result = chatgpt(interface)
        else:
            result = codex(interface)
        if not project and interface not in CLI and result["status"] in ("Expected", "Possible"):
            if record["archive"] == "Archived":
                result["reason"] += " Marked archived. Look in Archived chats instead of Recents."
            elif record["archive"] == "Conflict":
                result["status"] = "Possible"
                result["reason"] += " Sources disagree on archive status. Check both history and archives."
        cells[interface] = result
    return cells


def matrix(record, sources, checks):
    cells = assess(record, sources)
    if checks:
        for interface, result in cells.items():
            seen = checks.get(verification_key(record, interface, sources))
            if seen:
                # Earlier checks store just the timestamp.
                if isinstance(seen, dict):
                    result["web"] = seen["web"]
                    seen = seen["seen"]
                result.update(seen=seen, estimate=result["status"], status="Confirmed")
    return cells
