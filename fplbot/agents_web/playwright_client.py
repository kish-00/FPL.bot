"""Playwright browser client for FPL website navigation.

Provides a reusable browser automation wrapper for interacting with
the Fantasy Premier League website autonomously.
"""

from __future__ import annotations

from typing import Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page


class FPLBrowser:
    """Async Playwright wrapper for FPL website navigation.

    Handles browser lifecycle, page management, and common FPL website
    interactions (login, navigation, data extraction).
    """

    def __init__(self, headless: bool = True, timeout: int = 30000):
        self.headless = headless
        self.timeout = timeout
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    async def __aenter__(self) -> "FPLBrowser":
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)
        self._context = await self._browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0.0.0 Safari/537.36",
        )
        self._context.set_default_timeout(self.timeout)
        self._page = await self._context.new_page()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._page:
            await self._page.close()
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    @property
    def page(self) -> Page:
        """Get the current page object."""
        if self._page is None:
            raise RuntimeError("Browser page not initialized. Use async context manager.")
        return self._page

    async def goto(self, url: str, wait_until: str = "networkidle") -> None:
        """Navigate to a URL."""
        await self.page.goto(url, wait_until=wait_until)

    async def wait_for_selector(self, selector: str, timeout: Optional[int] = None) -> None:
        """Wait for a DOM element to appear."""
        await self.page.wait_for_selector(selector, timeout=timeout or self.timeout)

    async def click(self, selector: str) -> None:
        """Click an element matching the selector."""
        await self.page.click(selector)

    async def fill(self, selector: str, value: str) -> None:
        """Fill an input field with value."""
        await self.page.fill(selector, value)

    async def text_content(self, selector: str) -> Optional[str]:
        """Get text content of an element."""
        element = await self.page.query_selector(selector)
        if element:
            return await element.text_content()
        return None

    async def query_selector_all(self, selector: str):
        """Query all elements matching a selector."""
        return await self.page.query_selector_all(selector)

    async def evaluate(self, script: str):
        """Execute JavaScript in the page context."""
        return await self.page.evaluate(script)

    async def screenshot(self, path: str) -> None:
        """Take a screenshot for debugging."""
        await self.page.screenshot(path=path, full_page=True)

    async def login(self, email: str, password: str) -> None:
        """Log into FPL website.

        Navigates to login page and attempts authentication.
        Note: FPL website structure may change - verify selectors.
        """
        await self.goto("https://users.premierleague.com/accounts/login/")
        await self.wait_for_selector("input[name=email]", timeout=10000)
        await self.fill("input[name=email]", email)
        await self.fill("input[name=password]", password)
        await self.click("button[type=submit]")
        await self.wait_for_selector(".nav-profile", timeout=15000)
