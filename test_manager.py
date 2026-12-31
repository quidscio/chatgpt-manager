import io
import http.client
import threading
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
import zipfile

from exports import inspect_export, read_export
from inspection import inspect_session, read_profile
from inventory import Store, assemble, folder_key, scan_all, scan_wsl
from settings import ROOT, Settings, load_settings, startup
from scan import add, local, source, wsl_cli
from manager import Manager, open_chatgpt
from visibility import APP, CHAT, WEB, WINDOWS, WSL, INTERFACES


def sample():
    s = source("Windows", "Synthetic home")
    s["platform"] = "windows"
    add(s, "Project", "Codex", "p1", "North trail", "projects", folders=["C:/work/trail"],
        backing="g-p-t", desktop="local-projects")
    add(s, "Project", "Codex", "p2", "North trail", "projects", folders=["/mnt/c/Work/Trail"])
    add(s, "Session", "Codex", "a", "Field notes", "threads", updated=1700000000,
        links=["p1"], folders=["C:/work/trail"], archived=True, desktop="catalog")
    add(s, "Session", "Codex", "b", "New route", "threads", folders=["/mnt/c/work/trail/src"])
    c = source("ChatGPT cache", "Synthetic cache", "Partial")
    c["platform"] = "chatgpt"
    add(c, "Project", "ChatGPT", "g-p-t", "Trail atlas", "sidebar", desktop="sidebar")
    add(c, "Session", "ChatGPT", "c", "Draft", "catalog", links=["g-p-t"], desktop="catalog")
    return [s, c]


def imported():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("projects.json", '{"projects":[{"id":"g-p-t","name":"Trail atlas"}]}')
        z.writestr("conversations-001.json", json.dumps([
            dict(id="c", title="Draft", gizmo_id="g-p-t", is_archived=True, workspace_id="team"),
            dict(id="a", title="Draft", project_id=None, archived=False),
            dict(id="z", title="Unknown", mapping={"messages": "not retained"*10000}),
            dict(id="d", title="Other", gizmo_id="g-example")]))
        z.writestr("codex/threads.jsonl", '{"id":"a","project_id":"p1","title":"More"}\n')
        z.writestr("other.json", "ignored")
    stream.seek(0)
    return read_export(stream, "account.zip", "team")


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_paths(self):
        self.assertEqual(folder_key(r"\\?\C:\Apps\A"), folder_key("/mnt/c/apps/a/"))
        self.assertNotEqual(folder_key("/home/a"), folder_key("/home/A"))
        self.assertEqual(folder_key(r"\\?\UNC\Srv\Share"), folder_key("//srv/share"))

    def test_wsl_cli_location(self):
        # The checkout itself may be on /mnt/c. Model the resolved Linux home separately.
        binary = self.root / ".local/bin/codex"
        def resolve(path):
            return "/home/test/.local/bin/codex" if path == binary else str(path)
        with patch("scan.Path.home",return_value=self.root), patch("scan.shutil.which") as which, \
                patch("scan.os.path.realpath",side_effect=resolve):
            which.return_value = "/mnt/c/tools/codex"
            self.assertEqual(wsl_cli(),"unknown")
            which.return_value = "/usr/local/bin/codex"
            self.assertEqual(wsl_cli(),"path")
            binary.parent.mkdir(parents=True)
            binary.touch(mode=0o755)
            which.return_value = "/mnt/c/tools/codex"
            with patch("scan.os.access",return_value=True):
                self.assertEqual(wsl_cli(),"home")
                with patch("scan.os.path.realpath",return_value="/mnt/c/tools/codex"):
                    self.assertEqual(wsl_cli(),"unknown")
            with patch("scan.os.access",return_value=False):
                self.assertEqual(wsl_cli(),"unknown")

    @patch("inventory.subprocess.run")
    def test_wsl_selection(self, run):
        self.assertEqual(scan_wsl(Settings(wsl_enabled=False))["status"], "Skipped")
        run.assert_not_called()
        run.return_value.stdout = b'[{"distro":"sample"}]'
        self.assertEqual(scan_wsl(Settings())["label"], "WSL / sample")
        self.assertEqual(run.call_args.args[0][:2], ["wsl.exe", "--exec"])
        run.return_value.stdout = b'[{}]'
        opts = Settings(wsl_distro="alternate", wsl_home="/data/custom home")
        self.assertEqual(scan_wsl(opts)["label"], "WSL / alternate")
        self.assertEqual(run.call_args.args[0][:4], ["wsl.exe", "-d", "alternate", "--exec"])
        self.assertEqual(run.call_args.args[0][-1], "/data/custom home")

    def test_portable_settings(self):
        # A copy of the tracked example must work without any private files.
        config = self.root / "settings.json"
        config.write_bytes((ROOT / "config.example.json").read_bytes())
        with patch.dict("os.environ", CODEX_HOME=str(self.root / "profile")):
            s = load_settings(config)
        self.assertEqual(s.codex_home, self.root / "profile")
        self.assertEqual(s.data_dir, self.root / "private")
        self.assertFalse(s.data_dir.exists())
        config.write_text(json.dumps(dict(codex_home="sample home", data_dir="library", port=8901,
                                          open_browser=False, wsl_enabled=False)))
        args = ["--config", str(config)]
        s = startup(args)
        self.assertEqual(s.port, 8901)
        self.assertFalse(s.open_browser)
        self.assertFalse(s.wsl_enabled)
        self.assertEqual(s.data_dir, self.root / "library")
        self.assertEqual(s.codex_home, self.root / "sample home")
        override = startup(args + ["--port", "0", "--browser", "--wsl", "demo"])
        self.assertEqual(override.port, 0)
        self.assertTrue(override.open_browser and override.wsl_enabled)
        self.assertEqual(override.wsl_distro, "demo")
        self.assertEqual(startup(args), s)

    def test_invalid_settings(self):
        config = self.root / "settings.json"
        for bad in [dict(port=True), dict(port=-1), dict(open_browser="no"), dict(extra=1),
                    dict(codex_home="profile", data_dir="profile/sub"), dict(wsl_home="relative"),
                    dict(wsl_distro=123), dict(data_dir="")]:
            config.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                load_settings(config)

    @patch("inventory.sys.platform", "linux")
    def test_native_profile_is_not_windows(self):
        home = self.root / "profile"
        folder = home / "sessions"
        folder.mkdir(parents=True)
        uid = "b"*36
        (folder / f"rollout-{uid}.jsonl").write_text(json.dumps({"id":uid,"timestamp":"2025-01-01"}))
        settings = Settings(codex_home=home, data_dir=self.root)
        with patch.dict("os.environ", WSL_DISTRO_NAME=""), patch("inventory.subprocess.run") as run:
            scans = scan_all(settings)
            self.assertEqual([s["platform"] for s in scans], ["native", "chatgpt"])
            v = assemble(scans,{})["items"][0]["visibility"]
            self.assertEqual(v[WINDOWS]["status"], "Unknown")
            self.assertEqual(v[WSL]["status"], "Unknown")
            run.assert_not_called()

    def test_distinct(self):
        d = assemble(sample(), {})
        self.assertEqual(d["totals"]["Project"], 3)
        self.assertEqual(d["totals"]["Session"], 3)
        self.assertEqual(len(d["items"]), d["totals"]["Project"] + d["totals"]["Session"])
        a, b, t, u = d["items"][:4]
        self.assertEqual(a["linked"], [t["key"]])
        self.assertFalse(b["linked"])
        self.assertEqual(a["last"], t["updated"])
        self.assertIn("Shared folder", a["related"][b["key"]])
        self.assertIn("Refers to", a["related"]["Project/ChatGPT/g-p-t"])
        reverse = next(r for r in d["items"] if r["key"] == "Project/ChatGPT/g-p-t")
        self.assertEqual(reverse["related"][a["key"]], ["Referred to by"])
        self.assertEqual(u["state"], "Unknown")
        self.assertEqual(len(u["hints"]), 2)

    def test_persistent(self):
        db = self.root / "test.sqlite"
        store = Store(db)
        s = imported()
        for _ in range(2):
            store.put("export", "team", s)
        uid = store.manual("Camp", "", "team")
        store.review(dict(key=uid, decision="Keep", aliases="peak", notes="update", preferred=uid))
        store.db.close()
        store = Store(db)
        self.addCleanup(store.db.close)
        d = store.build(sample())
        self.assertEqual(len(store.get("export")), 1)
        self.assertEqual(d["totals"]["Project"], 4)
        self.assertEqual(d["totals"]["Session"], 6)
        self.assertEqual(d["totals"]["archiveArchived"], 2)
        self.assertEqual(d["totals"]["Unassigned"], 1)
        self.assertEqual(d["totals"]["Unknown"], 3)
        rows = {r["key"]: r for r in d["items"]}
        self.assertEqual(rows[uid]["review"]["aliases"], "peak")
        self.assertEqual(rows[uid]["review"]["preferred"], uid)
        self.assertEqual(rows["Session/ChatGPT/c"]["observations"][-1]["workspace"], "team")
        self.assertNotIn("not retained", json.dumps(d))

    def test_incomplete(self):
        s = read_export(io.BytesIO(b'{"id":"x"}\n{}\n'), "conversations.jsonl", "team")
        self.assertEqual(s["status"], "Partial")
        self.assertEqual(len(s["rows"]), 1)
        for bad in [b'[{"id":"x"}', b'[]', b'{"mapping":{}}']:
            with self.assertRaises(ValueError):
                read_export(io.BytesIO(bad), "conversations.json", "team")

    def test_conflict(self):
        d = sample()
        add(d[1], "Session", "ChatGPT", "c", "Draft", "secondary", links=["other"])
        result = assemble(d, {})
        self.assertEqual(result["totals"]["Conflict"], 1)
        self.assertEqual(result["totals"]["Linked"], 1)

    def test_visibility_matrix(self):
        d = assemble(sample(), {})
        cells = {r["uid"]:r["visibility"] for r in d["items"]}
        self.assertEqual(tuple(d["interfaces"]), ("ChatGPT App", "Codex App", "ChatGPT Web",
                                                  "Codex CLI (WSL)", "Codex CLI (Windows)"))
        self.assertEqual(len(cells), 6)
        for v in cells.values():
            self.assertEqual(tuple(v), INTERFACES)
            self.assertTrue(all(c["reason"] and c["status"] != "Confirmed" for c in v.values()))
        self.assertEqual(cells["p1"][APP]["status"], "Expected")
        self.assertEqual(cells["p1"][WEB]["status"], "Possible")
        self.assertEqual(cells["p2"][WEB]["status"], "Unavailable")
        self.assertEqual(cells["p1"][WINDOWS]["status"], "Unavailable")
        self.assertEqual(cells["g-p-t"][WEB]["status"], "Expected")
        self.assertEqual(cells["g-p-t"][APP]["status"], "Possible")
        self.assertEqual(cells["c"][APP]["status"], "Unavailable")
        self.assertEqual(cells["c"][CHAT]["status"], "Expected")
        self.assertIn("archived", cells["a"][APP]["reason"])
        self.assertEqual(cells["a"][CHAT]["status"], "Possible")
        self.assertIn("shared sidebar", cells["a"][CHAT]["reason"])
        self.assertEqual(cells["b"][CHAT]["status"], "Unknown")
        self.assertEqual(cells["a"][WEB]["status"], "Unavailable")
        self.assertEqual(cells["b"][WSL]["status"], "Unknown")

    def test_visibility_profiles(self):
        scans = sample()
        linux = source("WSL / sample", "/home/demo/.codex")
        linux["platform"] = "wsl"
        add(linux, "Session", "Codex", "t1", "Field notes", "threads",
            origin="cli", folders=["/mnt/c/work/trail"])
        add(linux, "Session", "Codex", "b", "New route", "threads", origin="codex-tui")
        items = assemble(scans+[linux], {})["items"]
        v = {r["uid"]:r["visibility"] for r in items}
        self.assertEqual(v["t1"][WSL]["status"], "Expected")
        self.assertEqual(v["t1"][WINDOWS]["status"], "Unknown")
        self.assertEqual(v["t1"][APP]["status"], "Possible")
        self.assertEqual(v["b"][WINDOWS]["status"], "Possible")
        self.assertEqual(v["b"][WSL]["status"], "Expected")
        self.assertEqual(v["a"][WSL]["status"], "Unknown")

    def test_visibility_export_and_missing_project(self):
        s = imported()
        add(s, "Session", "ChatGPT", "x", "Missing", "export", links=["g-p-missing"])
        v = {r["key"]:r["visibility"] for r in assemble([s], {})["items"]}
        self.assertEqual(v["Project/ChatGPT/g-p-missing"][CHAT]["status"], "Unknown")
        self.assertEqual(v["Session/ChatGPT/c"][WEB]["status"], "Possible")
        self.assertEqual(v["Session/Codex/a"][APP]["status"], "Unknown")

    def test_confirmation_is_scoped_and_reversible(self):
        file = self.root / "checks.sqlite"
        store = Store(file)
        scans = sample()
        uid = store.manual("North trail", "", "")
        store.review(dict(key=uid, decision="Separate"))
        data = dict(key="Project/Codex/p1", interface=APP, seen=True)
        store.confirm(store.build(scans), data)
        store.db.close()
        store = Store(file)
        self.addCleanup(store.db.close)
        def ratings():
            return {r["key"]:r["visibility"] for r in store.build(scans)["items"]}
        v = ratings()
        self.assertEqual(v[data["key"]][APP]["status"], "Confirmed")
        self.assertEqual(v[data["key"]][APP]["estimate"], "Expected")
        self.assertEqual(v[data["key"]][CHAT]["status"], "Expected")
        self.assertEqual(v[uid][APP]["status"], "Unknown")
        self.assertEqual(v["Project/Codex/p2"][APP]["status"], "Possible")
        scans[0]["location"] = "Different profile"
        self.assertEqual(ratings()[data["key"]][APP]["status"], "Expected")
        scans[0]["location"] = "Synthetic home"
        store.confirm(store.build(scans), dict(data,seen=False))
        self.assertEqual(ratings()[data["key"]][APP]["status"], "Expected")
        self.assertEqual(store.get("review")[uid]["decision"], "Separate")
        with self.assertRaises(ValueError):
            store.confirm(store.build(scans), dict(data,interface=WINDOWS))
        with self.assertRaises(ValueError):
            store.confirm(store.build(scans), dict(data,interface=WEB))

    def test_web_project_checks_and_companion_plans(self):
        scans = sample()
        path = self.root / "checks.sqlite"
        store = Store(path)
        key = "Project/ChatGPT/g-p-t"
        web = dict(chats="No chats shown", pin="Pinned")
        request = dict(key=key, interface=WEB, seen=True, web=web)
        store.confirm(store.build(scans),request)
        store.review(dict(key=key, decision="Revisit", companion="Find companion"))
        store.db.close()
        store = Store(path)
        self.addCleanup(store.db.close)
        def project():
            return next(r for r in store.build(scans)["items"] if r["key"] == key)
        result = project()
        self.assertEqual(result["visibility"][WEB]["web"],web)
        self.assertEqual(result["visibility"][WEB]["status"],"Confirmed")
        self.assertEqual(result["visibility"][CHAT]["status"],"Expected")
        self.assertEqual(result["review"]["companion"],"Find companion")
        self.assertEqual(result["linked"],["Session/ChatGPT/c"])
        for changes in (dict(interface=CHAT),dict(key="Project/Codex/p1"),dict(key="Session/ChatGPT/c"),
                        dict(web=dict(chats="Invented",pin="")),dict(web={"pin":"Pinned"})):
            with self.assertRaises(ValueError):
                store.confirm(store.build(scans),dict(request,**changes))
        scans[1]["rows"][0]["workspace"]="different"
        self.assertNotIn("web",project()["visibility"][WEB])
        scans[1]["rows"][0]["workspace"]=""
        store.confirm(store.build(scans),dict(request,web=dict(chats="Chats shown",pin="Not pinned")))
        self.assertEqual(project()["visibility"][WEB]["web"]["pin"],"Not pinned")
        store.confirm(store.build(scans),dict(key=key,interface=WEB,seen=False))
        self.assertNotIn("web",project()["visibility"][WEB])
        self.assertEqual(project()["visibility"][WEB]["status"],"Expected")
        self.assertEqual(project()["review"]["companion"],"Find companion")

    def test_convergence_does_not_assign_a_companion(self):
        scans = sample()
        for i,name in enumerate(("North-trail","North trail 2","Trail North","North trall","South fork")):
            add(scans[1],"Project","ChatGPT",str(i),name,"test",desktop="sidebar")
        row = next(r for r in assemble(scans,{})["items"] if r["key"]=="Project/Codex/p1")
        for i in range(4):
            self.assertEqual(row["related"]["Project/ChatGPT/"+str(i)],["Same name" if i==0 else "Similar name"])
        self.assertNotIn("Project/ChatGPT/4",row["related"])
        self.assertEqual(row["related"]["Project/ChatGPT/g-p-t"],["Refers to"])
        self.assertEqual(row["linked"],["Session/Codex/a"])

    def test_loopback_and_bad_replacement(self):
        store = Store(self.root / "test.sqlite")
        self.addCleanup(store.db.close)
        store.put("export", "team", imported())
        with Manager(Settings(port=0, data_dir=self.root), store) as server:
            server.scans = sample()
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                def send(path, body, headers):
                    conn = http.client.HTTPConnection(server.host, timeout=5)
                    conn.request("POST", path, body, headers)
                    response = conn.getresponse()
                    result = response.status, json.loads(response.read())
                    conn.close()
                    return result
                good = {"Origin": server.url, "X-Inventory": "1"}
                self.assertEqual(send("/inventory", "", {})[0], 403)
                self.assertEqual(send("/open-app", "{}", {})[0], 403)
                self.assertEqual(send("/open-app", '{"key":"Session/Codex/a"}', good)[0], 400)
                self.assertEqual(send("/inventory", "", dict(good, Host="other"))[0], 403)
                self.assertEqual(send("/inventory", "", dict(good, Origin="null"))[0], 403)
                code, payload = send("/inventory", "", good)
                self.assertEqual(code, 200)
                self.assertEqual(payload["totals"]["Session"], 6)
                request = json.dumps(dict(key="Session/Codex/a", source=0))
                self.assertEqual(send("/inspect", request, {})[0], 403)
                self.assertEqual(send("/inspect", request.replace("Codex/a", "Codex/other"), good)[0], 400)
                self.assertEqual(send("/inspect", request.replace("Session", "Project"), good)[0], 400)
                export = '[{"id":"c","messages":[{"role":"user","content":"Only in reader"}]}]'
                check = {**good, "X-File": "conversations.json", "X-Session": "Session/ChatGPT/c"}
                code, preview = send("/inspect-export", export, check)
                self.assertEqual((code, preview["messages"][0]["text"]), (200, "Only in reader"))
                self.assertEqual(send("/inventory", "", good)[1], payload)
                headers = {**good, "X-File": "conversations.json", "X-Scope": "team"}
                self.assertIn("error", send("/import", "[", headers)[1])
                self.assertEqual(store.build(sample())["totals"]["Session"], 6)
            finally:
                server.shutdown()

    @patch("manager.os.startfile",create=True)
    @patch("manager.chatgpt_launcher")
    def test_desktop_target(self, launcher, start):
        uid = str(uuid4())
        sources = sample()
        add(sources[1], "Session", "ChatGPT", uid, "Example", "catalog")
        add(sources[1], "Session", "ChatGPT", uid + "?redirect=bad", "Invalid", "catalog")
        inventory = assemble(sources, {})
        key = "Session/ChatGPT/" + uid
        for bad in ["Session/Codex/a", "Project/ChatGPT/g-p-t", key+"?redirect=bad",
                    "Session/ChatGPT/"+str(uuid4()), "Session/ChatGPT/c"]:
            with self.assertRaises(ValueError):
                open_chatgpt(inventory, bad)
        launcher.return_value = None
        self.assertIn("error", open_chatgpt(inventory, key))
        start.assert_not_called()
        launcher.return_value = self.root / "chatgpt-desktop.exe"
        self.assertTrue(open_chatgpt(inventory, key)["requested"])
        start.assert_called_once_with(str(launcher.return_value),
            arguments="--app-uri-handler --single-argument https://chatgpt.com/c/" + uid)
        start.side_effect = OSError()
        self.assertIn("error", open_chatgpt(inventory, key))

    def test_history_read_only(self):
        uid = str(uuid4())
        home = self.root / "codex"
        home.mkdir()
        db = sqlite3.connect(home / "thread_history_1.sqlite")
        self.addCleanup(db.close)
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE thread_items(thread_id,item_type,item_json,rollout_ordinal,created_at_ms);
        """)
        for i, item in enumerate([
            dict(type="userMessage", content=[dict(type="text", text="Hello"), dict(type="image", text="skip")]),
            dict(type="agentMessage", text="Checking", phase="commentary"),
            dict(type="reasoning", text="skip"),
            dict(type="agentMessage", text="Done", phase="final_answer"),
            dict(type="commandExecution", text="skip")
        ]):
            db.execute("INSERT INTO thread_items VALUES (?,?,?,?,?)", (uid, item["type"], json.dumps(item), i, 1700000000000))
        db.execute("INSERT INTO thread_items SELECT 'other',item_type,item_json,rollout_ordinal,created_at_ms FROM thread_items")
        db.commit()
        def fingerprint():
            return {f.name:(f.read_bytes(), f.stat().st_mtime_ns) for f in home.iterdir() if f.is_file()}
        before = fingerprint()
        scans = sample()
        add(scans[0], "Session", "Codex", uid, "Example", "threads")
        settings = Settings(data_dir=self.root, codex_home=home)
        key = "Session/Codex/" + uid
        for bad in (1, -1, False, 99):
            with self.assertRaises(ValueError):
                inspect_session(scans, settings, key, bad)
        data = inspect_session(scans, settings, key, 0)
        self.assertEqual([m["text"] for m in data["messages"]], ["Hello","Checking","Done"])
        self.assertTrue(data["messages"][1]["update"])
        sessions = home / "sessions"
        sessions.mkdir()
        file = sessions / ("rollout-example-" + uid + ".jsonl")
        file.write_text(json.dumps(dict(id=uid, timestamp="test")) + "\n" +
                        json.dumps(dict(type="message", role="user", content="File text")))
        original = file.read_bytes(), file.stat().st_mtime_ns
        self.assertTrue(inspect_session(scans, settings, key, 0)["hasHistory"])
        self.assertEqual(inspect_session(scans, settings, key, 0, True), data)
        self.assertEqual((file.read_bytes(), file.stat().st_mtime_ns), original)
        self.assertFalse(read_profile(home, str(uuid4()), self.root)["messages"])
        self.assertEqual(fingerprint(), before)
        self.assertEqual(list(self.root.glob("inventory-*")), [])

    def test_rollout(self):
        uid = str(uuid4())
        root = self.root / "archived_sessions"
        root.mkdir()
        file = root / ("rollout-2026-" + uid + ".jsonl")
        def write(*items):
            file.write_text("\n".join(map(json.dumps, items)))
        def read():
            return [m["text"] for m in read_profile(self.root, uid)["messages"]]
        user = dict(type="message", role="user", content=[dict(type="input_text", text="request")])
        answer = dict(type="message", role="assistant", content=[dict(type="output_text", text="answer")])
        write(dict(id=str(uuid4()),timestamp="test"), user)
        self.assertEqual(read(), [])
        write(dict(id=uid,timestamp="test"), dict(user,content="<environment_context>"), user, answer)
        self.assertEqual(read(), ["request","answer"])
        write(dict(type="session_meta",payload=dict(id=uid)),
              dict(type="response_item",payload=user),
              dict(type="event_msg",payload=dict(type="user_message",message="request")),
              dict(type="response_item",payload=dict(answer,recipient="tool")),
              dict(type="response_item",payload=dict(answer,role="developer")),
              dict(type="response_item",payload=answer))
        self.assertEqual(read(), ["request","answer"])

    @patch("inspection.sys.platform", "win32")
    @patch("inspection.subprocess.run")
    def test_reader_wsl(self, run):
        uid = str(uuid4())
        wsl = source("WSL / test", "/custom profile")
        wsl.update(platform="wsl", distro="test")
        add(wsl,"Session","Codex",uid,"Example","header")
        run.return_value.stdout = b'{"messages":[]}'
        inspect_session([wsl], Settings(wsl_enabled=True), "Session/Codex/"+uid, 0)
        self.assertEqual(run.call_args.args[0][-3:], ["--inspect","/custom profile",uid])
        self.assertEqual(run.call_args.args[0][:3], ["wsl.exe","-d","test"])
        compile(run.call_args.kwargs["input"], "wsl-reader", "exec")

    def test_export_branch(self):
        def node(parent, role, text, hidden=False):
            return dict(parent=parent, message=dict(author=dict(role=role),
                        content=dict(content_type="text", parts=[text]),
                        metadata=dict(is_visually_hidden_from_conversation=hidden)))
        row = dict(id="demo",current_node="4",mapping={
            "0":node(None,"system","excluded"), "1":node("0","user","hello"),
            "2":node("1","assistant","other branch"), "3":node("1","assistant","hidden",True),
            "4":node("3","assistant","reply")})
        stream = io.BytesIO()
        with zipfile.ZipFile(stream,"w") as z:
            z.writestr("codex/threads.json", json.dumps([dict(row,current_node="2")]))
            z.writestr("conversations-002.json", json.dumps([row]))
        data = inspect_export(stream,"account.zip","Session/ChatGPT/demo")
        self.assertEqual([m["text"] for m in data["messages"]], ["hello","reply"])
        self.assertFalse(inspect_export(stream,"account.zip","Session/ChatGPT/other")["messages"])

    def test_local_read_only(self):
        home = self.root
        db = sqlite3.connect(home / "state_5.sqlite")
        self.addCleanup(db.close)
        db.executescript("""
          PRAGMA journal_mode=WAL;
          CREATE TABLE threads(id, source, name, archived, project_id, cwd, git_origin_url, first_user_message);
          CREATE TABLE projects(id, name);
          CREATE TABLE project_roots(project_id, path);
          INSERT INTO projects VALUES ('new','Example');
          INSERT INTO project_roots VALUES ('new','C:/demo');
          INSERT INTO threads VALUES ('u','cli','Other',0,NULL,'',NULL,'');
          INSERT INTO threads VALUES ('v','subagent','Agent',0,NULL,'',NULL,'');
        """)
        # Synthetic userinfo and query must be stripped before displaying a remote.
        marker = uuid4().hex
        remote = f"https://sample:{marker}@example.invalid/work.git?q={marker}"
        db.execute("INSERT INTO threads VALUES ('t','cli','Label',1,NULL,'C:/demo',?,'private body')",
                   (remote,))
        db.commit()
        g = sqlite3.connect(home / ".codex-global-state.sqlite")
        g.execute("CREATE TABLE settings(key,value)")
        for k, v in {"local-projects":{"old":{"name":"Example"}},
                     "app-server-project-id-by-legacy-project-id-by-host":{"host":{"old":"new"}},
                     "thread-project-assignments":{"t":{"projectId":"old"}},
                     "projectless-thread-ids":["u"],
                     "sidebar-custom-sections-v3":{"account":{"sections":[dict(
                         id="custom",name="Demo",itemKeys=["codex:project:old",
                            "codex:thread:local:u","codex:thread:remote:t","chatgpt:project:missing"])]}},
                     "pinned-thread-ids":["t"]}.items():
            g.execute("INSERT INTO settings VALUES (?,?)", (k, json.dumps(v)))
        g.commit()
        g.close()
        (home / "sqlite").mkdir()
        catalog = sqlite3.connect(home / "sqlite/codex.db")
        catalog.executescript("""
          CREATE TABLE local_thread_catalog(thread_id, source_kind, missing_candidate,
              display_title, source_updated_at, project_id, host_id);
          INSERT INTO local_thread_catalog(thread_id,source_kind,missing_candidate)
            VALUES ('t','cli',0), ('u','vscode',1), ('ghost','vscode',0);
        """)
        catalog.close()
        folder = home / "archived_sessions"
        folder.mkdir()
        uid = "a"*36
        (folder / f"rollout-{uid}.jsonl").write_text(json.dumps({"id":uid,"timestamp":"2025-01-01"})+"\nprivate body")
        def fingerprint():
            return {p.name:(p.stat().st_mtime_ns, p.read_bytes()) for p in home.rglob("*") if p.is_file()}
        before = fingerprint()
        for _ in range(2):
            result = assemble(local(home, "Windows", True, scratch=self.root), {})
            self.assertEqual(before, fingerprint())
            self.assertEqual(result["totals"]["Session"], 3)
            self.assertEqual(result["totals"]["Unassigned"], 1)
            self.assertEqual(result["totals"]["archiveArchived"], 2)
            self.assertEqual(result["totals"]["Linked"], 1)
            groups = result["sources"][0]["sections"]
            self.assertEqual(groups[0]["keys"], ["Project/Codex/new", "Session/Codex/u"])
            self.assertEqual(groups[0]["missing"], 2)
            self.assertEqual(groups[1]["keys"], ["Session/Codex/t"])
            self.assertEqual(result["sources"][0]["unmatchedCatalog"], 1)
            self.assertEqual(next(r for r in result["items"] if r["uid"] == "t")["observations"][0]["sourceKind"], "cli")
            self.assertNotIn("private body", json.dumps(result))
            self.assertIn("example.invalid/work.git", json.dumps(result))
            self.assertNotIn(marker, json.dumps(result))
            v = {r["uid"]:r["visibility"] for r in result["items"]}
            self.assertEqual(v["t"][APP]["status"], "Expected")
            self.assertEqual(v["u"][APP]["status"], "Possible")
            self.assertNotIn("ghost", v)
            self.assertEqual(v["new"][APP]["status"], "Expected")


if __name__ == "__main__":
    unittest.main()
