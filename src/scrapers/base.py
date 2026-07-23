from abc import ABC, abstractmethod
import logging
import asyncio
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)

class BaseScraper(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    async def scrape(self) -> list:
        """
        Main scrape routine. Returns a list of dictionaries:
        [
            {
                "track_title": str,
                "artist_name": str,
                "rank": int,
                "region_or_city": str (optional)
            },
            ...
        ]
        """
        pass

    async def get_browser_context(self, playwright_instance):
        """
        Implements browser contexts optimized for headless scraping
        as per PRD Part 1.1 (headless, block images, css, video, set proxies/window size, etc.).
        """
        # Launch browser headlessly
        browser = await playwright_instance.chromium.launch(headless=True)
        
        # Create an isolated browser context (mimics PRD Part 1.1)
        # Note: In production we would set random proxy, randomized window sizes, user agents, cookies.
        context = await browser.new_context(
            viewport={"width": 1280, "height": 720},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        
        # Block resource loads to save proxy bandwidth (The "Blind" Proxy Hack, PRD Part 1.1)
        page = await context.new_page()
        
        async def block_resources(route):
            if route.request.resource_type in ["image", "stylesheet", "media", "font"]:
                await route.abort()
            else:
                await route.continue_()
                
        await page.route("**/*", block_resources)
        
        return browser, context, page
