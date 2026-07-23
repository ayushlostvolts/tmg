import logging
import math
from src.config import MASTER_DICTIONARY_WHITELIST

logger = logging.getLogger(__name__)

# Hype Dictionary definitions (PRD 6.2)
HYPE_CONVERSION_STRINGS = [
    "spotify", "apple music", "release this", "drop this", "need this id"
]

HYPE_SLANG_STRINGS = [
    "aura", "rizz", "bop", "canon event", "serve", "slay", "pop off", "based"
]

def analyze_hype_comments(comments: list) -> float:
    """
    Performs raw text string-matching on comments to calculate the density of hype keywords.
    Returns a float representing the comment density (0.0 to 1.0).
    """
    if not comments:
        return 0.0
        
    match_count = 0
    all_hype_terms = HYPE_CONVERSION_STRINGS + HYPE_SLANG_STRINGS
    
    for comment in comments:
        comment_lower = comment.lower()
        # Check if comment contains any of the hype terms (case-insensitive)
        for term in all_hype_terms:
            if term in comment_lower:
                match_count += 1
                break # Count at most one match per comment to calculate comment-based density
                
    density = match_count / len(comments)
    logger.debug(f"Hype comment density: {density:.2%} ({match_count}/{len(comments)})")
    return density

def calculate_growth_curve(hourly_logs: list) -> tuple:
    """
    Calculates the growth curve type and percentage jump.
    Returns (curve_index, percentage_jump, curve_type)
    - curve_index: ratio of acceleration (> 1.2 means exponential)
    - percentage_jump: view increase percentage
    - curve_type: "exponential", "linear", or "decelerating"
    """
    if len(hourly_logs) < 2:
        return 1.0, 0.0, "linear"
        
    start_views = hourly_logs[0]["views"]
    end_views = hourly_logs[-1]["views"]
    
    # Calculate percentage jump
    views_delta = end_views - start_views
    percentage_jump = (views_delta / max(1, start_views)) * 100.0
    
    if len(hourly_logs) < 3:
        return 1.0, percentage_jump, "linear"
        
    # Split logs into first half and second half
    mid_idx = len(hourly_logs) // 2
    mid_views = hourly_logs[mid_idx]["views"]
    
    growth_first_half = mid_views - start_views
    growth_second_half = end_views - mid_views
    
    # Calculate acceleration/curve ratio
    if growth_first_half <= 0:
        if growth_second_half > 0:
            curve_index = 3.0 # Highly exponential (flat then spike)
        else:
            curve_index = 1.0
    else:
        curve_index = growth_second_half / growth_first_half
        
    if curve_index > 1.2:
        curve_type = "exponential"
    elif curve_index < 0.8:
        curve_type = "decelerating"
    else:
        curve_type = "linear"
        
    return curve_index, percentage_jump, curve_type

def check_title_collision(title: str) -> bool:
    """
    Checks if a video's title contains two or more distinct whitelist keywords (PRD 6.4).
    """
    title_lower = title.lower()
    matches = 0
    for kw in MASTER_DICTIONARY_WHITELIST:
        if kw.lower() in title_lower:
            matches += 1
            if matches >= 2:
                return True
    return False

def check_god_tier_override(views: int, comments: int, likes: int, 
                             has_synergy: bool, is_vip: bool) -> tuple:
    """
    Checks if the video meets any God-Tier override criteria (PRD 3.3, 6.1, 8.2).
    Returns (is_god_tier, reason)
    """
    # 1. 100k Volume Override: Hits 100,000 views in 24 hours/cycle (PRD 3.3)
    if views >= 100000:
        return True, "100k Volume Override"
        
    # 2. Extreme Comment Ratio: Hits 50k views with comment ratio > 20% (PRD 6.1)
    if views >= 50000 and comments > 0:
        comment_ratio = comments / views
        if comment_ratio > 0.20:
            return True, f"Extreme Comment Ratio ({comment_ratio:.1%})"
            
    # 3. View Freeze Bypass (YouTube Security Audit) (PRD 6.1)
    # If Likes > Views OR Comments > (Views * 0.2), views are frozen.
    if likes > views:
        return True, f"View Freeze Bypass (Likes {likes} > Views {views})"
    if views > 0 and comments > (views * 0.20):
        return True, f"View Freeze Bypass (Comments {comments} > 20% of Views {views})"
        
    # 4. Dual-Platform Synergy (PRD 4.4)
    if has_synergy:
        return True, "Dual-Platform Chart Synergy"
        
    # 5. VIP Whitelist Bypass (PRD 6.4)
    if is_vip:
        return True, "VIP Whitelist Bypass"
        
    return False, None

def calculate_predator_score(views_delta: int, comments_count: int, 
                             comments_disabled: bool, comments_list: list, 
                             title: str, is_part_of_cluster: bool, 
                             has_synergy: bool, is_vip: bool) -> tuple:
    """
    Calculates the 0-100 Predator Score based on views velocity, comment density,
    collision, clustering, and platform synergy.
    Returns (score, breakdown_dict)
    """
    breakdown = {}
    
    # 1. Base Score from View Velocity
    # Target baseline: 4,000 views in 12h = 40 points
    # Max base velocity score = 60 points (for 20k+ views delta)
    base_target = 12000 if comments_disabled else 4000
    
    if views_delta >= base_target:
        # Base 40 points for passing floor
        excess = views_delta - base_target
        # Add up to 20 additional points for higher views
        extra_points = min(20, int((excess / max(1, 20000 - base_target)) * 20))
        base_score = 40 + extra_points
    else:
        # Scale down if below floor (though normally killed, score can be evaluated)
        base_score = int((views_delta / max(1, base_target)) * 40)
        
    breakdown["base_velocity"] = base_score
    score = base_score
    
    # 2. Hype Comment Density Boost (PRD 6.2)
    # Fetch top comments and analyze density of hype terms.
    # High density (>= 15%) gives +20 points boost. Medium density (>= 5%) gives +10 points.
    density = analyze_hype_comments(comments_list)
    breakdown["hype_density"] = density
    
    if density >= 0.15:
        hype_boost = 20
    elif density >= 0.05:
        hype_boost = 10
    else:
        hype_boost = 0
    breakdown["hype_boost"] = hype_boost
    score += hype_boost
    
    # 3. Collision Multiplier (PRD 6.4)
    # Title contains 2+ distinct whitelisted keywords -> +15 points
    has_collision = check_title_collision(title)
    breakdown["title_collision"] = has_collision
    if has_collision:
        collision_boost = 15
        score += collision_boost
        breakdown["collision_boost"] = collision_boost
        
    # 4. Title Clustering Boost (PRD 7.0)
    # If part of a cluster of similar original tracks -> +15 points
    breakdown["part_of_cluster"] = is_part_of_cluster
    if is_part_of_cluster:
        cluster_boost = 15
        score += cluster_boost
        breakdown["cluster_boost"] = cluster_boost
        
    # 5. Cross-Platform Synergy Boost (PRD 4.4)
    # If charting on Spotify/Shazam/Apple/Beatport -> +30 points
    breakdown["has_synergy"] = has_synergy
    if has_synergy:
        synergy_boost = 30
        score += synergy_boost
        breakdown["synergy_boost"] = synergy_boost
        
    # Clamp score between 0 and 100
    final_score = max(0, min(100, score))
    
    # VIP channel automatically scores 100
    if is_vip:
        final_score = 100
        breakdown["vip_score_override"] = True
        
    return final_score, breakdown
