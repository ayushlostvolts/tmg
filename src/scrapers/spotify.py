import requests
import json
import re
import logging
from bs4 import BeautifulSoup
from src.scrapers.base import BaseScraper
from src.config import (
    SPOTIFY_GLOBAL_VIRAL_50_PLAYLIST_ID,
    SPOTIFY_CITY_PLAYLISTS,
    SPOTIFY_CLIENT_ID,
    SPOTIFY_CLIENT_SECRET
)

logger = logging.getLogger(__name__)

class SpotifyScraper(BaseScraper):
    def __init__(self):
        super().__init__("SpotifyScraper")

    async def scrape(self) -> list:
        results = []
        
        # 1. Scrape Spotify Global Viral 50
        logger.info("Scraping Spotify Global Viral 50...")
        global_tracks = self.fetch_playlist(SPOTIFY_GLOBAL_VIRAL_50_PLAYLIST_ID, "Global", "viral_global_daily")
        results.extend(global_tracks)
        
        # 2. Scrape Spotify Local Pulse / City Charts
        for city, playlist_id in SPOTIFY_CITY_PLAYLISTS.items():
            logger.info(f"Scraping Spotify Local Pulse for {city}...")
            city_tracks = self.fetch_playlist(playlist_id, city, f"spotify_local_pulse_{city.lower()}")
            results.extend(city_tracks)
            
        return results

    def fetch_playlist(self, playlist_id: str, region: str, chart_name: str) -> list:
        # First, try to use Spotipy API if keys are provided
        if SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET:
            try:
                return self.fetch_playlist_via_api(playlist_id, region, chart_name)
            except Exception as e:
                logger.warning(f"Spotify API fetch failed ({e}). Falling back to embed scraping.")

        # Fallback: Scrape the public Spotify Embed page
        try:
            return self.fetch_playlist_via_embed(playlist_id, region, chart_name)
        except Exception as e:
            logger.error(f"Failed to scrape Spotify playlist {playlist_id} via embed: {e}")
            return []

    def fetch_playlist_via_api(self, playlist_id: str, region: str, chart_name: str) -> list:
        # Lazy import of spotipy
        import spotipy
        from spotipy.oauth2 import SpotifyClientCredentials
        
        ccm = SpotifyClientCredentials(client_id=SPOTIFY_CLIENT_ID, client_secret=SPOTIFY_CLIENT_SECRET)
        sp = spotipy.Spotify(client_credentials_manager=ccm)
        
        tracks_data = sp.playlist_tracks(playlist_id, limit=50)
        tracks = []
        
        for idx, item in enumerate(tracks_data.get('items', [])):
            track = item.get('track')
            if not track:
                continue
            tracks.append({
                "track_title": track.get('name'),
                "artist_name": track.get('artists')[0].get('name') if track.get('artists') else "Unknown",
                "rank": idx + 1,
                "region_or_city": region,
                "chart_name": chart_name
            })
        return tracks

    def fetch_playlist_via_embed(self, playlist_id: str, region: str, chart_name: str) -> list:
        # Spotify Embed URL is public and contains JSON representations of the tracks
        url = f"https://open.spotify.com/embed/playlist/{playlist_id}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            raise Exception(f"Spotify Embed request failed with status code {response.status_code}")
            
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Look for script tag with playlist initial state
        # In newer spotify embed pages, data is in a script tag with id "__NEXT_DATA__", "resource", or "initial-state"
        script_tag = (
            soup.find("script", id="__NEXT_DATA__") or 
            soup.find("script", id="resource") or 
            soup.find("script", id="initial-state")
        )
        
        tracks = []
        if script_tag:
            try:
                data = json.loads(script_tag.string)
                # Parse structure
                if "props" in data:
                    # New __NEXT_DATA__ structure
                    track_list = data.get("props", {}).get("pageProps", {}).get("state", {}).get("data", {}).get("entity", {}).get("trackList", [])
                    for idx, item in enumerate(track_list[:50]):
                        tracks.append({
                            "track_title": item.get("title"),
                            "artist_name": item.get("subtitle", "Unknown"),
                            "rank": idx + 1,
                            "region_or_city": region,
                            "chart_name": chart_name
                        })
                    if tracks:
                        return tracks
                        
                if "tracks" in data:
                    items = data["tracks"]["items"]
                elif "resource" in data and "tracks" in data["resource"]:
                    items = data["resource"]["tracks"]["items"]
                else:
                    items = []
                
                for idx, item in enumerate(items[:50]):
                    # Check nested structure
                    track_data = item.get("track", item)
                    tracks.append({
                        "track_title": track_data.get("name"),
                        "artist_name": track_data.get("artists", [{}])[0].get("name", "Unknown"),
                        "rank": idx + 1,
                        "region_or_city": region,
                        "chart_name": chart_name
                    })
                return tracks
            except Exception as ex:
                logger.warning(f"Error parsing script tag JSON: {ex}")
                
        # Regex fallback if script tag is not present or structure changed
        # Scan page content for track lists
        matches = re.findall(r'"track":\s*({.*?})', response.text)
        if matches:
            for idx, match in enumerate(matches[:50]):
                try:
                    track_data = json.loads(match)
                    tracks.append({
                        "track_title": track_data.get("name"),
                        "artist_name": track_data.get("artists", [{}])[0].get("name", "Unknown"),
                        "rank": idx + 1,
                        "region_or_city": region,
                        "chart_name": chart_name
                    })
                except Exception:
                    continue
            if tracks:
                return tracks
                
        # Playwright fallback if static requests fail
        # This is asynchronous and handles JS rendering
        # (Usually Embed does not require this, but it serves as a safety net)
        raise Exception("Static embed scraping extraction failed.")
