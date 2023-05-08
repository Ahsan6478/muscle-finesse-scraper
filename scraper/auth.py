"""Browser-based authentication to get session cookies via Playwright."""

import asyncio
import logging
import time

from playwright.async_api import async_playwright

from scraper import config

logger = logging.getLogger(__name__)


async def _login() -> str:
    """Automate browser login and extract session cookies."""
    async with async_playwright() as p:
        browser = await p.firefox.launch(
            firefox_user_prefs={"security.enterprise_roots.enabled": True}
        )
        context = await browser.new_context()
        page = await context.new_page()

        await page.goto(f"{config.BASE_URL}/#")
        await page.wait_for_load_state("load")

        # Click sign in
        sign_in = page.locator("//a[text()='Sign In']")
        await sign_in.click(timeout=9000)

        # Fill credentials
        await page.wait_for_selector('//input[@id="email"]')
        await page.locator('//input[@id="email"]').fill(config.MF_EMAIL)
        await page.locator('//input[@id="pass"]').fill(config.MF_PASSWORD)

        # Submit
        sign_in_button = page.locator("//button[@name='send']")
        await sign_in_button.click(timeout=10000)
        time.sleep(5)

        # Extract cookies
        cookies = await context.cookies()
        cookie_str = ";".join(f"{c['name']}={c['value']}" for c in cookies)

        await browser.close()
        logger.info("Session cookies obtained successfully")
        return cookie_str


def get_session_cookies() -> str:
    """Get authenticated session cookies. Synchronous wrapper."""
    return asyncio.run(_login())
