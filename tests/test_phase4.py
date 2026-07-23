import pytest
import datetime
import json
from src.normalizer import get_base_song_title, clean_song_title
from src.scoring import (
    analyze_hype_comments,
    calculate_growth_curve,
    check_title_collision,
    check_god_tier_override,
    calculate_predator_score
)
from src.trend_logic import check_title_clustering, trigger_format_counter_strike
from src.database import DatabaseConnection
from src.redis_queue import ClickUpTaskQueue

def test_base_title_extraction():
    # Test that whitelisted formats/micro-genres are successfully stripped
    assert get_base_song_title("Cruel Summer (Hardtekk Remix) - Sped Up") == "cruel summer"
    assert get_base_song_title("Taylor Swift - Cruel Summer (Slowed)") == "taylor swift cruel summer"
    assert get_base_song_title("Cruel Summer [Type Beat]") == "cruel summer"
    assert get_base_song_title("Cruel Summer (VIP Dubplate) #Bootleg") == "cruel summer"

def test_comment_hype_analysis():
    # Comments with zero hype words
    flat_comments = ["great video", "love the visual", "amazing mix", "what is this?"]
    assert analyze_hype_comments(flat_comments) == 0.0
    
    # Comments with high density of hype
    hype_comments = [
        "this is absolute aura!", 
        "drop this ID on Spotify please!", 
        "wow this is a bop", 
        "such a rizz song", 
        "need this release this now!"
    ]
    # All 5 comments contain at least one hype term: aura, Spotify, bop, rizz, release this
    assert analyze_hype_comments(hype_comments) == 1.0
    
    # Partial density
    mixed = ["nice edit", "drop this", "cool video", "this is based"]
    # drop this (conversion), based (slang) -> 2 out of 4 = 50%
    assert analyze_hype_comments(mixed) == 0.50

def test_growth_curve_calculations():
    linear_logs = [
        {"views": 100},
        {"views": 200},
        {"views": 300}
    ]
    curve_index, jump, curve_type = calculate_growth_curve(linear_logs)
    assert curve_type == "linear"
    assert jump == 200.0
    
    # 2. Exponential/accelerating growth logs
    expo_logs = [
        {"views": 100},
        {"views": 120}, # +20
        {"views": 150}, # +30
        {"views": 500}  # +350 (massive acceleration at the end)
    ]
    curve_index, jump, curve_type = calculate_growth_curve(expo_logs)
    assert curve_type == "exponential"
    assert curve_index > 1.2

def test_title_collision():
    # Contains Sped Up & Hardtekk (2 whitelist terms) -> Collision
    assert check_title_collision("Cruel Summer Sped Up Hardtekk") is True
    # Contains only Sped Up -> No Collision
    assert check_title_collision("Cruel Summer Sped Up") is False

def test_god_tier_overrides():
    # 100k views override
    is_god, reason = check_god_tier_override(views=120000, comments=10, likes=100, has_synergy=False, is_vip=False)
    assert is_god is True
    assert reason == "100k Volume Override"
    
    # Extreme comment ratio (50k+ views and comments/views > 20%)
    is_god, reason = check_god_tier_override(views=60000, comments=15000, likes=500, has_synergy=False, is_vip=False)
    assert is_god is True
    assert "Extreme Comment Ratio" in reason
    
    # View Freeze Bypass (Likes > Views)
    is_god, reason = check_god_tier_override(views=500, comments=5, likes=600, has_synergy=False, is_vip=False)
    assert is_god is True
    assert "View Freeze Bypass" in reason
    
    # View Freeze Bypass (Comments > Views * 0.2)
    is_god, reason = check_god_tier_override(views=1000, comments=250, likes=50, has_synergy=False, is_vip=False)
    assert is_god is True
    assert "View Freeze Bypass" in reason
    
    # Dual-Platform Synergy
    is_god, reason = check_god_tier_override(views=4500, comments=10, likes=100, has_synergy=True, is_vip=False)
    assert is_god is True
    assert reason == "Dual-Platform Chart Synergy"

def test_predator_score_math():
    # Standard track hitting 5,000 views delta (passed floor), low comments
    score, breakdown = calculate_predator_score(
        views_delta=5000,
        comments_count=10,
        comments_disabled=False,
        comments_list=[],
        title="Cruel Summer Sped Up",
        is_part_of_cluster=False,
        has_synergy=False,
        is_vip=False
    )
    # Passed floor -> base velocity score >= 40
    assert score >= 40
    assert score < 60
    
    # Track with comments disabled (target floor is 12k views. 5k views delta is below floor)
    score_disabled, _ = calculate_predator_score(
        views_delta=5000,
        comments_count=0,
        comments_disabled=True,
        comments_list=[],
        title="Cruel Summer Sped Up",
        is_part_of_cluster=False,
        has_synergy=False,
        is_vip=False
    )
    # Below floor -> score < 40
    assert score_disabled < 40

    # Maxed-out track with Hype, Collision, and Synergy
    max_score, _ = calculate_predator_score(
        views_delta=25000,
        comments_count=200,
        comments_disabled=False,
        comments_list=["this is aura", "Spotify release", "drop this ID", "rizz bop"],
        title="Cruel Summer Hardtekk Sped Up", # Collision (Hardtekk + Sped Up)
        is_part_of_cluster=True,
        has_synergy=True,
        is_vip=False
    )
    assert max_score == 100

def test_title_clustering_integration():
    db = DatabaseConnection()
    db.create_tables()
    db.execute("DELETE FROM tracked_videos")
    
    # Insert 5 distinct videos with same base title from DIFFERENT channels
    for i in range(5):
        db.add_tracked_video(
            video_id=f"yt_test_cluster_{i}",
            title="Cruel Summer Sped Up",
            artist="Taylor Swift",
            channel_id=f"channel_{i}",
            is_vip=False,
            is_god_tier=False,
            views=4500,
            likes=10,
            comments=5,
            subscribers=1000,
            comments_disabled=False
        )
        db.update_tracked_video(f"yt_test_cluster_{i}", {"passed_floor": True})
        
    # Check clustering for the first video
    is_clustered = check_title_clustering(db, "yt_test_cluster_0", "Cruel Summer Sped Up")
    assert is_clustered is True
    
    # Clean up DB
    db.execute("DELETE FROM tracked_videos")

def test_format_counter_strike_integration():
    db = DatabaseConnection()
    db.create_tables()
    db.execute("DELETE FROM youtube_search_queue")
    
    # Trigger counter strike for "Cruel Summer - Sped Up"
    # Should enqueue "cruel summer slowed + reverb"
    triggered = trigger_format_counter_strike(db, "Cruel Summer - Sped Up", "Taylor Swift")
    assert triggered is True
    
    # Fetch from search queue
    row = db.fetchone("SELECT query FROM youtube_search_queue WHERE source = 'format_counter_strike'")
    assert row is not None
    assert row["query"] == "cruel summer slowed + reverb"
    
    # Clean up DB
    db.execute("DELETE FROM youtube_search_queue")

def test_task_queue_drip_fallback():
    db = DatabaseConnection()
    db.create_tables()
    
    queue = ClickUpTaskQueue(db)
    # Ensure it enqueues correctly (will fallback to DB queue since Redis is not running locally)
    payload = {"track_title": "Test Drip Track", "artist_name": "Test Artist"}
    
    # Clear existing
    db.execute("DELETE FROM clickup_task_queue")
    
    queue.enqueue(payload)
    assert queue.get_pending_count() == 1
    
    task_id, popped_payload = queue.dequeue()
    assert popped_payload["track_title"] == "Test Drip Track"
    assert task_id is not None
    
    queue.mark_completed(task_id)
    assert queue.get_pending_count() == 0
    
    # Clean up DB
    db.execute("DELETE FROM clickup_task_queue")
