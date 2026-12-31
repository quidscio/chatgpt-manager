"""Optional browser test using installed Playwright and synthetic sources only."""
import csv
import json
import tempfile
import threading
from uuid import uuid4
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
from inventory import Store
from settings import Settings
from manager import Manager
from scan import add, source
from test_manager import sample

store = Store(Path(":memory:"))
with tempfile.TemporaryDirectory() as tmp, patch("manager.scan_all", return_value=sample()), Manager(
        Settings(port=0, codex_home=Path(tmp), data_dir=Path(tmp)), store) as server:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width":1360,"height":890})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        el = page.locator
        page.route("**/inventory",lambda r:r.abort("connectionrefused"),times=1)
        page.goto(server.url)
        expect(el("#status")).to_contain_text(server.host)
        expect(el("#status")).to_contain_text("start-server.cmd")
        expect(el("#summary")).to_have_text("Inventory unavailable.")
        expect(el("#manual")).to_be_disabled()
        expect(el("#import")).to_be_disabled()
        el("#refresh").click()
        expect(el("#summary")).to_contain_text("3 projects / 3 sessions")
        expect(el("#manual")).to_be_enabled()
        expect(el("#import")).to_be_enabled()
        colors = {}
        def check_highlights(selector):
            ratings = el(selector).evaluate_all("""els=>els.map(e=>[
              e.querySelector('.rating').textContent,getComputedStyle(e).backgroundColor,
              e.tagName==='TD'||e.offsetWidth===e.parentElement.clientWidth
            ])""")
            assert ratings
            for status, color, full in ratings:
                assert full and color not in ("rgba(0, 0, 0, 0)", "rgb(255, 255, 255)")
                assert colors.setdefault(status,color)==color

        expect(el("#detail .whyButton")).to_have_count(5)
        el('[data-id="Project/Codex/p1"]').click()
        expect(el("#detail .firstRoute b")).to_have_text("Codex App / Windows")
        expect(el("#detail .reopen")).not_to_contain_text("ChatGPT Web")
        expect(el("#detail .reopen .resumeCommand")).to_have_count(0)
        check_highlights("#detail .whyButton")
        el("[data-tab=All]").click()
        def order(selector):
            return el(selector).evaluate_all("els=>els.map(e=>e.dataset.id||e.dataset.conv||e.value)")
        el("#sort").select_option("Name A-Z")
        names = order(".record")
        el("#sort").select_option("Name Z-A")
        assert order(".record") == names[::-1]
        el("#sort").select_option("Fewest links")
        assert order(".record")[:2] == ["Session/Codex/b","Project/Codex/p2"]
        expect(el("#detail")).to_contain_text("do not say whether")
        el("#sort").select_option("Most links")
        assert order(".record")[-2:] == ["Session/Codex/b","Project/Codex/p2"]
        el("#sort").select_option("Oldest first")
        el("#sort").select_option("Recent first")
        el('[data-id="Session/ChatGPT/c"]').click()
        el("#detail [data-inspect]").click()
        expect(el("#readerStatus")).to_contain_text("Only metadata")
        text = [{"role":"user","content":"<b>Example</b>"},{"role":"assistant","content":"Reply"}]
        el("#readerFile").set_input_files(dict(name="conversations.json",mimeType="application/json",
                                                buffer=json.dumps([dict(id="c",messages=text)]).encode()))
        expect(el("#messages .message")).to_have_count(2)
        expect(el(".message.request div")).to_have_text("<b>Example</b>")
        expect(el(".message.request div b")).to_have_count(0)
        el("#closeReader").click()
        expect(el("#messages")).to_be_empty()
        # Both record types use the same icons and selection controls in either view.
        def inventory_icons(parent):
            return el(parent+" [data-pick]").evaluate_all("""boxes=>Object.fromEntries(boxes.map(box=>{
                const icon=box.closest('.matrixTitle,.resultRow').querySelector('.icon');
                return [box.dataset.pick,[icon.className,icon.querySelector('path').getAttribute('d')]];
            }))""")
        icons=inventory_icons("#list")
        assert len(icons)==6 and icons["Session/Codex/a"]!=icons["Project/Codex/p1"]
        assert icons["Session/Codex/a"]!=icons["Session/ChatGPT/c"]
        el('#list [data-pick="Session/Codex/b"]').check()
        el('#list [data-id="Session/ChatGPT/c"]').click(modifiers=["Control"])
        expect(el("#selectedCount")).to_have_text("2")
        el("#matrixView").click()
        assert inventory_icons("#matrix")==icons
        expect(el("#matrix [data-pick]:checked")).to_have_count(2)
        assert el("#pickPage").evaluate("box=>box.indeterminate")
        el("#compareSelected").click()
        expect(el("#pair article h2")).to_have_text(["New route","Draft"])
        expect(el("#pair .reopen")).to_have_count(2)
        expect(el("#pair .reopen").last).to_contain_text("App or Web origin unknown")
        expect(el("#pair [data-prefer]")).to_have_count(0)
        expect(el("#graphPair")).to_be_hidden()
        el("#pair [data-inspect]").last.click()
        expect(el("#readerTitle")).to_have_text("Draft")
        el("#closeReader").click()
        el("#close").click()
        el('#matrix [data-pick="Project/Codex/p1"]').check()
        expect(el("#selectedCount")).to_have_text("3")
        el("#query").fill("New route")
        expect(el("#matrix [data-pick]:checked")).to_have_count(1)
        el("#compareSelected").click()
        expect(el("#selectedTab")).to_have_attribute("aria-pressed","true")
        expect(el("#matrix [data-pick]")).to_have_count(3)
        expect(el("#pickPage")).to_be_checked()
        el('#matrix [data-pick="Session/ChatGPT/c"]').click()
        expect(el("#matrix [data-pick]")).to_have_count(2)
        el("#compareSelected").click()
        expect(el("#pair article h2")).to_have_text(["New route","North trail"])
        expect(el("#pair [data-prefer]")).to_have_count(0)
        el("#close").click()
        el("#clearSelection").click()
        expect(el("#selectedTab")).to_be_hidden()
        expect(el("#matrix [data-pick]")).to_have_count(6)
        el("#matrix [data-pick]").first.check()
        el("#matrix [data-pick]").nth(3).click(modifiers=["Shift"])
        expect(el("#matrix [data-pick]:checked")).to_have_count(4)
        el("#listView").click()
        expect(el("#list [data-pick]:checked")).to_have_count(4)
        el("#pickPage").check()
        expect(el("#list [data-pick]:checked")).to_have_count(6)
        el("#pickPage").uncheck()
        expect(el("#list [data-pick]:checked")).to_have_count(0)
        # Two same-name projects must retain their IDs and check order across entry points.
        def check_pair(keys, labels):
            expect(el("#fromInventory")).to_be_visible()
            for side,key,label in zip("AB",keys,labels):
                picker=el("#group"+side)
                expect(picker).to_have_value(key)
                expect(picker).to_have_attribute("title",label)
                assert picker.evaluate("e=>e.selectedOptions[0].text").startswith(label+" (")
                assert not picker.evaluate("e=>e.selectedOptions[0].hidden")
        el("#query").fill("Codex App")
        el("[data-tab=Project]").click()
        expect(el("#list .record")).to_have_count(2)
        same_name=["Project/Codex/p2","Project/Codex/p1"]
        for key in same_name:
            el('#list [data-pick="'+key+'"]').check()
        labels=el("#selectionNames button span").all_text_contents()
        assert labels==["North trail / Codex App / p2","North trail / Codex App / p1"]
        el('#list [data-id="Project/Codex/p1"]').click()
        el("#detail [data-map]").click()
        check_pair(same_name,labels)
        el("#swapGroups").click()
        expect(el("#groupA")).to_have_value(same_name[1])
        el("[data-use-selection]").click()
        check_pair(same_name,labels)
        el("[data-tab=Project]").click()
        el("#clearSelection").click()
        el('#list [data-pick="Project/Codex/p2"]').check()
        el("#query").fill("ChatGPT Web")
        el("[data-tab=Project]").click()
        expect(el("#list .recordMeta")).to_have_text("ChatGPT App or ChatGPT Web / g-p-t")
        expect(el("#list .sourceHint")).to_have_text("Source - ChatGPT cache")
        el('#list [data-pick="Project/ChatGPT/g-p-t"]').check()
        labels=el("#selectionNames button span").all_text_contents()
        el("[data-tab=Compare]").click()
        keys=[same_name[0],"Project/ChatGPT/g-p-t"]
        check_pair(keys,labels)
        expect(el("#groupQuery")).to_have_value("")
        el("#groupA").select_option(value="Project/Codex/p1")
        expect(el("[data-use-selection]")).to_be_visible()
        el("[data-tab=Project]").click()
        expect(el("#query")).to_have_value("ChatGPT Web")
        el("#matrixView").click()
        expect(el("#matrix .recordMeta")).to_have_text("ChatGPT App or ChatGPT Web / g-p-t")
        el("[data-tab=Compare]").click()
        check_pair(keys,labels)
        el("[data-tab=Project]").click()
        el("#clearSelection").click()
        # Inventory selections are independent of the focused detail and survive searches.
        el("#query").fill("WORK")
        expect(el('#list [data-pick^="Project/"]')).to_have_count(2)
        expect(el('#list [data-pick^="Session/"]')).to_have_count(2)
        expect(el('#list [data-id="Project/Codex/p1"] .searchHit strong')).to_have_text("Folder")
        expect(el('#list [data-id="Project/Codex/p1"] mark')).to_have_text("work")
        el('#list [data-pick="Project/Codex/p1"]').check()
        expect(el("#compareSelected")).to_be_disabled()
        el("#query").fill("atlas")
        expect(el('#list [data-id="Project/ChatGPT/g-p-t"] mark')).to_have_text("atlas")
        expect(el('#list [data-id="Session/ChatGPT/c"] .searchHit strong')).to_have_text("Project")
        el('#list [data-pick="Project/ChatGPT/g-p-t"]').check()
        expect(el("#compareSelected")).to_be_enabled()
        el("#query").fill("trail")
        expect(el('#list [data-pick="Project/Codex/p2"]')).to_be_enabled()
        el("#matrixView").click()
        expect(el('#matrix [data-pick]:checked')).to_have_count(2)
        expect(el('#matrix [data-open="Project/Codex/p1"] mark')).to_have_text("trail")
        el("#compareSelected").click()
        expect(el("#groupQuery")).to_have_value("trail")
        expect(el("#mapPlot .node")).to_have_count(2)
        expect(el(".rel")).to_contain_text("Refers to")
        # An offline server must leave the current comparison usable until a retry succeeds.
        groups = [el("#group"+side).input_value() for side in "AB"]
        page.route("**/refresh",lambda r:r.abort("connectionrefused"),times=1)
        el("#refresh").click()
        expect(el("#status")).to_contain_text("Showing the last inventory")
        expect(el("#status")).to_contain_text("Refresh local in this tab")
        expect(el("#refresh")).to_be_enabled()
        expect(el("#selectedCount")).to_have_text("2")
        expect(el("#mapPlot .node")).to_have_count(2)
        page.route("**/refresh",lambda r:r.fulfill(status=400,json={"error":"Test scan error"}),times=1)
        el("#refresh").click()
        expect(el("#status")).to_have_text("Test scan error")
        with page.expect_response("**/refresh"):
            el("#refresh").click()
        expect(el("#refresh")).to_be_enabled()
        expect(el("#status")).not_to_contain_text("Test scan error")
        expect(el("#selectedCount")).to_have_text("2")
        expect(el("#groupQuery")).to_have_value("trail")
        assert groups == [el("#group"+side).input_value() for side in "AB"]
        expect(el("#mapPlot .node")).to_have_count(2)
        for query, count in (("work", 2),("atlas",1),("no match",0)):
            el("#groupQuery").fill(query)
            for group in ("A","B"):
                expect(el("#group"+group+" option:not([hidden])")).to_have_count(count)
            expect(el("#mapPlot .node")).to_have_count(2)
        expect(el("#groupA")).to_be_disabled()
        el("#clearGroups").click()
        expect(el("#groupB option")).to_have_count(3)
        el("#mapSearch").fill("trail")
        expect(el("#mapRows .searchHit mark").first).to_have_text("trail")
        el("[data-tab=All]").click()
        el("[data-remove-pick]").first.click()
        expect(el("#compareSelected")).to_be_disabled()
        el("#clearSelection").click()
        el("#query").fill("")
        expect(el("#list [data-pick]:checked")).to_have_count(0)
        el("[data-tab=Project]").click()
        el("#matrixView").click()
        expect(el("#matrix thead th")).to_have_count(6)
        expect(el("#matrix .whyButton")).to_have_count(15)
        el("#legend").click()
        expect(el("#why .guide")).to_have_count(5)
        el("#closeWhy").click()
        el('#matrix [data-row="Project/Codex/p1"][data-why="ChatGPT Web"]').click()
        expect(el("#why")).to_contain_text("linked project only")
        expect(el("#confirmSeen")).to_have_count(0)
        el("[data-linked]").click()
        expect(el("#detail h2")).to_have_text("Trail atlas")
        el("#matrixView").click()
        el("#interface").select_option("Codex App")
        el("#rating").select_option("Expected")
        expect(el("#count")).to_have_text("1 results")
        cell = el('#matrix [data-why="Codex App"]')
        cell.click()
        expect(el("#why")).to_contain_text("Desktop settings")
        expect(el("#why")).to_contain_text("Inferred")
        el("#confirmSeen").click()
        expect(el("#count")).to_have_text("0 results")
        el("#rating").select_option("Confirmed")
        expect(cell).to_have_text("Confirmed")
        check_highlights("#matrix tbody td")
        with page.expect_response("**/refresh"):
            el("#refresh").click()
        expect(el("#refresh")).to_be_enabled()
        expect(cell).to_have_text("Confirmed")
        with page.expect_download() as download:
            el("#csv").click()
        with download.value.path().open(encoding="utf-8-sig",newline="") as f:
            record, = list(csv.DictReader(f))
            assert record["Codex App"] == "Confirmed"
            assert "Observed by you" in record["Codex App basis"]
            assert "Desktop settings" in record["Codex App reason"]
        cell.click()
        expect(el("#why")).to_contain_text("Observed by you")
        el("#confirmSeen").click()
        expect(el("#count")).to_have_text("0 results")
        el("#rating").select_option("")
        el("[data-tab=Session]").click()
        expect(el("#matrix .whyButton")).to_have_count(15)
        check_highlights("#matrix tbody td")
        assert set(colors)=={"Confirmed","Expected","Possible","Unknown","Unavailable"}
        assert len(set(colors.values()))==5
        el('#matrix [data-why="ChatGPT Web"][data-row="Session/Codex/a"]').click()
        expect(el("#why")).to_contain_text("separate history")
        expect(el("#confirmSeen")).to_have_count(0)
        el("#closeWhy").click()
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        el('[data-open="Session/ChatGPT/c"]').click()
        expect(el("#detail h2")).to_have_text("Draft")
        page.set_viewport_size({"width":1360,"height":890})
        el("#query").fill("North trail")
        expect(el("#count")).to_have_text("3 results")
        el("[data-compare]").first.click()
        expect(el("#pair article")).to_have_count(2)
        el("[data-prefer]").first.click()
        preferred=el("#preferred").input_value()
        choices=order("#preferred option")[1:]
        el("#preferenceOrder").select_option("Name Z-A")
        assert order("#preferred option")[1:] == choices[::-1]
        expect(el("#preferred")).to_have_value(preferred)
        el("[name=aliases]").fill("Ridge")
        el("[name=decision]").select_option("Keep")
        el("#save").click()
        expect(el("#detail")).to_contain_text("Ridge")
        with page.expect_response("**/refresh"):
            el("#refresh").click()
        el("#query").fill("Ridge")
        expect(el("#detail")).to_contain_text("Keep")
        el("#manual").click()
        el("[name=name]").fill("=Example")
        el("#save").click()
        expect(el("#detail h2")).to_have_text("=Example")
        el("#query").fill("=Example")
        with page.expect_download() as info:
            el("#csv").click()
        with info.value.path().open(encoding="utf-8-sig",newline="") as stream:
            records=list(csv.reader(stream))
            assert len(records)==2 and records[1][2]=="'=Example"
        for _ in range(2):
            el("#import").click()
            el("[name=scope]").fill("demo")
            el("#editor [type=file]").set_input_files(dict(name="conversations.json",mimeType="application/json",
                                                   buffer=b'[{"id":"extra","title":"Rain","archived":true}]'))
            el("#save").click()
            expect(el("#editor")).not_to_be_visible()
            expect(el("#sources")).to_contain_text("Export / demo")
            expect(el("#summary")).to_contain_text("4 projects / 4 sessions")
        expect(el("#nav [data-tab]:visible")).to_have_count(6)
        el("[data-tab=All]").click()
        expect(el("#count")).to_have_text("8 results")
        page.goto(server.url+"/#visibility-projects")
        expect(el("#matrix .whyButton")).to_have_count(20)
        page.goto(server.url+"/#visibility-sessions")
        expect(el("#matrix .whyButton")).to_have_count(20)
        expect(el('[data-tab="Session"]')).to_have_attribute("aria-pressed","true")
        # Paired titles with distinct IDs must stay separate, even with a project reference.
        page.set_viewport_size({"width":1360,"height":900})
        with server.lock:
            win, chat = server.scans[:2]
            win["catalogChecked"] = True
            win["sections"] = [dict(id="demo",name="Work",keys=["Project/Codex/p1"],missing=0),
                               dict(id="pin",name="Pinned",keys=["Session/Codex/a"],missing=0)]
            add(chat,"Session","ChatGPT","a","Field notes","test",links=["g-p-t"])
            add(chat,"Session","ChatGPT","d","Travel lantern notes","test",links=["g-p-t"],
                folders=["/mnt/c/work/trail"],repository="example.invalid/demo")
            add(win,"Session","Codex","e","Travel lantern notes checklist","test",links=["p1"],
                repository="example.invalid/demo")
        page.goto(server.url+"/#compare")
        page.reload()
        expect(el("#mapPlot .node")).to_have_count(5)
        expect(el("#mapPlot .pairEdge")).to_have_count(2)
        expect(el("#mapTotals")).to_contain_text("0 shared IDs")
        choices = order("#groupA option")
        el("#groupOrder").select_option("Name Z-A")
        assert order("#groupA option") == choices[::-1]
        el("#groupOrder").select_option("Name A-Z")
        el("#mapOrder").select_option("Name A-Z")
        names = order("#mapRows button")
        el("#mapOrder").select_option("Name Z-A")
        assert order("#mapRows button") == names[::-1]
        el("#mapOrder").select_option("Paired first")
        el("#candidates summary").click()
        el("#rankOrder").select_option("Smallest first")
        expect(el("#candidates summary")).to_contain_text("Smallest")
        el("#rankOrder").select_option("Largest first")
        el("[data-suggest]").first.click()
        expect(el("#mapPlot .pairEdge")).to_have_count(2)
        expect(el(".rel")).to_contain_text("Refers to")
        el("#swapGroups").click()
        expect(el(".rel")).to_contain_text("Referred to by")
        el('[data-node="Session/Codex/a"]').click()
        check_highlights("#conversationBody .whyButton")
        expect(el("#conversationBody .firstRoute")).to_contain_text("archived chats")
        expect(el("#conversationBody .resumeCommand")).to_have_count(0)
        expect(el("#conversationBody")).to_contain_text("Same normalized title")
        el("#conversationBody [data-inspect]").click()
        expect(el("#readerStatus")).to_contain_text("no supported local transcript")
        el("#closeReader").click()
        el("[data-mate]").click()
        expect(el("#conversationBody .tags")).to_contain_text("ChatGPT")
        el('#conversationBody [data-why="ChatGPT Web"]').click()
        el("#confirmSeen").click()
        expect(el("#conversationBody .firstRoute b")).to_have_text("ChatGPT Web")
        expect(el("#conversationBody .firstRoute .rating")).to_have_text("Confirmed")
        expect(el("#conversationBody .reopen")).to_contain_text("App or Web origin unknown")
        el("#exitConversation").click()
        for rule in ("folder","repo"):
            el("#mapRule").select_option(rule)
            expect(el("#mapPlot .pairEdge")).to_have_count(1)
        el("#mapRule").select_option("none")
        expect(el("#mapPlot .pairEdge")).to_have_count(0)
        el('[data-mode="sources"]').click()
        el("#groupQuery").fill("Windows")
        # The two catalog subsets that contain the Windows session match too.
        expect(el("#groupA option:not([hidden])")).to_have_count(3)
        expect(el("#groupA option:not([hidden])")).to_have_text([
            "Windows (3)", "Desktop index / both products (2)", "Desktop index / local Codex (1)"])
        el("#clearGroups").click()
        initial_height = el("#mapRows").bounding_box()["height"]
        page.set_viewport_size({"width":1360,"height":1600})
        assert el("#mapRows").bounding_box()["height"] > initial_height + 200
        page.set_viewport_size({"width":1360,"height":900})
        assert abs(el("#mapRows").bounding_box()["height"] - initial_height) < 2
        expect(el("#mapPlot .node.shared")).to_have_count(1)
        el("#groupB").select_option(label="ChatGPT cache / sidebar and index (3)")
        expect(el("#mapPlot .node.shared")).to_have_count(0)
        el("#groupB").select_option(label="Desktop index / both products (2)")
        el('[data-subset="shared"]').click()
        expect(el("#mapRows button")).to_have_count(1)
        el("#mapSearch").fill("no result")
        expect(el("#mapRows button")).to_have_count(0)
        el('[data-mode="sections"]').click()
        el("#groupQuery").fill("Pinned")
        expect(el("#groupB option:not([hidden])")).to_have_count(1)
        el("#groupB").select_option(label="Pinned (1)")
        el("#clearGroups").click()
        expect(el("#mapTotals")).to_contain_text("1 shared ID")
        expect(el(".sectionMembers")).to_contain_text("North trail")
        el("[data-zoom=in]").click()
        expect(el("#mapPlot svg")).to_have_attribute("width","200%")
        el("[data-zoom=fit]").click()
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        el('[data-mode="projects"]').click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        el("#mapRows button").first.click()
        el("#conversationBody [data-go]").last.click()
        expect(el('[data-tab="Session"]')).to_have_attribute("aria-pressed","true")
        el("#manual").click()
        el("[name=name]").fill("job_example")
        el("#save").click()
        expect(el("#detail h2")).to_have_text("job_example")
        el("#filter").select_option("Job prefix")
        expect(el("#count")).to_have_text("1 results")
        expect(el("#list .record")).to_contain_text("job_example")
        uid = str(uuid4())
        sessions = Path(tmp)/"sessions"
        sessions.mkdir()
        file = sessions/("rollout-2026-"+uid+".jsonl")
        lines = [dict(type="session_meta",payload=dict(id=uid))]
        lines.extend(dict(type="event_msg",payload=dict(type="agent_message" if i%2 else "user_message",
                                                      message="Sample line "+str(i))) for i in range(30))
        file.write_text("\n".join(map(json.dumps,lines)))
        with server.lock:
            add(server.scans[0],"Session","Codex",uid,"Reader example","threads",links=["p1"],
                origin="Codex Desktop",desktop="catalog")
        el("#refresh").click()
        expect(el("#refresh")).to_be_enabled()
        el("#query").fill(uid)
        expect(el("#detail .firstRoute b")).to_have_text("Codex App / Windows")
        expect(el("#detail .firstRoute")).to_contain_text("Recorded origin")
        expect(el("#detail .firstRoute")).to_contain_text("North trail")
        expect(el("#detail .reopen")).not_to_contain_text("WSL")
        expect(el("#detail details.route summary")).to_contain_text("Codex CLI (Windows)")
        expect(el("#detail .resumeCommand")).to_have_text("codex resume "+uid)
        inventory_reopen=el("#detail .reopen").text_content()
        el("#detail [data-inspect]").click()
        expect(el("#messages .message")).to_have_count(3)
        expect(el("#openCodex")).to_have_attribute("href","codex://threads/"+uid)
        expect(el("#openWeb")).not_to_be_visible()
        expect(el("#openApp")).not_to_be_visible()
        expect(el("#messages")).to_contain_text("Latest reply")
        el("#allMessages").click()
        expect(el("#messages .message")).to_have_count(25)
        el("#nextMessages").click()
        expect(el("#messages .message")).to_have_count(5)
        el("#messageOrder").select_option("Recent first")
        expect(el("#messages .message div").first).to_have_text("Sample line 29")
        el("#findMessage").fill("Line 26")
        expect(el("#messages .message")).to_have_count(1)
        assert el("#reader").evaluate("e=>e.scrollWidth <= e.clientWidth")
        el("#closeReader").focus()  # Escape in a search input can clear the query first.
        page.keyboard.press("Escape")
        expect(el("#reader")).not_to_be_visible()
        expect(el("#messages")).to_be_empty()
        el("[data-tab=Compare]").click()
        el('[data-conv="Session/Codex/'+uid+'"]').click()
        assert el("#conversationBody .reopen").text_content()==inventory_reopen
        el("#conversationBody [data-inspect]").click()
        expect(el("#messages .message")).to_have_count(3)
        expect(el("#openCodex")).to_have_attribute("href","codex://threads/"+uid)
        # Capture the protocol request before it can reach the real desktop handler.
        el("#openCodex").evaluate("""a=>a.addEventListener('click',e=>{
            e.preventDefault(); a.dataset.requested=a.href;
        },{once:true})""")
        el("#openCodex").click()
        expect(el("#openCodex")).to_have_attribute("data-requested","codex://threads/"+uid)
        el("#closeReader").click()
        expect(el("#conversation")).to_be_visible()
        el("#exitConversation").click()
        # Exercise both ChatGPT actions without launching an app or contacting a site.
        chat_id = str(uuid4())
        with server.lock:
            add(server.scans[1],"Session","ChatGPT",chat_id,"App example","catalog")
        with patch("manager.chatgpt_launcher",return_value=Path(tmp)/"chatgpt-desktop.exe"), \
                patch("manager.os.startfile",create=True) as launch:
            page.goto(server.url+"/")
            page.reload()
            expect(el("#refresh")).to_be_enabled()
            intercepted=[]
            def fake_web(route):
                intercepted.append(route.request.url)
                route.fulfill(status=200,content_type="text/html",body="<title>Web test</title>")
            page.context.route("https://**/*",fake_web)
            el("#query").fill(chat_id)
            expect(el("#detail .reopen")).to_contain_text("App or Web origin unknown")
            expect(el("#detail .firstRoute b")).to_have_text("ChatGPT App")
            el('#detail [data-why="ChatGPT Web"]').click()
            el("#confirmSeen").click()
            expect(el("#detail .firstRoute b")).to_have_text("ChatGPT Web")
            el("#detail [data-inspect]").click()
            expect(el("#readerRoute")).to_contain_text("ChatGPT Web")
            expect(el("#destinations .readerTools > :visible").first).to_have_id("openWeb")
            expect(el("#openCodex")).not_to_be_visible()
            expect(el("#openWeb")).to_be_visible()
            expect(el("#openApp")).to_be_visible()
            assert not intercepted
            launch.assert_not_called()
            target="https://chatgpt.com/c/"+chat_id+"?no_universal_links=1"
            web=page.get_by_role("link",name="Open in ChatGPT Web")
            expect(web).to_have_attribute("href",target)
            expect(web).to_have_attribute("rel","noopener noreferrer")
            with page.expect_popup() as opened:
                web.click()
            expect(opened.value).to_have_url(target)
            assert intercepted[0]==target and opened.value.evaluate("window.opener===null")
            opened.value.close()
            launch.assert_not_called()
            el("#openApp").click()
            expect(el("#openStatus")).to_contain_text("Requested ChatGPT App")
            launch.assert_called_once_with(str(Path(tmp)/"chatgpt-desktop.exe"),
                arguments="--app-uri-handler --single-argument https://chatgpt.com/c/"+chat_id)
            el("#closeReader").click()
            expect(el("#openWeb")).not_to_have_attribute("href",target)
        # Page selection is scoped to the current 50 results, including after sorting.
        with server.lock:
            for i in range(55):
                add(server.scans[0],"Session","Codex","page-"+str(i),
                    "Paging example "+str(i).zfill(2)+" with a long descriptive session title","test")
        el("#refresh").click()
        expect(el("#refresh")).to_be_enabled()
        el("#query").fill("Paging example")
        el("#sort").select_option("Name A-Z")
        el("#pickPage").check()
        expect(el("#selectedCount")).to_have_text("50")
        el('[data-step="1"]').click()
        expect(el("#list [data-pick]:checked")).to_have_count(0)
        el('#list [data-pick="Session/Codex/page-54"]').check()
        el("#matrixView").click()
        expect(el("#matrix [data-pick]:checked")).to_have_count(1)
        el("#sort").select_option("Name Z-A")
        expect(el("#matrix [data-pick]:checked")).to_have_count(46)
        el("#refresh").click()
        expect(el("#refresh")).to_be_enabled()
        expect(el("#selectedCount")).to_have_text("51")
        el("#selectedTab").click()
        expect(el("#count")).to_have_text("51 results")
        expect(el("#pickPage")).to_be_checked()
        # Removing this page replaces it with the last (still checked) record.
        el("#pickPage").click()
        expect(el("#selectedCount")).to_have_text("1")
        expect(el("#matrix tbody tr")).to_have_count(1)
        expect(el("#pickPage")).to_be_checked()
        expect(el('#matrix [data-pick="Session/Codex/page-0"]')).to_be_checked()
        el('[data-tab=Session]').click()
        el('#matrix [data-pick="Session/Codex/page-54"]').check()
        expect(el("#selectedCount")).to_have_text("2")
        assert page.evaluate("""()=>document.documentElement.scrollWidth<=innerWidth &&
            [...document.querySelectorAll('nav button:not([hidden])')].every(b=>b.scrollWidth<=b.clientWidth+1)""")
        el("#clearSelection").click()
        # Profile switching must never reuse a desktop link for a WSL copy.
        windows_id, linux_id, both_id, archived_id = [str(uuid4()) for _ in range(4)]
        with server.lock:
            linux=source("WSL / example","/home/test/.codex")
            linux.update(platform="wsl",distro="example",wslCli="home")
            server.scans.append(linux)
            add(win,"Session","Codex",windows_id,"Windows test","test",origin="codex_cli_rs",desktop="catalog")
            add(linux,"Session","Codex",linux_id,"WSL test","test",origin="codex-tui")
            add(win,"Session","Codex",both_id,"Shared test","test",desktop="catalog")
            add(linux,"Session","Codex",both_id,"Shared test","test",origin="cli")
            add(linux,"Session","Codex",archived_id,"Archive test","test",origin="cli",archived=True)
            add(win,"Session","Codex","new","Invalid test","test",origin="cli")
        el("#refresh").click()
        expect(el("#refresh")).to_be_enabled()
        el("#query").fill(windows_id)
        el("#listView").click()
        expect(el("#detail h2")).to_have_text("Windows test")
        expect(el("#detail .firstRoute b")).to_have_text("Codex CLI (Windows)")
        expect(el("#list .recordMeta")).to_have_text("Codex CLI (Windows) / "+windows_id[-8:])
        expect(el("#detail .firstRoute .resumeCommand")).to_have_text("codex resume "+windows_id)
        el('#detail [data-why="Codex App"]').click()
        el("#confirmSeen").click()
        expect(el("#detail details.route .rating")).to_have_text("Confirmed")
        expect(el("#detail .firstRoute b")).to_have_text("Codex CLI (Windows)")
        el("#query").fill(archived_id)
        expect(el("#detail .resumeCommand")).to_have_count(0)
        before_open=page.evaluate("()=>data.items.map(r=>r.key).sort()")
        with patch("manager.inspect_session",return_value=dict(messages=[],origin="Synthetic preview")), \
                patch("manager.os.startfile",create=True) as launch:
            for key in (linux_id,both_id):
                el("#query").fill(key)
                cmd="~/.local/bin/codex resume "+key
                expect(el("#detail .firstRoute b")).to_have_text("Codex CLI (WSL) / example")
                expect(el("#list .recordMeta")).to_have_text("Codex CLI (WSL) / "+key[-8:])
                expect(el("#detail .firstRoute .resumeCommand")).to_have_text(cmd)
                el("#detail [data-inspect]").click()
                expect(el("#readerRoute .resumeCommand")).to_have_text(cmd)
                expect(el("#openCodex")).to_be_hidden()
                assert el("#openCodex").get_attribute("href") is None
                if key==both_id:
                    el("#readerSource").select_option(label="Windows")
                    expect(el("#openCodex")).to_have_attribute("href","codex://threads/"+key)
                    el("#readerSource").select_option(label="WSL / example")
                    assert el("#openCodex").get_attribute("href") is None
                el("#closeReader").click()
            el("#query").fill("Invalid test")
            expect(el("#detail .resumeCommand")).to_have_count(0)
            el("#detail [data-inspect]").click()
            expect(el("#destinations a[href]")).to_have_count(0)
            expect(el("#openApp")).to_be_hidden()
            el("#closeReader").click()
            launch.assert_not_called()
        el("#refresh").click()
        expect(el("#refresh")).to_be_enabled()
        assert before_open==page.evaluate("()=>data.items.map(r=>r.key).sort()")
        # A tab opened against an older server must explain a missing script.
        page.route("**/reader.js",lambda r:r.fulfill(status=404,body=""))
        page.goto(server.url+"/")
        page.reload()
        expect(el("#refresh")).to_be_enabled()
        el("#query").fill(uid)
        el("#detail [data-inspect]").click()
        expect(el("#detail [role=alert]")).to_contain_text("reload this page")
        assert not errors, errors
        browser.close()
    server.shutdown()
    store.db.close()
print("Browser workflow passed")
