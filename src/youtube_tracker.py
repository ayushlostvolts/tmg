import logging
import asyncio
import re
import json
from playwright.async_api import async_playwright
from src.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

class YouTubeVideoTracker(BaseScraper):
    def __init__(self):
        super().__init__("YouTubeVideoTracker")

    async def scrape(self) -> list:
        # Not used directly for bulk chart scraping, but satisfies interface
        return []

    async def get_video_details(self, video_id: str) -> dict:
        """
        Navigates to the YouTube video page, extracts views, likes, comment status,
        subscriber count, channel ID, and fetches the newest comments.
        """
        # Mock/simulated details bypass for verification flow
        if video_id.startswith("yt_") or video_id.startswith("mock_"):
            logger.info(f"[Mock Tracker] Returning simulated details for video: {video_id}")
            is_god = "god" in video_id or video_id == "yt_god_888"
            is_vip = "vip" in video_id
            is_dead = "dead" in video_id
            return {
                "video_id": video_id,
                "title": "Nuclear Viral Track - Sped Up" if is_god else ("VIP Inception Track" if is_vip else ("Failed Track" if is_dead else "Cruel Summer (Hardtekk Remix) - Sped Up")),
                "artist": "Taylor Swift" if not is_vip else "VIP Artist",
                "channel_id": "UC_vip_producer_123" if is_vip else "UC_normal_channel_888",
                "views": 120000 if is_god else (5 if is_dead else 5000),
                "likes": 8000 if is_god else (0 if is_dead else 250),
                "comments_count": 1000 if is_god else (0 if is_dead else 150),
                "comments_disabled": False,
                "subscribers": 500 if is_god else 25000,
                "is_official_artist": False,
                "newest_comments": [] if is_dead else [
                    "this is aura", 
                    "Spotify release this bop", 
                    "drop this ID please", 
                    "such a rizz song"
                ]
            }

        url = f"https://www.youtube.com/watch?v={video_id}"
        logger.info(f"Pinging YouTube video details for: {video_id}")
        
        async with async_playwright() as p:
            browser, context, page = await self.get_browser_context(p)
            try:
                # Set headers for english language UI
                await context.set_extra_http_headers({"Accept-Language": "en-US,en;q=0.9"})
                
                # Navigate to the video watch page
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                
                # Sleep a few seconds to let client JS execute and populate basic structures
                await asyncio.sleep(3)
                
                # Attempt to extract from ytInitialData JS object first (very robust against UI changes)
                html_content = await page.content()
                data = self.parse_yt_initial_data(html_content)
                
                details = {
                    "video_id": video_id,
                    "title": "Unknown Title",
                    "artist": "Unknown Artist",
                    "channel_id": None,
                    "views": 0,
                    "likes": 0,
                    "comments_count": 0,
                    "comments_disabled": False,
                    "subscribers": 0,
                    "is_official_artist": False,
                    "newest_comments": []
                }
                
                # Extract Title
                title_el = await page.query_selector("h1.ytd-watch-metadata yt-formatted-string") or await page.query_selector("meta[name='title']")
                if title_el:
                    if await title_el.get_attribute("content"):
                        details["title"] = await title_el.get_attribute("content")
                    else:
                        details["title"] = (await title_el.inner_text()).strip()
                
                # Fallback to page title if still unknown
                if details["title"] == "Unknown Title" or not details["title"]:
                    details["title"] = (await page.title()).replace(" - YouTube", "").strip()

                if data:
                    try:
                        # Extract views
                        video_details = data.get("videoDetails", {})
                        details["views"] = int(video_details.get("viewCount", "0"))
                        details["channel_id"] = video_details.get("channelId")
                        details["artist"] = video_details.get("author", "Unknown Artist")
                        
                        # Extract likes (stored deeply under contents)
                        # We can also fall back to selector if deep path fails
                    except Exception as e:
                        logger.debug(f"Error parsing basic ytInitialData: {e}")
                
                # Selector-based extraction fallbacks
                
                # 1. Channel / Artist
                if details["artist"] == "Unknown Artist":
                    artist_el = await page.query_selector("ytd-channel-name a") or await page.query_selector("#owner-name a")
                    if artist_el:
                        details["artist"] = (await artist_el.inner_text()).strip()
                
                # Remove "- Topic" suffix
                if details["artist"].endswith("- Topic"):
                    details["artist"] = details["artist"][:-7].strip()

                # 2. Views
                if details["views"] == 0:
                    view_text = await page.locator("ytd-watch-metadata #description-inner #info span:first-child").inner_text()
                    # extract numbers
                    views_match = re.search(r'([\d,]+)\s+views', view_text or "")
                    if views_match:
                        details["views"] = int(views_match.group(1).replace(",", ""))
                    else:
                        # Try meta
                        view_meta = await page.query_selector("meta[itemprop='interactionCount']")
                        if view_meta:
                            details["views"] = int(await view_meta.get_attribute("content") or "0")

                # 3. Subscribers
                sub_el = await page.query_selector("#owner-sub-count") or await page.query_selector("#subscriber-count")
                if sub_el:
                    sub_text = (await sub_el.inner_text()).strip()
                    details["subscribers"] = self.parse_subscriber_count(sub_text)

                # 4. Likes
                like_el = (
                    await page.query_selector("like-button-view-model button") or 
                    await page.query_selector("ytd-like-button-renderer button") or
                    await page.query_selector("#like-button yt-button-shape button")
                )
                if like_el:
                    like_label = await like_el.get_attribute("aria-label")
                    # E.g. "like this video along with 4,521 other people" or just "4,521 likes"
                    likes_match = re.search(r'([\d,]+)\s+likes?', like_label or "")
                    if likes_match:
                        details["likes"] = int(likes_match.group(1).replace(",", ""))
                    else:
                        # Try inner text of the button if available
                        like_text = (await like_el.inner_text()).strip()
                        details["likes"] = self.parse_compact_number(like_text)

                # 5. Comment Disabled Status & Comments Count
                # Scroll down slightly to trigger loading comment section
                await page.evaluate("window.scrollTo(0, 400)")
                await asyncio.sleep(2)
                
                # Check if comments are disabled
                disabled_el = await page.query_selector("yt-formatted-string#message")
                if disabled_el:
                    disabled_text = (await disabled_el.inner_text()).strip().lower()
                    if "disabled" in disabled_text or "turned off" in disabled_text:
                        details["comments_disabled"] = True
                
                if not details["comments_disabled"]:
                    # Try to find comment header (contains comment count)
                    comment_header_el = await page.query_selector("ytd-comments-header-renderer #count span:first-child") or await page.query_selector("#comments #title")
                    if comment_header_el:
                        comment_text = (await comment_header_el.inner_text()).strip()
                        # Extract number
                        comment_match = re.search(r'([\d,]+)', comment_text)
                        if comment_match:
                            details["comments_count"] = int(comment_match.group(1).replace(",", ""))
                            
                    # Sort comments by "Newest" to get Hype dictionary matches correctly (PRD 6.2)
                    # Click "Sort by" button
                    sort_button = await page.query_selector("#sort-menu ytd-button-renderer") or await page.query_selector("#comments #label-icon")
                    if sort_button:
                        try:
                            await sort_button.click()
                            await asyncio.sleep(1.5)
                            # Select "Newest first" item
                            newest_item = await page.query_selector("tp-yt-iron-dropdown paper-item:has-text('Newest first')") or await page.query_selector("ytd-menu-service-item-renderer:has-text('Newest first')")
                            if newest_item:
                                await newest_item.click()
                                await asyncio.sleep(2)
                        except Exception as click_err:
                            logger.debug(f"Could not click sort newest comments: {click_err}")

                    # Scrape top comments
                    comment_elements = await page.query_selector_all("#comments #content-text")
                    comments_list = []
                    for el in comment_elements[:20]: # Fetch newest 20 comments
                        comment_text = (await el.inner_text()).strip()
                        if comment_text:
                            comments_list.append(comment_text)
                    details["newest_comments"] = comments_list
                    
                    # Update comment count if count was 0 but we extracted comments
                    if details["comments_count"] == 0 and comments_list:
                        details["comments_count"] = len(comments_list)

                # 6. Official Artist Badge Check
                badge_el = await page.query_selector("ytd-channel-name ytd-badge-supported-renderer [aria-label='Official Artist Channel']") or await page.query_selector("ytd-channel-name svg.official-artist-badge")
                if badge_el:
                    details["is_official_artist"] = True

                # Safety check: if views is still 0, it might be due to YouTube UI mutation
                # In that case, we keep it as 0. The alert system handles CSS mutation triggers.
                
                return details
            finally:
                await context.close()
                browser.close()

    def parse_yt_initial_data(self, html: str) -> dict:
        # Search for ytInitialData variable declaration
        match = re.search(r'var ytInitialData\s*=\s*({.*?});', html)
        if not match:
            match = re.search(r'window\["ytInitialData"\]\s*=\s*({.*?});', html)
        if match:
            try:
                return json.loads(match.group(1))
            except Exception as e:
                logger.debug(f"JSON load failed for ytInitialData: {e}")
        return None

    def parse_subscriber_count(self, text: str) -> int:
        # E.g. "1.24M subscribers" or "45K subscribers" or "840 subscribers"
        text = text.replace("subscribers", "").strip().lower()
        if not text:
            return 0
        try:
            if 'm' in text:
                return int(float(text.replace('m', '').strip()) * 1_000_000)
            elif 'k' in text:
                return int(float(text.replace('k', '').strip()) * 1_000)
            else:
                # remove any commas or non-digits
                clean_txt = re.sub(r'[^\d]', '', text)
                return int(clean_txt) if clean_txt else 0
        except ValueError:
            return 0

    def parse_compact_number(self, text: str) -> int:
        # Compact numbers like "2.4K", "1.2M", etc.
        text = text.strip().lower()
        if not text:
            return 0
        try:
            if 'm' in text:
                return int(float(text.replace('m', '').strip()) * 1_000_000)
            elif 'k' in text:
                return int(float(text.replace('k', '').strip()) * 1_000)
            else:
                clean_txt = re.sub(r'[^\d]', '', text)
                return int(clean_txt) if clean_txt else 0
        except ValueError:
            return 0
