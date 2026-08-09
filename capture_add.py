import asyncio
from playwright.async_api import async_playwright

BASE = "https://options-buyback.preview.emergentagent.com"
OUT = "/app/media/frames"
W, H = 1920, 1080

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        await page.goto(f"{BASE}/login", wait_until="networkidle")
        await page.wait_for_timeout(1200)
        await page.fill('[data-testid="email-input"]', "admin@optionsdesk.com")
        await page.fill('[data-testid="password-input"]', "admin123")
        await page.click('[data-testid="auth-submit-btn"]')
        # wait long enough for the "Welcome back" toast to auto-dismiss
        await page.wait_for_timeout(7000)
        await page.click('[data-testid="add-position-btn"]', force=True)
        await page.wait_for_timeout(1500)
        # fill some fields so the dialog looks populated
        try:
            await page.fill('[data-testid="ticker-input"]', "TSLA")
            await page.fill('[data-testid="strike-input"]', "250")
            await page.fill('[data-testid="premium-input"]', "8.40")
            await page.wait_for_timeout(600)
        except Exception as e:
            print("fill skip", e)
        await page.screenshot(path=f"{OUT}/03_add_position.png", full_page=False)
        print("captured 03_add_position")
        await b.close()

asyncio.run(main())
