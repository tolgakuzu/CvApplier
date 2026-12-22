"""Optional offline smoke test for the exported HTML. Requires Playwright Chromium."""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def check():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in [1280, 768, 390, 320]:
            page = browser.new_page(
                offline=True, viewport={"width": width, "height": 860}
            )
            problems = []
            page.on(
                "pageerror",
                lambda error, problems=problems: problems.append(str(error)),
            )
            page.on(
                "request",
                lambda r, problems=problems: (
                    problems.append(r.url) if not r.url.startswith("file:") else None
                ),
            )
            page.goto((Path(__file__).resolve().parent / "index.html").as_uri())

            def fits(page=page, width=width):
                if page.evaluate("document.documentElement.scrollWidth") > width:
                    raise ValueError(f"Overflow at {width}px")

            fits()
            expect(page.locator("#number")).to_have_text("9")
            page.click("#draft")
            expect(page.locator("dialog")).to_contain_text("Wrote SQL queries")
            page.keyboard.press("Escape")
            page.click('[data-case="Missing proof"]')
            expect(page.locator("#number")).to_have_text("9")
            expect(page.locator("#draft")).to_be_hidden()
            expect(page.locator(".missing")).to_have_count(1)
            page.click("#documents")
            expect(page.locator("dialog")).not_to_contain_text("Wrote SQL queries")
            page.click("#close")
            page.click("#response")
            expect(page.locator("dialog")).to_contain_text("Wrote SQL queries")
            page.click("#close")
            page.click('[data-case="Elm Dataset"]')
            expect(page.locator("#number")).to_have_text("7")
            expect(page.locator("#draft")).to_be_hidden()
            page.click('nav a[href="#delivery"]')
            page.click("#advance")
            expect(page.locator("#events")).to_contain_text("unverified_check_manually")
            page.click("#advance")
            expect(page.locator("#dheading")).to_have_text("Duplicate blocked")
            expect(page.locator("#records")).to_have_text("1 row")
            fits()
            page.click("#restart")
            expect(page.locator("#records")).to_have_text("0 rows")
            page.click('nav a[href="#engineering"]')
            page.locator("summary").first.click()
            expect(page.locator("#source")).to_contain_text("def validate_quotes")
            fits()
            page.click('nav a[href="#review"]')
            expect(page.locator("#review")).to_be_visible()
            if problems:
                raise RuntimeError(problems)
            print(f"Offline browser checks passed at {width}px")
            page.close()
        browser.close()


if __name__ == "__main__":
    check()
