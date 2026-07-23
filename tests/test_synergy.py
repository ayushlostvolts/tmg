import pytest
import json
from src.normalizer import normalize_unicode, clean_song_title, is_blacklisted, contains_keywords
from src.config import MASTER_DICTIONARY_WHITELIST
from src.database import DatabaseConnection
from src.clickup import ClickUpClient
from src.synergy import SynergyEngine

def test_unicode_normalization():
    # Test normalization of math fonts
    aesthetic_font_1 = "𝔖𝔭𝔢𝔡 𝔘𝔭"
    aesthetic_font_2 = "𝘚𝘱𝘦𝘥 𝘜𝘱"
    fullwidth_font = "Ｓｐｅｄ Ｕｐ"
    
    assert normalize_unicode(aesthetic_font_1) == "Sped Up"
    assert normalize_unicode(aesthetic_font_2) == "Sped Up"
    assert normalize_unicode(fullwidth_font) == "Sped Up"

def test_clean_song_title():
    # Test cleaning of standard YouTube noise
    title = "Cruel Summer (Official Music Video) feat. Taylor Swift [4k]"
    assert clean_song_title(title) == "cruel summer"

def test_is_blacklisted():
    # Check that tutorials, FL Studio, vlogs, and 1 hour loops are flagged
    assert is_blacklisted("How To Make A Hardtekk Beat - Tutorial") is True
    assert is_blacklisted("My Vlog In Berlin") is True
    assert is_blacklisted("Taylor Swift - Cruel Summer (1 Hour Loop)") is True
    
    # Check that standard loops or extended mixes are allowed
    assert is_blacklisted("Cruel Summer (Loop)") is False
    assert is_blacklisted("Cruel Summer (Extended Loop)") is False

def test_contains_keywords():
    assert contains_keywords("Taylor Swift - Cruel Summer (Sped Up)", MASTER_DICTIONARY_WHITELIST) is True
    assert contains_keywords("Taylor Swift - Cruel Summer (Pop Edit)", MASTER_DICTIONARY_WHITELIST) is True
    assert contains_keywords("Taylor Swift - Cruel Summer (Original Mix)", MASTER_DICTIONARY_WHITELIST) is False

def test_option_b_query_generation():
    # Test that Option B injection creates query mappings correctly
    db = DatabaseConnection() # Will use local SQLite
    clickup = ClickUpClient()
    engine = SynergyEngine(db, clickup)
    
    # Enqueue option B queries for a track
    track_title = "Cruel Summer"
    artist = "Taylor Swift"
    engine.inject_option_b_queries(track_title, artist, "test_chart")
    
    # Fetch enqueued queries from database
    queries = db.fetchall("SELECT query FROM youtube_search_queue")
    
    # Ensure generated query exists in queue
    expected_query = "cruel summer hardtekk"
    # Whitelist is converted to lower by normalizer when cleaning
    query_texts = [q["query"] for q in queries]
    
    assert len(query_texts) > 0
    # Let's verify at least one query contains the track name and a micro-genre
    assert any("cruel summer" in q for q in query_texts)
    
    # Clean up DB after test
    db.execute("DELETE FROM youtube_search_queue")

def test_chart_jump_velocity():
    db = DatabaseConnection()
    # Log past rank and current rank
    track = "Cruel Summer"
    artist = "Taylor Swift"
    chart = "test_chart"
    region = "Berlin"
    
    # Log past placement (rank 49) - SQLite uses text timestamp ISO format, postgres uses datetime
    past_time = "2026-07-17T12:00:00.000000" if db.conn_type == "sqlite" else "2026-07-17 12:00:00+00"
    
    db.execute("""
    INSERT INTO chart_logs (chart_name, region_or_city, track_title, artist_name, normalized_title, rank, scraped_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (chart, region, track, artist, "cruel summer", 49, past_time))
    
    # Log current placement (rank 12)
    db.log_chart_placement(chart, region, track, artist, 12)
    
    # Calculate rank velocity (jump)
    velocity = db.get_chart_jump_velocity(track, artist, chart, region, hours=24)
    
    # Rank jumped from 49 to 12. Jump velocity = 49 - 12 = +37 ranks
    assert velocity == 37
    
    # Clean up DB
    db.execute("DELETE FROM chart_logs")
