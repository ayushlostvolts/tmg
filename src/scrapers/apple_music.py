import logging
import asyncio
from playwright.async_api import async_playwright
from src.scrapers.base import BaseScraper
from src.config import APPLE_MUSIC_TRENDING_URL

logger = logging.getLogger(__name__)

class AppleMusicScraper(BaseScraper):
    def __init__(self):
        super().__init__("AppleMusicScraper")

    async def scrape(self) -> list:
        logger.info("Scraping Apple Music Trending Searches...")
        return await self.fetch_trending_searches()

    async def fetch_trending_searches(self) -> list:
        async with async_playwright() as p:
            browser, context, page = await self.get_browser_context(p)
            try:
                # We navigate to Apple Music Search Page where trending searches are displayed
                # when you focus/click the search input or load the page
                await page.goto("https://music.apple.com/us/search", wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(4)
                
                # Check for trending list elements
                # Apple Music uses classes like "search-trending-item", "search-trending-list", or general text list items.
                selectors = [
                    ".search-trending-item",
                    ".trending-search-item",
                    "ul.trending-list li",
                    ".search-query-suggestions-item",
                    ".trending-searches li"
                ]
                
                elements = []
                for sel in selectors:
                    elements = await page.query_selector_all(sel)
                    if elements:
                        logger.info(f"Found Apple Music trending items using selector: {sel}")
                        break
                        
                # If selectors fail, let's try searching for elements inside the search panel
                if not elements:
                    # Alternative: click the search input to trigger populating suggestions
                    search_input = await page.query_selector("input[type='search']")
                    if search_input:
                        await search_input.click()
                        await asyncio.sleep(2)
                        # Try finding elements again
                        for sel in selectors:
                            elements = await page.query_selector_all(sel)
                            if elements:
                                break
                                
                tracks = []
                for idx, el in enumerate(elements[:20]): # Limit to top 20 trending searches
                    text = (await el.inner_text()).strip()
                    if not text:
                        continue
                        
                    # Apple Music Trending searches contains raw text like "Song Title by Artist" or just "Song Title".
                    # The PRD specifies: "scrapes the top trending Song Titles (ignoring Artist Names)"
                    # If it contains "by", let's split it. E.g. "Cruel Summer by Taylor Swift" -> "Cruel Summer"
                    # If it contains " - ", split it.
                    title = text
                    if " by " in text:
                        title = text.split(" by ")[0].strip()
                    elif " - " in text:
                        title = text.split(" - ")[0].strip()
                        
                    tracks.append({
                        "track_title": title,
                        "artist_name": "Trending Search", # No specific artist
                        "rank": idx + 1,
                        "region_or_city": "Global",
                        "chart_name": "apple_music_trending"
                    })
                    
                # If empty, let's log it
                if not tracks:
                    logger.warning("Apple Music trending searches scraper returned empty.")
                    
                return tracks
            finally:
                await context.close()
                await browser.close()
