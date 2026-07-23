import logging
import asyncio
from playwright.async_api import async_playwright
from src.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

class YouTubeTrendingScraper(BaseScraper):
    def __init__(self):
        super().__init__("YouTubeTrendingScraper")

    async def scrape(self) -> list:
        logger.info("Scraping YouTube Trending Music...")
        # YouTube Trending Music feed URL
        url = "https://www.youtube.com/feed/trending?bp=4gINGAEyBHRleHQ%3D"
        return await self.fetch_trending_music(url)

    async def fetch_trending_music(self, url: str) -> list:
        async with async_playwright() as p:
            browser, context, page = await self.get_browser_context(p)
            try:
                # Set lang to en to avoid translated UI titles
                await context.set_extra_http_headers({"Accept-Language": "en-US,en;q=0.9"})
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(4) # Let YouTube dynamic content load
                
                # ytd-video-renderer contains each trending video item
                video_elements = await page.query_selector_all("ytd-video-renderer")
                if not video_elements:
                    # Alternative selector if YouTube updated layout or in mobile view
                    video_elements = await page.query_selector_all("#video-title")
                    
                tracks = []
                for idx, el in enumerate(video_elements[:50]): # Top 50 trending videos
                    try:
                        # Extract title
                        title_el = await el.query_selector("#video-title")
                        if not title_el:
                            title_el = el # if selector was '#video-title' itself
                        title = (await title_el.inner_text()).strip() if title_el else None
                        
                        # Extract channel name (artist)
                        channel_el = (
                            await el.query_selector("#channel-name a") or 
                            await el.query_selector(".ytd-channel-name") or
                            await el.query_selector("#byline-container")
                        )
                        artist = (await channel_el.inner_text()).strip() if channel_el else "Unknown"
                        
                        if title:
                            # Remove "- Topic" from channel if present
                            if artist.endswith("- Topic"):
                                artist = artist[:-7].strip()
                                
                            tracks.append({
                                "track_title": title,
                                "artist_name": artist,
                                "rank": idx + 1,
                                "region_or_city": "Global",
                                "chart_name": "youtube_trending_music"
                            })
                    except Exception as inner_e:
                        logger.debug(f"Error parsing YouTube video row {idx}: {inner_e}")
                        continue
                        
                if not tracks:
                    logger.warning("YouTube Trending Music scraper returned empty.")
                    
                return tracks
            finally:
                await context.close()
                await browser.close()
