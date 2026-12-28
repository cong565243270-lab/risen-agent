"""Run browser smoke tests against the isolated synthetic RiSen profile."""
from pathlib import Path
import hashlib
import os
from playwright.sync_api import sync_playwright
import httpx

ROOT=Path(__file__).resolve().parents[1]
HOST="http://127.0.0.1:" + os.getenv("FREIGHT_PORT","18280")
QA=ROOT/".runtime/risen-qa"
(ROOT/"tests/artifacts").mkdir(parents=True,exist_ok=True)
with httpx.Client(base_url=HOST,trust_env=False,timeout=20) as c:
    expected=hashlib.sha256(str(QA).encode()).hexdigest()[:16]
    assert c.get("/freight/status").raise_for_status().json()["instance"]==expected, "Refuse to test another instance"
    assert c.get("/api/freight/overview").status_code in (401,403)
    password=(ROOT/".runtime/risen-qa/admin.key").read_text().strip()
    token=c.post("/api/auth/login",json={"username":"freight-admin","password":password}).raise_for_status().json()["access_token"]
    h={"Authorization":"Bearer "+token}
    apps=c.get("/api/plugins/apps",headers=h).raise_for_status().json()["apps"]
    app=next(a for a in apps if a["plugin_id"]=="freight" and a["app_id"]=="desk")
    assert app["mode"]=="esm", app["mode"]
    brand=c.get("/api/branding").raise_for_status().json()
    assert brand["page_title"]=="RiSen" and all(brand[k] for k in ("mark","light","dark")), brand
    for slot in ("mark","light","dark"):
        assert c.get("/api/branding/image",params={"slot":slot}).raise_for_status().content.startswith(b"\x89PNG")
    ticket=c.post("/api/freight/desktop",headers=h).raise_for_status().json()["ticket"]
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=True,args=["--disable-background-networking"])
    page=browser.new_page(viewport={"width":1600,"height":1000},locale="zh-CN")
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto(HOST+"/freight?native=1#"+ticket)
    page.wait_for_url(HOST+"/apps/freight/desk",timeout=20000)
    skip=page.get_by_text("稍后再说",exact=True)
    if skip.count(): skip.first.click()
    desk=page.locator("[data-risen-native=true]")
    desk.locator("#response").wait_for(timeout=25000)
    page.wait_for_timeout(1800)
    modal=page.locator(".octop-modal-wrap:visible")
    if modal.count():
        print("Host welcome modal:",modal.first.inner_text()[:150])
        assert "RiSen" in modal.first.inner_text()
        skip=modal.first.get_by_text("稍后再说",exact=True)
        if skip.count(): skip.first.click()
        else:
            print("Host modal buttons:",modal.first.locator("button").all_text_contents())
            modal.first.locator(".octop-modal-close").click()
    assert not page.locator('iframe[title="物流工作台"]').count()
    assert "RiSen" in page.title(), page.title()
    parent=page.locator('[data-risen-freight-parent="true"]')
    parent.get_by_role("button",name="物流工作台",exact=True).wait_for()
    assert parent.locator('[data-risen-freight-child]').count()==6
    assert not desk.locator("nav.sidebar").count()
    assert parent.locator('[data-risen-freight-child=customer-service]').get_attribute("aria-current")=="page"
    parent.get_by_role("button",name="物流工作台",exact=True).click()
    assert parent.locator('[data-risen-freight-child]').count()==0
    parent.get_by_role("button",name="物流工作台",exact=True).click()
    assert parent.locator('[data-risen-freight-child]').count()==6
    print("PASS actual host navigation parent and six children, no duplicate sidebar")
    def nav(code, selector):
        parent.locator(f'[data-risen-freight-child={code}]').click()
        page.wait_for_url(HOST+"/apps/freight/desk/"+code)
        desk.locator(selector).first.wait_for()
        assert parent.locator(f'[data-risen-freight-child={code}]').get_attribute("aria-current")=="page"
        assert not desk.locator("nav.sidebar").count()

    print("PASS native DOM, same platform login, RiSen title and mark")
    desk.locator('[data-action=gen][data-v=zh]').click()
    page.wait_for_function("document.querySelector('[data-risen-native]').shadowRoot.querySelector('#response').value.length > 10")
    desk.locator('[data-action=gen][data-v=en]').click()
    page.wait_for_function("document.querySelector('[data-risen-native]').shadowRoot.querySelector('[data-action=gen][data-v=en]').classList.contains('picked')")
    print("PASS Chinese/English verified-fact customer reply drafts")
    desk.locator("#response").fill("Synthetic unsaved draft")
    page.once("dialog",lambda dialog:dialog.dismiss())
    parent.locator('[data-risen-freight-child=tracking]').click()
    assert page.url.endswith("/apps/freight/desk")
    page.once("dialog",lambda dialog:dialog.accept())
    nav("tracking","#search")
    desk.locator("#search input").fill("DE210202")
    desk.locator("#search button").click()
    desk.locator("#track").get_by_text("GL-260102",exact=True).wait_for()
    assert "1 / 2" in desk.locator("#track").inner_text()
    print("PASS shipment lookup and split tracking")
    for code,selector in [("exceptions","#note"),("knowledge",".kbtext"),("monitor","#feed"),("integrations","#view")]:
        nav(code,selector)
    page.reload()
    desk.locator("#view").wait_for()
    assert parent.locator('[data-risen-freight-child=integrations]').get_attribute("aria-current")=="page"
    print("PASS deep-link reload")
    print("PASS tickets, knowledge, monitoring and integrations navigation")
    nav("customer-service","#response")
    page.screenshot(path=str(ROOT/"tests/artifacts/risen-native.png"))
    assert not errors,errors
    page.goto(HOST+"/freight")
    page.locator("#response").wait_for(timeout=12000)
    print("PASS independent compatibility entry")
    browser.close()
