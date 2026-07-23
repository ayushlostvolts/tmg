import requests
import logging
import asyncio
from playwright.async_api import async_playwright
from src.scrapers.base import BaseScraper
from src.config import (
    SHAZAM_GLOBAL_DISCOVERY_URL,
    SHAZAM_CITY_DISCOVERY_URLS
)

logger = logging.getLogger(__name__)

class ShazamScraper(BaseScraper):
    def __init__(self):
        super().__init__("ShazamScraper")

    async def scrape(self) -> list:
        results = []
        
        # 1. Scrape Shazam Global Discovery
        logger.info("Scraping Shazam Global Discovery Top 200...")
        global_tracks = await self.fetch_chart(
            "global", 
            "Global", 
            "shazam_global_discovery",
            SHAZAM_GLOBAL_DISCOVERY_URL
        )
        results.extend(global_tracks)
        
        # 2. Scrape Shazam Regional/City Discovery
        for city, city_url in SHAZAM_CITY_DISCOVERY_URLS.items():
            logger.info(f"Scraping Shazam Regional Discovery for {city}...")
            city_tracks = await self.fetch_chart(
                city.lower(), 
                city, 
                "shazam_regional_discovery",
                city_url
            )
            results.extend(city_tracks)
            
        return results

    async def fetch_chart(self, chart_id: str, region: str, chart_name: str, fallback_url: str) -> list:
        # Try fetching via unofficial/internal API first
        try:
            return self.fetch_via_internal_api(chart_id, region, chart_name)
        except Exception as e:
            logger.warning(f"Shazam internal API failed for {chart_id} ({e}). Falling back to Playwright.")
            
        # Fallback to browser automation
        try:
            return await self.fetch_via_playwright(fallback_url, region, chart_name)
        except Exception as e:
            logger.error(f"Shazam Playwright scraping failed for {chart_id}: {e}")
            return []

    def fetch_via_internal_api(self, chart_id: str, region: str, chart_name: str) -> list:
        # Construct internal API endpoint URL
        # For global discovery: https://www.shazam.com/services/v5/en-US/US/web/-/pages/charts/discovery/global?limit=200
        # For city: https://www.shazam.com/services/v5/en-US/US/web/-/pages/charts/discovery/germany/berlin?limit=200 (for example)
        if chart_id == "global":
            url = "https://www.shazam.com/services/v5/en-US/US/web/-/pages/charts/discovery/global"
        else:
            # We map cities to country/city names
            city_paths = {
                "berlin": "germany/berlin",
                "london": "united-kingdom/london"
            }
            path = city_paths.get(chart_id, f"global")
            url = f"https://www.shazam.com/services/v5/en-US/US/web/-/pages/charts/discovery/{path}"

        params = {"limit": 200, "offset": 0}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        response = requests.get(url, params=params, headers=headers, timeout=10)
        if response.status_code != 200:
            raise Exception(f"Shazam API request failed with status {response.status_code}")
            
        data = response.json()
        tracks = []
        
        # Parse tracks from JSON payload structure
        # The structure is usually {"chart": [{"heading": {"title": ..., "subtitle": ...}, ...}]} or similar
        chart_entries = data.get("chart", [])
        if not chart_entries:
            # Alternate JSON key
            chart_entries = data.get("tracks", [])
            
        for idx, entry in enumerate(chart_entries[:200]):
            heading = entry.get("heading", {})
            title = heading.get("title") or entry.get("title")
            artist = heading.get("subtitle") or entry.get("subtitle") or "Unknown"
            
            if not title:
                continue
                
            tracks.append({
                "track_title": title,
                "artist_name": artist,
                "rank": idx + 1,
                "region_or_city": region,
                "chart_name": chart_name
            })
            
        if not tracks:
            raise Exception("No tracks parsed from Shazam API JSON.")
            
        return tracks

    async def fetch_via_playwright(self, url: str, region: str, chart_name: str) -> list:
        async with async_playwright() as p:
            browser, context, page = await self.get_browser_context(p)
            try:
                # Navigate to the chart page
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                
                # Wait for track elements to load
                # Shazam uses dynamic loading, wait 3 seconds to let content populate
                await asyncio.sleep(3)
                
                # Extract track title and artist elements from DOM
                # In Shazam UI, tracks are listed in rows. We'll extract titles and subtitles/artists.
                track_elements = await page.query_selector_all("li.chart-item")
                if not track_elements:
                    # Alternative selectors if UI changed
                    track_elements = await page.query_selector_all("[data-test='chart-item']")
                    
                tracks = []
                for idx, el in enumerate(track_elements[:200]):
                    title_el = await el.query_selector(".title a") or await el.query_selector(".title")
                    artist_el = await el.query_selector(".artist a") or await el.query_selector(".artist")
                    
                    title = (await title_el.inner_text()).strip() if title_el else None
                    artist = (await artist_el.inner_text()).strip() if artist_el else "Unknown"
                    
                    if title:
                        tracks.append({
                            "track_title": title,
                            "artist_name": artist,
                            "rank": idx + 1,
                            "region_or_city": region,
                            "chart_name": chart_name
                        })
                return tracks
            finally:
                await context.close()
                await browser.close()
