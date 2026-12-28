# Project library

Project library is a single-user inventory for ChatGPT and Codex. It reads local metadata and optional account exports. You can search, compare records and save decisions without changing your ChatGPT or Codex data.

## Start and stop

Use Python 3.11 or later and a browser. The app uses the Python standard library. No sign-in or package installation is required. On Windows, open PowerShell in the folder containing `manager.py` and run

```powershell
py -3.12 -B .\manager.py
```

If the Python launcher is unavailable, use `python -B .\manager.py` with a compatible Python on your path. On Linux or macOS, run `python3 -B manager.py` in the project folder. The Windows host can inventory both Windows and one WSL distribution. Starting directly in Linux, WSL or macOS scans that environment only. The five visibility columns stay the same. A native Linux or macOS session does not count as Windows or WSL CLI evidence.

Open [Project library](http://127.0.0.1:8765/) if the browser does not open automatically. Leave the console running. Closing the tab leaves the server running. Press Ctrl+C in that console to stop it. If the port is already in use, check for a running copy before starting another.

Append options to the startup command as needed. Run `py -3.12 -B .\manager.py --help` for the full list.

| Option | Behavior |
| --- | --- |
| `--config PATH` | Use a different JSON settings file instead of `config.local.json`. |
| `--no-wsl` | Skip Linux entirely. Use this for a Windows-only inventory. |
| `--wsl Debian` | Enable the Windows host's WSL scan and use the named distribution. Substitute a name from `wsl.exe --list --verbose`. |
| `--browser`, `--no-browser` | Enable or disable opening the browser on startup. Open the printed address to start the scan. |
| `--port 8766` | Use port 8766. Use `0` for an available port. Change the port in the links below to match the printed address. |

On Windows the first page load scans Windows and, by default, the default WSL distribution. This may start that distribution. WSL is optional. The Linux scan uses `python3` inside WSL. An interactive shell profile setting may be invisible to a direct WSL command. Check **Sources** for the actual distribution and paths.

On a fresh checkout the app creates `private/manager.sqlite` on startup. The handoff, personal findings, exports and saved decisions are deliberately excluded from Git. The library works without them.

## Local settings

Defaults work without a settings file. To customize this computer, copy [config.example.json](config.example.json) to `config.local.json` beside `manager.py` if you do not already have one. Edit the local copy and restart the server. Only the example belongs in Git. Keep credentials out of both files.

The app reads built-in defaults, then the selected JSON file, then command-line options. A command-line override lasts for one run. Local paths are relative to the settings file's folder, even when the server starts from another directory. Absolute paths and a leading `~` also work. Use forward slashes or double each backslash in JSON.

| Setting | Purpose |
| --- | --- |
| `port`, `open_browser` | Default to `8765` and `true`. The server always listens only on `127.0.0.1`. |
| `data_dir` | Writable folder for `manager.sqlite`, local scanner copies and large import buffers. Defaults to `private`. Keep this outside the Codex profile. |
| `codex_home` | Local profile directory. With `null`, the app uses `CODEX_HOME` or the current user's `.codex` directory. |
| `wsl_enabled`, `wsl_distro` | Windows only. Defaults to `true` and `null` for the default distribution. Set the name explicitly to keep using a particular distribution. |
| `wsl_home` | Absolute Linux path to the Codex profile in that distribution. With `null`, use that process's `CODEX_HOME` or `~/.codex`. |
| `reference_file`, `reference_date` | Optional historical report path and its date in `YYYY-MM-DD` form. Set both or leave both `null`. The report must be a compatible inventory HTML file with an embedded JSON history list. |

Changing `data_dir` selects a different database. It does not migrate saved decisions. To carry your library to another computer, stop the app and copy the database privately into the new data directory. Update the machine-specific settings there. Keep historical reports private and preserve their date and row order, which identify saved reviews. A Git checkout alone contains no personal inventory.

## Use the library

1. Choose **Refresh local** after activity in the desktop app or CLI. Reloading a tab reuses the server's snapshot. **Sources** gives distinct counts, timestamps, skipped sources and coverage notes. Its origin breakdown uses the recorded originator and falls back to the source field. A source label alone cannot always distinguish CLI, app and editor usage.
2. Press `/` to focus the search box. Search by title, alias, ID, project name, folder, repository, account, origin or note. Editing the query switches to **All** and resets the source and record filters. Sorting and matrix filters persist. Choose **All ratings** to remove the visibility restriction. Narrow by tab or source afterward. Select a record for evidence and reopening guidance. The app never runs a suggested Codex resume command.
3. Use **Review** for overlaps, low counts, job prefixes and saved reviews. In **List**, select a record and choose **Review & notes**. For a suggested pair, choose **Compare**, then **Prefer this project** to fill in a preference for the original selection. Choose a decision and **Save locally**. Preferences never merge records or change membership. Use **Add project** for a missing name. Manual IDs are independent local IDs.
4. **Reference** shows the configured report's names without running its scripts. Its tab includes the configured month and day. Without a configured report, the tab is empty and **Sources** shows it as skipped. A missing or unreadable configured report appears as unavailable. **Job prefix** matches job or jobs followed by a space, hyphen or underscore. Historical rows never contribute to project or session totals.
5. **Import export** accepts a selected account ZIP or recognized JSON or JSONL file. Use a distinct label per account and workspace. Reusing a label replaces that label's snapshot, including with partial input. Invalid ZIPs, invalid JSON arrays and inputs with no accepted records leave prior data intact. Check **Sources** after import. Local refresh preserves imports. The browser sends the file to this computer's loopback server only.
6. **Export CSV** downloads all filtered rows across pages, including IDs, sources and decisions. Spreadsheet formula prefixes are quoted defensively. Treat downloads and backups as private.

## Compare conversations

Search in Inventory to highlight matching text. A labeled excerpt explains matches in fields such as folders, aliases, notes and linked project names. Select a record to see **Search matches** in its details. Searches ignore capitalization and accept either slash direction in paths.

Check two project boxes in **List** or **Visibility matrix**, then click **Compare selected**. The first check sets A and the second sets B. You can change searches, filters, tabs or pages between checks. Remove either selection or use **Clear selection** to start over. The picks last only until the page reloads. Sessions and historical references have no project checkbox.

Alternatively select **Compare** and choose A and B directly. The keyword field above the dropdowns filters both lists. The project picker starts with the Inventory search when opened from Inventory and searches the same project metadata. Source and section choices also match their member records. Changing this field keeps the displayed pair until you choose a group. **Clear filter** restores all choices. The separate conversation search narrows the diagram's list. The list grows as you make the window taller.

Choose **Largest matches for A** to see up to six alternatives ranked by the number of shared IDs plus suggested pairs across the full inventory. The swap button reverses the comparison.

- [Projects](http://127.0.0.1:8765/#compare) includes only conversations linked unambiguously to each project. You can also use **Compare conversations** from a project or from the existing two-record dialog. **Refers to** means the Codex record names a ChatGPT project ID. **Referred to by** is the reverse lookup from that same evidence. Neither changes conversation membership.
- [Sources](http://127.0.0.1:8765/#compare-sources) compares profiles, available imports, the ChatGPT cache and desktop index subsets. Windows against Desktop index / both products shows which profile sessions the desktop has indexed. Only matching local profile IDs and non-missing ChatGPT catalog entries count in that index group. The CLI label uses the recorded source field. Codex Desktop origin uses the explicit originator. An indexed item might be absent from a particular client.
- [Sections](http://127.0.0.1:8765/#compare-sections) reads recognized desktop custom groups and pins. It includes directly placed conversations and the linked conversations of member projects, deduplicated within each group. A chat pinned separately can also belong to a project in a custom section. **Other desktop projects** is calculated from projects outside those groups. Expand **Projects in these sections** to inspect the members. Settings can be incomplete. Web synchronization is unverified.

Each small dot is one conversation. The center of each envelope is a group label. Blue and green identify sessions exclusive to A and B. Purple shows records with the same product and session ID in both groups. Click any dot or list row for the title, metadata, project links, visibility evidence, suggested partner and reopening guidance. Zoom for dense clusters. The search box and filter buttons narrow the list and fade other nodes. Choose **Unpaired** to review work that the current rule leaves unmatched before retiring a group.

**Suggest pairs by** controls dashed links between different IDs. **Title similarity** first pairs equal normalized titles with meaningful words. It then pairs titles sharing at least two significant words and at least half of their distinct combined words, taking the strongest matches first. Folder and repository modes use equal normalized working folders or recorded repositories. One example per conversation is shown. Ties may have other plausible matches. The paired filter counts conversations, so one dashed link contributes two rows. **Exact IDs only** turns suggestions off. Coverage shows how many conversations on each side have either an exact match or a suggested partner. No message bodies are compared. High coverage is a reason to inspect the evidence before making a decision. No conversation moves or project changes are executed.

## Visibility matrix

Open [Projects](http://127.0.0.1:8765/#visibility-projects) or [Sessions](http://127.0.0.1:8765/#visibility-sessions) while the server is running on its default port. Alternatively select the **Projects** or **Sessions** tab and choose **Visibility matrix** beside **List**. Each row covers one record. The five columns are ChatGPT App, Codex App, ChatGPT Web, Codex CLI (WSL) and Codex CLI (Windows). The two app columns refer to different views of the Windows desktop app. Select any rating for the reason and evidence. The list and comparison panels also show ratings. Select the record name in the matrix to open its details.

| Rating      | Meaning                                                                                      |
| ----------- | -------------------------------------------------------------------------------------------- |
| Confirmed   | You saw the exact record there and saved a dated check. Visibility could have changed since. |
| Expected    | A local listing, matching CLI origin or usual account sync supports the inference.           |
| Possible    | Access depends on configuration, client support, an older snapshot or a related record.      |
| Unavailable | The interface does not expose that type of listing in normal use.                            |
| Unknown     | There is too little evidence. Missing records can reflect gaps in coverage.                  |

Use the interface dropdown to highlight a column and the rating dropdown to filter on that column. With **Any interface**, one matching cell qualifies a row. **Export CSV** includes all five ratings, their basis and reasons across every filtered page. Historical reference names have no visibility ratings.

Use **I saw it here** after checking the exact item in the named interface. **Clear confirmation** returns to the computed rating. Both actions affect only local manager data. Checks are scoped to the product, record type, ID, interface, known account and workspace information, and relevant local profile when present. If the scope changes, an older check can be retained but hidden. A check on a project never confirms its sessions. A **Linked only** cell leads to a different project ID. Verify the linked record in its own row. Unsupported listings and links to other IDs cannot be marked as seen for the selected record.

### How the ratings are computed

- A project means a named listing. The shared desktop Projects view can show local projects. The CLI works in a directory and has no named project list. A CLI session can be present even when its project's CLI cell says Unavailable.
- A session means an individual conversation in history or archives. ChatGPT and Codex histories are separate. ChatGPT sidebar and catalog IDs support inferred desktop availability. Web ratings assume ordinary sync in the matching account and workspace. A cache hit does not prove successful sync. Codex Cloud is outside the ChatGPT Web column.
- Windows Codex sessions are matched by exact ID against the desktop's local_thread_catalog, excluding missing candidates. The catalog supplies evidence for existing sessions only. WSL access from desktop depends on the connected environment. Each CLI uses evidence from its own profile. An unobserved ID in another profile stays Unknown. A saved thread and matching CLI origin support Expected. Actual resume compatibility is untested.
- Visibility is recalculated by visibility.py. It never treats a common name, path, preferred project, origin label alone or export alone as an observation in a running interface. Archived or conflicting states are called out where relevant. An observed ID proves only the source record exists. No live account queries or automatic resume commands run.

The rules follow the [Projects and chats guide](https://learn.chatgpt.com/docs/projects), [ChatGPT and Codex history guidance](https://help.openai.com/en/articles/20001275-agentic-tools-in-chatgpt) and [CLI resume reference](https://learn.chatgpt.com/docs/developer-commands?surface=cli). Review these assumptions when app behavior or the scanned schemas change.

## Architecture and evidence

- scan.py reads allowlisted metadata from temporary copies of the Windows state, settings and chat catalog databases plus any WAL. It checks for changes during copying and opens the copies using SQLite read-only and query-only modes. This avoids side effects on source shared memory. The same scanner runs through WSL stdin under the distribution's Python, without an installation there. Missing threads can be recovered from the first line of rollout files only. Header dates use file modification time as an estimate. Other lines, history logs, credential stores, browser cookies and network APIs are outside the inventory.
- inventory.py combines observations in memory by record type, product and stable ID. Account and workspace fields, when present, remain attached to each observation. The importer assumes IDs are stable across views within a product. Use a single account context when comparing ambiguous reused IDs. Identical names with different IDs stay separate. A referenced ID lacking a project record gets an unnamed entry. Explicit legacy mappings can identify an older spelling of a Codex ID. A Codex reference to a ChatGPT project links the two records while keeping their counts separate.
- Only one unambiguous project ID gives a linked session. Explicit desktop projectless records or null export project_id fields without another reference indicate unassigned. Absent fields and null cached catalog links are unknown. Contradictory links or archive flags are conflicts. Missing archive data remains unknown. Activity is the latest observed linked session time, with the project's own timestamp shown separately.
- Windows paths and WSL drive mounts are compared case-insensitively, while Linux paths retain case. Same or descendant folders suggest possible associations. Overlaps include shared roots, normalized names, prefixes of at least five characters and close names using Python SequenceMatcher at 0.86 or above for names of at least five characters. These hints do not establish membership.
- exports.py recognizes conversations, chats, projects, project-shaped gizmos and explicitly labeled Codex threads and tasks, including numbered files and common list wrappers. It skips unrecognized ZIP members. A g-p- reference is treated as a project reference. Other template IDs are hints. Unknown filenames and generic task files are excluded. Selected files are limited to 2 GiB, recognized ZIP entries to 4 GiB combined. Large individual JSON records and wrappers have additional parser limits. JSONL can skip malformed rows. No real account export was available for validation.
- manager.py serves fixed assets and same-origin POST endpoints. Local scan results stay in memory. Decisions, visibility checks, manual entries and imported metadata persist in `manager.sqlite` under the configured data directory. Back up this file after stopping the app. Source IDs that disappear retain their saved decisions for later reappearance.

## Privacy and limits

The database, private notes and CSV files are not encrypted by this app. Use a trusted local Windows account. Other processes on this computer could access a loopback server. Temporary database copies can contain other columns, and selected export files can include full messages. Copies and upload buffers are removed on normal completion. Abrupt termination can leave temporary data. Avoid sharing the private directory or handoff. Titles can contain excerpts of requests. No conversation bodies are saved as fields. Do not expose this server to a network.

This is a snapshot of recognized local records. There is no live web inventory or authoritative cloud count. Desktop caches can be partial, stale, signed into another account, or missing deleted, archived, remote or never-cached work. Sources flags database or WAL modification times and import times older than seven days as possibly stale. This heuristic cannot measure cloud freshness. A scan across multiple databases is not a single atomic snapshot. Recheck after concurrent source updates. Low counts do not prove a project is empty. Internal formats can change. No moves, merges, archive changes or deletions are implemented.

## Validation

Run `py -3.12 -B -m unittest -v` from the project folder. Some tests open a temporary loopback port. With Node.js installed, run `node --check ui/app.js` and `node --check ui/compare.js`. The optional `py -3.12 -B smoke.py` requires the Python Playwright package and its Chromium browser. Neither Node.js nor Playwright is required to run the library.

The tests use synthetic data. They cover WSL selection, a live WAL fixture, unchanged source bytes and modification times, repeated imports, conflict handling, persistence, folder equivalence, archive flags, visibility checks, invalid replacement and browser interactions. The optional local investigation notes in `private/FINDINGS.md` are excluded from the repository.
