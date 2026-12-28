"""Optional browser test using installed Playwright and synthetic sources only."""
import csv
import threading
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
from inventory import Store
from settings import Settings
from manager import Manager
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
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        browser.close()
    server.shutdown()
    store.db.close()
print("Browser workflow passed")
