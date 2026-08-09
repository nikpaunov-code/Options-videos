import asyncio
from playwright.async_api import async_playwright

BASE = "https://options-buyback.preview.emergentagent.com"
OUT = "/app/media/frames"
W, H = 1920, 1080

async def shot(page, name):
    await page.screenshot(path=f"{OUT}/{name}.png", full_page=False)
    print("captured", name)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)

        # 1) login
        await page.goto(f"{BASE}/login", wait_until="networkidle")
        await page.wait_for_timeout(1500)
        await shot(page, "01_login")

        # login
        await page.fill('[data-testid="email-input"]', "admin@optionsdesk.com")
        await page.fill('[data-testid="password-input"]', "admin123")
        await page.click('[data-testid="auth-submit-btn"]')
        await page.wait_for_timeout(3500)
        await shot(page, "02_dashboard")

        # add position dialog
        await page.click('[data-testid="add-position-btn"]', force=True)
        await page.wait_for_timeout(1200)
        await shot(page, "03_add_position")
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(600)

        # select AAPL, capture detail top (signal + earnings)
        await page.click('[data-testid="position-row-AAPL"]', force=True)
        await page.wait_for_timeout(3500)
        await shot(page, "04_detail_top")

        # earnings history / flow region
        try:
            await page.locator('[data-testid="earnings-history"]').scroll_into_view_if_needed()
            await page.wait_for_timeout(800)
            await shot(page, "05_earnings")
        except Exception as e:
            print("earnings skip", e)

        # trade levels compute
        try:
            await page.locator('[data-testid="trade-levels-panel"]').scroll_into_view_if_needed()
            await page.click('[data-testid="compute-levels-btn"]', force=True)
            await page.wait_for_timeout(4000)
            await page.locator('[data-testid="trade-levels-panel"]').scroll_into_view_if_needed()
            await page.wait_for_timeout(600)
            await shot(page, "06_levels")
        except Exception as e:
            print("levels skip", e)

        # roll simulator
        try:
            await page.locator('[data-testid="roll-simulator"]').scroll_into_view_if_needed()
            await page.fill('[data-testid="roll-strike-input"]', "330")
            await page.fill('[data-testid="roll-expiry-input"]', "2026-10-17")
            await page.click('[data-testid="simulate-roll-btn"]', force=True)
            await page.wait_for_timeout(3000)
            await page.locator('[data-testid="roll-simulator"]').scroll_into_view_if_needed()
            await page.wait_for_timeout(500)
            await shot(page, "07_rollsim")
        except Exception as e:
            print("rollsim skip", e)

        # alerts popover
        try:
            await page.locator('header').scroll_into_view_if_needed()
            await page.click('[data-testid="alerts-bell-btn"]', force=True)
            await page.wait_for_timeout(700)
            await shot(page, "08_alerts")
            await page.keyboard.press("Escape")
        except Exception as e:
            print("alerts skip", e)

        # finder
        await page.goto(f"{BASE}/finder", wait_until="networkidle")
        await page.wait_for_timeout(1000)
        await shot(page, "09_finder_empty")
        try:
            await page.fill('[data-testid="screener-symbol-input"]', "AAPL")
            await page.click('[data-testid="run-screener-btn"]', force=True)
            await page.wait_for_timeout(11000)
            await shot(page, "10_finder_results")
        except Exception as e:
            print("finder skip", e)

        await b.close()

asyncio.run(main())
