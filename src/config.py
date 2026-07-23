import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Project Roots
BASE_DIR = Path(__file__).resolve().parent.parent

# Database configuration (Defaults to SQLite for local development/testing)
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "predator_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")

# Fallback SQLite DB path if Postgres is unavailable
SQLITE_DB_PATH = BASE_DIR / "predator_local.db"

# ClickUp config
CLICKUP_API_KEY = os.getenv("CLICKUP_API_KEY", "")
CLICKUP_LIST_ID = os.getenv("CLICKUP_LIST_ID", "")
CLICKUP_ARCHIVE_LIST_ID = os.getenv("CLICKUP_ARCHIVE_LIST_ID", "")

# Spotify credentials
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "")

# Scraper Settings
SCRAPING_INTERVAL_HOURS = int(os.getenv("SCRAPING_INTERVAL_HOURS", "12"))
RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "3"))
CHART_JUMP_THRESHOLD_24H = int(os.getenv("CHART_JUMP_THRESHOLD_24H", "30")) # Flag if track jumps X ranks or more

# 2026 Master Dictionary (The Whitelist)
ARRAY_A_CORE_FORMATS = [
    "Sped Up", "spedup", "sped uup", "spdup", "spd up",
    "Slowed", "slwed", "slowed + reverb", "rvrb",
    "Remix", "Mashup", "Edit",
    "Acapella", "accapella", "vocals only",
    "Instrumental", "Type Beat",
    "WIP", "Teaser", "Snippet",
    "Leak", "Unreleased", "Leaked"
]

ARRAY_B_MICRO_GENRES = [
    "Hardtekk", "hardtek", "tekk",
    "Jersey Club", "Krushclub", "Mylancore",
    "Speed Garage", "UKG", "Amapiano",
    "Hyperpop", "Sigmacore", "Bitpop", "Glitchcore",
    "Breakcore", "Hoodtrap", "Soul Jazz",
    "Hardstyle", "Jumpstyle", "BP", "The Dark Triad", "BP Edit"
]

ARRAY_C_AI_FRONTIER = [
    "Suno", "Suno AI", "Udio",
    "AI Song", "AI Cover",
    "Brainrot", "Skibidi", "Sigma"
]

ARRAY_D_SOUNDCLOUD_SLANG = [
    "#Bootleg", "#Flip", "#VIP", "#Dubplate", "#ID", "#FreeForProfit"
]

ARRAY_E_FOREIGN_ALLOCATION = [
    "Спид ап",      # Russian: Sped Up
    "Acelerado",    # Spanish/Portuguese: Sped Up
    "Ralentizado"   # Spanish: Slowed
]

# Excluded Genres (from foreign translations or general lists)
EXCLUDED_GENRES = ["Phonk", "Brazilian Funk"]

# Combined Whitelist for Option B Injection query building
MASTER_DICTIONARY_WHITELIST = (
    ARRAY_A_CORE_FORMATS +
    ARRAY_B_MICRO_GENRES +
    ARRAY_C_AI_FRONTIER +
    ARRAY_D_SOUNDCLOUD_SLANG +
    ARRAY_E_FOREIGN_ALLOCATION
)

# Absolute Blacklist (The Kill-Switch Array)
ABSOLUTE_BLACKLIST = [
    "Tutorial", "How To", "Breakdown", "Making Of", "FL Studio", "Ableton",
    "Vlog", "Podcast", "Reaction", "Review",
    "Karaoke", "Official Music Video",
    "1 Hour Loop" # Extended Loop & Loop are allowed, but exact "1 Hour Loop" is killed
]

# Spotify Playlists / City Charts configuration
SPOTIFY_GLOBAL_VIRAL_50_PLAYLIST_ID = "37i9dQZEVXbMDoHDwVN2tF" # Top 50 - Global
SPOTIFY_CITY_PLAYLISTS = {
    "Berlin": "37i9dQZEVXbJiZCn6v4X6f", # Top 50 Berlin
    "London": "37i9dQZEVXbLN1G3X2JuGG", # Top 50 London
}

# Shazam Chart Configuration
SHAZAM_GLOBAL_DISCOVERY_URL = "https://www.shazam.com/charts/discovery/global"
SHAZAM_CITY_DISCOVERY_URLS = {
    "Berlin": "https://www.shazam.com/charts/discovery/germany/berlin",
    "London": "https://www.shazam.com/charts/discovery/united-kingdom/london",
}

# Beatport Chart Configuration
BEATPORT_TOP_100_URL = "https://www.beatport.com/top-100"

# Apple Music Trending searches live site (could be scraped or API simulated)
APPLE_MUSIC_TRENDING_URL = "https://amp-api.music.apple.com/v1/catalog/us/trending/searches"
