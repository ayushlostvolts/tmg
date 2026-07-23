import unicodedata
import re

def normalize_unicode(text: str) -> str:
    """
    Normalizes aesthetic Unicode fonts (fraktur, bold, double-struck, fullwidth, etc.)
    into standard readable alphanumeric text.
    Uses Unicode NFKC normalization.
    """
    if not text:
        return ""
    # NFKC normalizes mathematical alphanumeric symbols, fullwidth characters, etc.
    normalized = unicodedata.normalize('NFKC', text)
    
    # Custom mapping for any symbols that NFKC might miss
    # (e.g. some specific math symbols or obscure fonts)
    return normalized.strip()

def clean_song_title(title: str) -> str:
    """
    Cleans up a song title by removing common YouTube/music noise
    like official video tag, feat. tags, emojis, and standardizes spaces.
    This helps in matching titles across different platforms (e.g., Spotify, Shazam, YouTube).
    """
    title = normalize_unicode(title)
    
    # Lowercase for uniform comparison
    cleaned = title.lower()
    
    # Remove text in parentheses or brackets like (Official Video), [MV], (feat. Artist), etc.
    # We keep the text inside parentheses if it contains "remix", "sped up", "slowed", etc.
    # but for simple matching we can strip standard tags containing "video", "audio", "mv", etc.
    cleaned = re.sub(r'\([^)]*(video|audio|music|mv|lyric|hd|4k|clip)[^)]*\)', '', cleaned)
    cleaned = re.sub(r'\[[^\]]*(video|audio|music|mv|lyric|hd|4k|clip)[^\]]*\]', '', cleaned)
        
    # Remove "feat. ...", "ft. ..."
    cleaned = re.sub(r'(feat\.|ft\.)\s+.*$', '', cleaned)
    
    # Remove emojis and non-alphanumeric chars (keep spaces, apostrophes, hyphens)
    cleaned = re.sub(r'[^\w\s\-\'\/\.\+\&]', '', cleaned)
    
    # Normalize whitespace
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    
    return cleaned

def is_blacklisted(title: str, description: str = "") -> bool:
    """
    Checks if a video title or description matches any of the absolute blacklist terms.
    Blacklist terms:
    - Tutorial, How To, Breakdown, Making Of, FL Studio, Ableton
    - Vlog, Podcast, Reaction, Review
    - Karaoke, Official Music Video
    - 1 Hour Loop (Note: 'Loop' and 'Extended Loop' are strictly ALLOWED. Only exact 1-hour loops are killed).
    """
    norm_title = normalize_unicode(title).lower()
    norm_desc = normalize_unicode(description).lower()
    
    # Specific loop check: Kill exact "1 hour loop" but allow "loop" / "extended loop"
    if "1 hour loop" in norm_title or "1 hour loop" in norm_desc:
        return True
    
    # Check other blacklist terms
    blacklist_terms = [
        "tutorial", "how to", "breakdown", "making of", "fl studio", "ableton",
        "vlog", "podcast", "reaction", "review",
        "karaoke", "official music video"
    ]
    
    for term in blacklist_terms:
        if term in norm_title or term in norm_desc:
            return True
            
    return False

def contains_keywords(title: str, keywords: list) -> bool:
    """
    Checks if the normalized title contains any of the whitelist keywords.
    Case-insensitive match.
    """
    norm_title = normalize_unicode(title).lower()
    for kw in keywords:
        # Check as a word-boundary match or simple substring depending on keyword
        kw_lower = kw.lower()
        if kw_lower in norm_title:
            return True
    return False

def get_base_song_title(title: str) -> str:
    """
    Strips all whitelist keywords, formats, and micro-genres from the title
    to retrieve the underlying original song title (useful for clustering).
    """
    from src.config import MASTER_DICTIONARY_WHITELIST
    
    cleaned = clean_song_title(title)
    
    # Sort whitelist keywords by length descending to match longest terms first
    sorted_keywords = sorted(MASTER_DICTIONARY_WHITELIST, key=len, reverse=True)
    
    # Escape keywords for regex
    escaped_keywords = [re.escape(kw.lower()) for kw in sorted_keywords]
    
    # Replace keywords
    for kw in escaped_keywords:
        # Standalone word boundary match
        cleaned = re.sub(rf'\b{kw}\b', '', cleaned)
        cleaned = re.sub(rf'\s+{kw}\s+', ' ', cleaned)
        if kw.startswith('#') or kw.startswith(r'\#'):
            # hashtags might not work well with \b word boundaries in some regex engines
            clean_kw = kw.replace(r'\#', '#').replace('#', '')
            cleaned = re.sub(rf'#?{clean_kw}\b', '', cleaned)
            
    # Clean up any leftover punctuation, double hyphens, or spaces
    cleaned = re.sub(r'\s+[\-\+\&/]\s+', ' ', cleaned) # remove dangling operators
    cleaned = re.sub(r'[\-\+\&/]+$', '', cleaned)       # remove trailing operators
    cleaned = re.sub(r'^[\-\+\&/]+', '', cleaned)       # remove leading operators
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    
    return cleaned

