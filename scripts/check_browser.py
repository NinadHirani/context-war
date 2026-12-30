import os
from playwright.sync_api import sync_playwright, expect

base = os.environ.get("CONTEXT_WAR_TEST_URL", "http://127.0.0.1:8000")
if not base.startswith("http://127.0.0.1:"):
    raise ValueError("Loopback test server only")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
    for size in ((390, 844), (1280, 800)):
        page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
        page.goto(base)
        page.get_by_role("button", name="Decide").click()
        expect(page.locator(".badge")).to_have_text("eligible")
        assert {"P1", "S1", "S2"} <= set(page.locator(".chip").all_text_contents())
        records = page.locator("#docs")
        records.fill(records.input_value().replace("7.2", "6.2"))
        page.get_by_role("button", name="Decide").click()
        expect(page.locator(".badge")).to_have_text("ineligible")
        records.fill("P1: <script>alert(1)</script>")
        page.get_by_role("button", name="Decide").click()
        expect(page.locator(".badge")).to_have_text("insufficient info")
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()
        print("Synthetic UI passed:", size)
    browser.close()
