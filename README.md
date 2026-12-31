# ChatGPT/Codex Project Library

Project library is a single-user inventory for ChatGPT and Codex. It reads local metadata and optional account exports. You can search, compare records, inspect individual conversations on demand and save decisions without changing your ChatGPT or Codex data.

The browser tab reads **ChatGPT Projects**. The header shows the library name and version. The [ChatGPT app icon](ui/chatgpt.png) belongs to [OpenAI](https://openai.com/brand/). It is an unmodified copy of the Windows desktop app icon from OpenAI.Codex 26.1218.14179.0, served locally to identify the product. This independent library has no affiliation with OpenAI.

## Start and stop

Use Python 3.11 or later and a browser. The app uses the Python standard library. No sign-in or package installation is required. On Windows, open PowerShell in the folder containing `manager.py` and run

```powershell
py -3.12 -B .\manager.py
```

If the Python launcher is unavailable, use `python -B .\manager.py` with a compatible Python on your path. On Linux or macOS, run `python3 -B manager.py` in the project folder. The Windows host can inventory both Windows and one WSL distribution. Starting directly in Linux, WSL or macOS scans that environment only. The five visibility columns stay the same. A native Linux or macOS session does not count as Windows or WSL CLI evidence.

Open [Project library](http://127.0.0.1:8765/) if the browser does not open automatically. Leave the console running. Closing the tab leaves the server running. Press Ctrl+C in that console to stop it. If the port is already in use, check for a running copy before starting another.

If **Refresh local** reports "Cannot reach Project library" or "Failed to fetch", keep the tab open. Check that the server is running at the address in the tab. On Windows, double-click [start-server.cmd](start-server.cmd) in the project folder to start a stopped server without opening another tab. Leave its window open and click **Refresh local** in the original tab. If you used a custom port or settings file, use the same startup options again. Reloading the tab clears selections. If a save was interrupted, check whether it took effect before repeating it.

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

## Refresh notices

Choose a source name in the banner or the **Sources** table to jump to its **What to do** guidance. **See Sources for guidance** opens the coverage table. Expand **Scan details** on a source card for the underlying scanner notes.

- **Sources not scanned** includes optional exports, disabled sources and unavailable sources. If you see **Account export (optional)**, local scans still work. Choose **Import export** only if you want to add history from an account export.
- **Last update over 7 days ago** means the database or its write-ahead log last changed more than seven days ago, or an import is more than seven days old. Compare **Scanned** with **Database last changed**. An idle WSL profile can have a successful scan and an old database. If you expected newer sessions, check the distribution and profile path, then choose **Refresh local**. For a dated import, choose a newer export if needed.
- **Partial coverage** in blue is expected for the ChatGPT cache. The desktop sidebar and cached chat list can omit conversations. If something is missing, check the same account and workspace in ChatGPT App or ChatGPT Web, including archived chats. Import an account export if you want to supplement the cache. Amber highlights identify sources that were skipped, unavailable, older than seven days or only partly read.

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

Changing `data_dir` selects a different database. It does not migrate saved decisions. To carry your library to another computer, stop the app and copy the database privately into the new data directory. Update the machine-specific settings there. A Git checkout alone contains no personal inventory.

## Use the library

1. Choose **Refresh local** after activity in the desktop app or CLI. Reloading a tab reuses the server's snapshot. **Sources** gives distinct counts, timestamps, skipped sources and coverage notes. Its origin breakdown uses the recorded originator and falls back to the source field. A source label alone cannot always distinguish CLI, app and editor usage.
2. Press `/` to focus the search box. Search by title, alias, ID, project name, folder, repository, account, origin or note. On **Selected**, **Sections** and **Companions**, editing the query stays within the current tab and keeps the filters. Elsewhere, editing the Inventory query switches to **All** and resets the source and record filters. The desktop section filter persists. Sorting and matrix filters persist. Choose **All ratings** to remove the visibility restriction. Narrow by tab or source afterward. Select a record for evidence and reopening guidance. The app never runs a suggested Codex resume command.
3. Use **Review** for overlaps, low counts, job prefixes and saved reviews. In **List**, select a record and choose **Review & notes**. For a suggested pair, choose **Compare**, then **Prefer this project** to fill in a preference for the original selection. Choose a decision and **Save locally**. Preferences never merge records or change membership. Use **Add project** for a missing name. Manual IDs are independent local IDs.
4. **Job prefix** finds projects whose names begin with job or jobs followed by a space, hyphen or underscore.
5. **Import export** accepts a selected account ZIP or recognized JSON or JSONL file. Use a distinct label per account and workspace. Reusing a label replaces that label's snapshot, including with partial input. Invalid ZIPs, invalid JSON arrays and inputs with no accepted records leave prior data intact. Check **Sources** after import. Local refresh preserves imports. The browser sends the file to this computer's loopback server only.
6. **Export CSV** downloads all filtered rows across pages, including IDs, sources and decisions. Spreadsheet formula prefixes are quoted defensively. Treat downloads and backups as private.

#### Desktop sections

Open [Sections](http://127.0.0.1:8765/#sections) to expand or collapse the desktop groups. The rows are projects and individually placed conversations. A group total includes known conversations linked to its projects. A direct pin and a project assignment can apply to the same conversation. Each group counts that conversation once. **Other desktop projects** is calculated from desktop projects outside custom sections and pins and excludes chats directly placed elsewhere. Source coverage can be incomplete.

Choose a group in **All desktop sections** and switch to **Sessions** to see its conversations, including those reached through projects. The filter also works in List and Visibility matrix. Search includes recorded section names. **Select expanded rows** checks only the visible groups. CSV includes all matching records, once per ID, even in collapsed groups. **Compare sections** opens the conversation map. Desktop placements never set Web pins or Web visibility.

#### Prepare a desktop section move

The Manager can prepare and verify a move of one existing desktop project. **Move to section** is disabled because this local server has no supported command for placing a whole project in a desktop sidebar section. The [Codex app server](https://learn.chatgpt.com/docs/app-server) describes section moves for individual threads. Moving a thread would change a different item.

1. In Inventory, select the project row to show its details. **Prepare move** uses the focused project only, regardless of which boxes are checked. Choose an existing destination. A sole eligible section is preselected. **Other desktop projects** is a calculated group. Pins and the current section are excluded as destinations.
2. Review the project, destination and current linked session count. Change the placement using the desktop project's **Section** menu, or use **Copy request** and send it in an existing Codex App chat when ready. Sending the request authorizes the change. Manager never sends it. The request uses the desktop project and section IDs. The local project ID can differ from its Inventory ID. No project name, path, account ID, note or conversation text is copied.
3. Return to **Refresh and verify** in the preview. Closing the preview leaves **Review or verify move** in this tab. Verification refreshes the inventory and checks the placement and linked session IDs. An inconclusive check is a reason to inspect the desktop app before asking for another move. This checks the desktop snapshot only. Web placement remains unverified.

The preview is temporary. Dismissing the reminder, starting another preview or reloading the tab drops the previous comparison. These actions cannot undo a native change. If the project is pinned, its identity or account is ambiguous, or no suitable section was found, **Prepare move** is disabled with an explanation. Check desktop settings, then choose **Refresh local**.

#### Companion projects and Web checks

Open [Companions](http://127.0.0.1:8765/#companions) for one row per named ChatGPT or Codex project record. The summary counts relationships across the entire inventory. Filtering changes the rows below it. A ChatGPT project may already appear on both Web and desktop. A local Codex project can refer to that ChatGPT project by ID. [OpenAI's project guide](https://learn.chatgpt.com/docs/projects?surface=app) describes the combined desktop listing, local folders and separate histories.

- **Linked by ID** means the Codex project names an exact ChatGPT project ID found in the inventory. **Refers to** and **Referred to by** show its direction. The two records retain separate chat counts. **ChatGPT ID only** means the reference could not be resolved. Missing links can reflect limited coverage. A link alone cannot establish shared chats, files or synchronized edits.
- **Review for convergence** highlights projects with matching or similar names, including pairs within a product. The library ignores case, spaces and punctuation. For normalized names of at least five characters it also checks for prefixes, reordered words and a character similarity ratio of at least 0.86. **Name matches without a link** isolates suggestions lacking an exact project reference. Open **Compare**, then **Compare conversations** to inspect the evidence.
- Use **Check on Web** or **Check in app** to find ChatGPT projects without a saved check for that interface. **Zero linked ChatGPT chats** is a count from the local inventory. **Web shows no chats** requires an explicit observation. In **Record Web check**, verify the project in the matching account and workspace, choose what you saw for chats and pinning, and confirm that you saw the project. Saving replaces the previous Web check. Leave unverified details unchecked. **ChatGPT Web > Clear confirmation** removes the check and its details.
- In **Review & notes**, choose **Find companion** or **Standalone** to track a decision locally. Search for the existing project before creating anything elsewhere. The library does not create a counterpart, move chats, merge projects or modify either sidebar.

#### Sort and interpret membership

Inventory can sort the whole result set by activity in either direction, name A-Z or Z-A, or fewest or most known links. This includes mixed **All** results and the visibility matrix. Records with no date appear last in either date order. A project's linked session list follows the Inventory sort.

| Record | What counts as a link |
| --- | --- |
| Project | Each distinct session unambiguously assigned to this project. |
| Session | Each distinct project ID reported for the session. A conflict can name multiple IDs. |

Both **Unknown** and **Unassigned** have zero known project links. **Unknown** means the sources left membership unresolved. **Unassigned** requires explicit evidence of no project. Neither tells you about pins, custom sections, working folders or archive status. **Fewest links** groups zero counts first and breaks ties alphabetically. Use **Membership unknown** to see just the unresolved sessions.

#### Inspect one conversation

1. In **Inventory**, select a session. In **Compare**, select a conversation dot or list entry. Choose **Inspect conversation** in either detail view.
2. **Preview** shows the first and latest available user requests and the latest assistant reply, or an update if no reply was found. **All messages** shows up to 25 entries per page. Choose oldest or recent first. **Find in messages** searches the loaded conversation across pages. **Preview** clears this search.
3. For local Codex, choose a profile if more than one was observed. **Read profile** looks for the same ID in current or archived transcript files. If no usable text is found it checks the profile's history database. When a file supplies text and a database exists, **Check history database** lets you inspect that version separately. Counts can differ. **Read profile** returns to the default lookup.
4. For ChatGPT cache entries and imported metadata, choose **Inspect export...** and select an account ZIP, JSON or JSONL file containing the conversation. This one-time lookup also works for supported Codex exports. It checks product and ID, reads the current branch of a message mapping or a supported messages list, and leaves existing imports unchanged. Choose the matching account and workspace. If you have no export, use **How to reopen** in the details.
5. Close the reader to clear the displayed messages and return to the same selection. Click the shaded area outside a conversation, reader, comparison or visibility popup to dismiss just the top popup. **Close** and Escape also work. Clicking outside a form leaves it open to protect unsaved edits. After updating the application, restart the Python server and reload open browser tabs so the scripts and server match.

Only supported user and assistant text appears. Assistant counts include progress updates. Tool records, hidden reasoning, system instructions, image content and attachments are excluded. Files may be incomplete, contain only a header or have a different history from the database. The reader skips unsupported entries and limits a response to 20,000 messages or 12,582,912 text characters. It flags truncation at these limits. Inspection never resumes a session or marks an interface as confirmed.

#### Open the original conversation

Use **How to reopen** in Inventory, side-by-side comparisons and the Compare map. The recorded originating interface comes first when the evidence identifies one of the five interfaces. Otherwise the order is **Confirmed**, **Expected**, then **Possible** from **Where to look**. Ties favor a direct link or exact command, then a matching profile. Expand **Alternative** to see other supported choices.

The desktop catalog can index a CLI session. The recorded Codex origin and its Windows or WSL profile take priority over indexing. An editor or extension can also be the origin. The ChatGPT cache does not distinguish App from Web origin. When both are equally rated and available, the app appears first. Confirming just Web puts Web first. A visibility check records where you saw the item. It does not establish where you started it.

Choose **Inspect conversation** and then a destination above the preview. The buttons also work when the local record contains only metadata. No client opens until you choose one. If an ID occurs on two hosts, the preview starts with the preferred profile. Selecting the WSL copy removes the Windows desktop link.

| Session | Open action |
| --- | --- |
| ChatGPT App | **Open in ChatGPT App** sends the conversation ID to the registered Windows desktop launcher when available. Otherwise search the matching account and workspace by title. |
| ChatGPT Web | **Open in ChatGPT Web** is a browser link. Click to open a new tab or right-click to copy the address. |
| Codex App | **Open in Codex App** uses the [documented local thread link](https://learn.chatgpt.com/docs/app/commands) for the exact ID on Windows or a native host. For WSL-only conversations, check the connected host manually. |
| Codex CLI (Windows) | In Windows PowerShell, check that the Windows profile matches the one shown. Run the displayed command manually if you want to resume that exact session. |
| Codex CLI (WSL) | Use the Linux CLI inside the named distribution and match the displayed profile. The scan checks for an executable at `~/.local/bin/codex`, then checks the WSL command path. It skips candidates resolving under `/mnt/`. If neither qualifies, it withholds the command. |

The CLI command uses [resume with a session UUID](https://learn.chatgpt.com/docs/developer-commands?surface=cli). Only a matching local profile can supply a command. The manager never runs it, supplies a prompt, chooses the latest session or forks a chat. It withholds commands for archived or conflicting archive records. If `CODEX_HOME` is unset, check the default `.codex` folder under your home directory on that host. File detection alone does not prove the CLI can resume a given session.

For projects, locate the existing listing. The manager never opens a folder to recreate a project or uses a related project as a substitute. A matching name, folder or suggested pair cannot supply a conversation link. If a destination shows a blank chat, an unexpected title or a missing ID, stop before sending anything or creating a project. Check the profile, account, workspace and archive, then refresh the inventory.

The private web address is `https://chatgpt.com/c/<conversation-id>`. The manager appends `?no_universal_links=1` to request that the link stay in the browser. Both destinations refer to the same ChatGPT history in the matching account and workspace. [Codex has separate history](https://help.openai.com/en/articles/20001275-agentic-tools-in-chatgpt). A local Codex thread ID alone cannot establish a ChatGPT web address. Neither action sends a prompt or creates a public share link.

The Windows ChatGPT action uses the `chatgpt-desktop.exe` execution alias and the app's declared `chatgpt.com` URI handler arguments. This behavior was checked against the OpenAI.Codex 26.1218.6710.0 package and may change. If the alias is missing or disabled, the web option remains available.

The destination uses its own signed-in account, workspace and local profile. Check those if a link opens the wrong view. Opening a client can cause normal client activity such as syncing or marking a chat read. The manager cannot confirm what opened. Use the visibility controls separately to record what you actually saw.

## Compare conversations

Inventory, the visibility matrix, selection labels and Compare use the same name, suggested interface and last eight ID characters. For example, two projects might read `North trail / Codex App / a1b2c3d4` and `North trail / ChatGPT App or ChatGPT Web / 3c4d5e6f`. The interface follows **How to reopen**. When App and Web have equal support and the origin is unknown, both appear. Only a dated check counts as **Confirmed**. Search by interface name to find these labels.

**Source** tells you where the evidence came from, such as the Windows profile or ChatGPT cache. One source can include sessions from different interfaces. **Compare > Sources** groups records by evidence source. Record identity uses the kind, product and full ID throughout. A change in the label leaves that identity intact.

Search in Inventory to highlight matching text. A labeled excerpt explains matches in fields such as folders, aliases, notes and linked project names. Select a record to see **Search matches** in its details. Searches ignore capitalization and accept either slash direction in paths.

Both **List** and **Visibility matrix** show a folder for a project and a speech bubble for a session. Hover over an icon to check the product and type. Click the name for details. Check any combination of rows to select them.

- **Ctrl-click** (Command-click on Mac) on a record name toggles its checkbox. **Shift-click** selects a range on the current page. **Select page** checks or clears the current page only.
- Checks survive searches, filters, sorts, view changes, paging and **Refresh local** while the records still exist. **Selected** keeps the current search and filters. Its badge counts all checked records. If some are hidden, the results count shows how many match. **Show all selected** clears the search and filters without unchecking anything. **Export CSV** exports the matching selection across all pages. Uncheck individual rows or choose **Clear selection**. Reloading the browser tab clears the checks.
- With two projects, **Compare selected** opens the conversation map in selection order, A then B. With two sessions or a project and a session, it opens their details side by side. You can inspect either conversation there.
- With three or more records, **Compare in matrix** clears the search and filters to show all checked records together in the visibility matrix. The conversation map still compares two groups at a time.

Check exactly two projects in Inventory. **Compare**, **Compare selected** and **Compare conversations** on either checked project open them as A and B in check order. **Inventory selection** indicates an exact match. You can swap or change the groups without changing the checks. Choose **Use Inventory selection** to restore the checked pair.

Alternatively select **Compare** and choose A and B directly. The keyword field above the dropdowns filters both lists. The project picker starts with the Inventory search unless it would hide a selected project. In that case only the Compare filter clears. Both searches use the same project metadata. Source and section choices also match their member records. Changing this field keeps the displayed pair until you choose a group. **Clear filter** restores all choices. The separate conversation search narrows the diagram's list. The list grows as you make the window taller.

Choose **Largest matches for A** to see up to six alternatives ranked by the number of shared IDs plus suggested pairs across the full inventory. The swap button reverses the comparison.

- [Projects](http://127.0.0.1:8765/#compare) includes only conversations linked unambiguously to each project. You can also use **Compare conversations** from a project or from the existing two-record dialog. **Refers to** means the Codex record names a ChatGPT project ID. **Referred to by** is the reverse lookup from that same evidence. Neither changes conversation membership.
- [Sources](http://127.0.0.1:8765/#compare-sources) compares profiles, available imports, the ChatGPT cache and desktop index subsets. Windows against Desktop index / both products shows which profile sessions the desktop has indexed. Only matching local profile IDs and non-missing ChatGPT catalog entries count in that index group. The CLI label uses the recorded source field. Codex Desktop origin uses the explicit originator. An indexed item might be absent from a particular client.
- [Sections](http://127.0.0.1:8765/#compare-sections) reads recognized desktop custom groups and pins. It includes directly placed conversations and the linked conversations of member projects, deduplicated within each group. A chat pinned separately can also belong to a project in a custom section. **Other desktop projects** is calculated from projects outside those groups. Expand **Projects in these sections** to inspect the members. Settings can be incomplete. Web synchronization is unverified.

Each small dot is one conversation. The center of each envelope is a group label. Blue and green identify sessions exclusive to A and B. Purple shows records with the same product and session ID in both groups. Click any dot or list row for the title, metadata, project links, visibility evidence, suggested partner and reopening guidance. Zoom for dense clusters. The search box and filter buttons narrow the list and fade other nodes. Choose **Unpaired** to review work that the current rule leaves unmatched before retiring a group.

**Suggest pairs by** controls dashed links between different IDs. **Title similarity** first pairs equal normalized titles with meaningful words. It then pairs titles sharing at least two significant words and at least half of their distinct combined words, taking the strongest matches first. Folder and repository modes use equal normalized working folders or recorded repositories. One example per conversation is shown. Ties may have other plausible matches. The paired filter counts conversations, so one dashed link contributes two rows. **Exact IDs only** turns suggestions off. Coverage shows how many conversations on each side have either an exact match or a suggested partner. No message bodies are compared. High coverage is a reason to inspect the evidence before making a decision. No conversation moves or project changes are executed.

The group dropdowns can be ordered by name or size in either direction. The conversation list can prioritize paired or unpaired entries or use any Inventory sort. Expand **Largest matches for A** to switch between the six largest and six smallest nonzero matches. These controls leave the underlying comparison unchanged.

## Visibility matrix

Open [Projects](http://127.0.0.1:8765/#visibility-projects) or [Sessions](http://127.0.0.1:8765/#visibility-sessions) while the server is running on its default port. Alternatively select the **Projects** or **Sessions** tab and choose **Visibility matrix** beside **List**. Each row covers one record. The five columns are ChatGPT App, Codex App, ChatGPT Web, Codex CLI (WSL) and Codex CLI (Windows). The two app columns refer to different views of the Windows desktop app. Select any rating for the reason and evidence. The list and comparison panels also show ratings. Select the record name in the matrix to open its details.

In **Where to look**, the entire row takes the rating color. The same color covers the corresponding matrix cell. Green means Confirmed, blue Expected, amber Possible, lavender Unknown and gray Unavailable. Select any row to see the evidence.

**ChatGPT App** and **ChatGPT Web** refer to two ways of accessing the same account's ChatGPT history. The manager has no independent web inventory. Comparing **Windows** with **ChatGPT cache / sidebar and index** compares local Codex sessions with ChatGPT sessions. To see which Windows Codex IDs the desktop indexed, compare **Windows** with **Desktop index / both products** instead. One desktop index can contain both histories.

Ratings cover sidebar listings, history and archives. A Codex session in the desktop index is **Possible** in the ChatGPT App sidebar. Without that evidence the sidebar rating is **Unknown**. The Codex reopening route remains separate. [OpenAI's desktop guidance](https://help.openai.com/en/articles/20001275-agentic-tools-in-chatgpt) distinguishes Codex history from ChatGPT history. Seeing a Codex session in a desktop project does not establish a Web copy.

| Rating      | Meaning                                                                                      |
| ----------- | -------------------------------------------------------------------------------------------- |
| Confirmed   | You saw the exact record there and saved a dated check. Visibility could have changed since. |
| Expected    | A local listing, matching CLI origin or usual account sync supports the inference.           |
| Possible    | Access depends on configuration, client support, an older snapshot or a related record.      |
| Unavailable | The interface does not expose that type of listing in normal use.                            |
| Unknown     | There is too little evidence. Missing records can reflect gaps in coverage.                  |

Use the interface dropdown to highlight a column and the rating dropdown to filter on that column. With **Any interface**, one matching cell qualifies a row. **Export CSV** includes all five ratings, their basis and reasons across every filtered page.

Use **I saw it here** after checking the exact item in the named interface. **Clear confirmation** returns to the computed rating. Both actions affect only local manager data. Checks are scoped to the product, record type, ID, interface, known account and workspace information, and relevant local profile when present. If the scope changes, an older check can be retained but hidden. A check on a project never confirms its sessions. A **Linked only** cell leads to a different project ID. Verify the linked record in its own row. Unsupported listings and links to other IDs cannot be marked as seen for the selected record.

### How the ratings are computed

- A project means a named listing. The shared desktop Projects view can show local projects. The CLI works in a directory and has no named project list. A CLI session can be present even when its project's CLI cell says Unavailable.
- A session means an individual conversation in a sidebar, history or archives. ChatGPT and Codex histories are separate. ChatGPT sidebar and catalog IDs support inferred desktop availability. Web ratings assume ordinary sync in the matching account and workspace. A cache hit does not prove successful sync. Codex Cloud is outside the ChatGPT Web column.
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

- inspection.py checks each requested Codex ID against the selected profile's scanned sessions. It verifies the rollout header and restricts file lookup to the configured profile. For each speaker it prefers message events and falls back to response items or older flat messages. The database reader uses a temporary snapshot of `thread_history_1.sqlite` and its WAL, selecting `userMessage` and `agentMessage` from `thread_items` in rollout order by exact thread ID. The history database can be large. Allow enough temporary space for a full copy on the host handling the read.

## Privacy and limits

Reader text can contain private material. It is displayed as plain text and kept out of Inventory search, CSV, comparisons, decision records and application logs. The manager sends reader responses only over loopback with caching disabled. Closing the dialog releases the reader's message list. This does not guarantee secure erasure of browser memory or temporary files.

The database, private notes and CSV files are not encrypted by this app. Use a trusted local Windows account. Other processes on this computer could access a loopback server. Temporary database copies can contain other columns, and selected export files can include full messages. Copies and upload buffers are removed on normal completion. Abrupt termination can leave temporary data. Avoid sharing the private directory or handoff. Titles can contain excerpts of requests. No conversation bodies are saved as fields. Do not expose this server to a network.

This is a snapshot of recognized local records. There is no live web inventory or authoritative cloud count. Desktop caches can be partial, stale, signed into another account, or missing deleted, archived, remote or never-cached work. Sources flags database or WAL modification times and import times older than seven days as possibly stale. This heuristic cannot measure cloud freshness. A scan across multiple databases is not a single atomic snapshot. Recheck after concurrent source updates. Low counts do not prove a project is empty. Internal formats can change. No moves, merges, archive changes or deletions are implemented.

## Validation

Run `py -3.12 -B -m unittest -v` from the project folder. Some tests open a temporary loopback port. With Node.js installed, run `node --check ui/app.js`, `node --check ui/compare.js` and `node --check ui/reader.js`. The optional `py -3.12 -B smoke.py` requires the Python Playwright package and its Chromium browser. Neither Node.js nor Playwright is required to run the library.

The tests use synthetic data. They cover WSL selection, a live WAL fixture, unchanged source bytes and modification times, repeated imports, conflict handling, persistence, folder equivalence, archive flags, visibility checks, invalid replacement and browser interactions. The optional local investigation notes in `private/FINDINGS.md` are excluded from the repository.
