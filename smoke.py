"""Optional browser test using installed Playwright and synthetic sources only."""
import csv
import threading
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
from inventory import Store
from settings import Settings
from manager import Manager
from scan import add
from test_manager import sample

store = Store(Path(":memory:"))
with patch("manager.scan_all", return_value=sample()), Manager(Settings(port=0), store) as server:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width":1360,"height":890})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(server.url)
        el = page.locator
        expect(el("#summary")).to_contain_text("3 projects / 3 sessions")
        expect(el("#detail .whyButton")).to_have_count(5)
        # Inventory selections are independent of the focused detail and survive searches.
        el("#query").fill("WORK")
        expect(el("#list [data-pick]")).to_have_count(2)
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
        expect(el('#list [data-pick="Project/Codex/p2"]')).to_be_disabled()
        el("#matrixView").click()
        expect(el('#matrix [data-pick]:checked')).to_have_count(2)
        expect(el('#matrix [data-open="Project/Codex/p1"] mark')).to_have_text("trail")
        el("#compareSelected").click()
        expect(el("#groupQuery")).to_have_value("trail")
        expect(el("#mapPlot .node")).to_have_count(2)
        expect(el(".rel")).to_contain_text("Refers to")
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
            el("[type=file]").set_input_files(dict(name="conversations.json",mimeType="application/json",
                                                   buffer=b'[{"id":"extra","title":"Rain","archived":true}]'))
            el("#save").click()
            expect(el("#editor")).not_to_be_visible()
            expect(el("#sources")).to_contain_text("Export / demo")
            expect(el("#summary")).to_contain_text("4 projects / 4 sessions")
        el("[data-tab=Reference]").click()
        el("#filter").select_option("Job prefix")
        expect(el("#count")).to_have_text("1 results")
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
        el("#candidates summary").click()
        el("[data-suggest]").first.click()
        expect(el("#mapPlot .pairEdge")).to_have_count(2)
        expect(el(".rel")).to_contain_text("Refers to")
        el("#swapGroups").click()
        expect(el(".rel")).to_contain_text("Referred to by")
        el('[data-node="Session/Codex/a"]').click()
        expect(el("#conversationBody")).to_contain_text("Same normalized title")
        el("[data-mate]").click()
        expect(el("#conversationBody .tags")).to_contain_text("ChatGPT")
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
        assert not errors, errors
        browser.close()
    server.shutdown()
    store.db.close()
print("Browser workflow passed")
