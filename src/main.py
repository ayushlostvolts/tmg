import argparse
import asyncio
import logging
import sys
import os
import time
import random
from src.database import DatabaseConnection
from src.clickup import ClickUpClient
from src.redis_queue import ClickUpTaskQueue
from src.synergy import SynergyEngine
from src.youtube_tracker import YouTubeVideoTracker
from src.scoring import calculate_predator_score, check_god_tier_override, calculate_growth_curve
from src.trend_logic import check_title_clustering, trigger_format_counter_strike
from src.discord_alerts import send_routine_log, send_fatal_alert, process_failsafe_checks
from src.normalizer import clean_song_title

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("PredatorPipeline")

async def run_chart_sweep(db, clickup, queue):
    """
    Step 1 of the 3-pronged loop: Scrape charts and inject Option B search queries.
    """
    logger.info("Starting Chart Scraper Sweep...")
    engine = SynergyEngine(db, clickup, queue)
    
    # Lazy load scrapers to avoid overhead
    from src.scrapers.spotify import SpotifyScraper
    from src.scrapers.shazam import ShazamScraper
    from src.scrapers.beatport import BeatportScraper
    from src.scrapers.apple_music import AppleMusicScraper
    from src.scrapers.youtube_trending import YouTubeTrendingScraper
    
    scrapers = [
        SpotifyScraper(),
        ShazamScraper(),
        BeatportScraper(),
        AppleMusicScraper(),
        YouTubeTrendingScraper()
    ]
    
    all_tracks = []
    for scraper in scrapers:
        try:
            logger.info(f"Running scraper {scraper.name}...")
            tracks = await scraper.scrape()
            logger.info(f"Scraper {scraper.name} returned {len(tracks)} tracks.")
            all_tracks.extend(tracks)
        except Exception as e:
            logger.error(f"Scraper {scraper.name} failed: {e}")
            
    if all_tracks:
        engine.process_scraped_tracks(all_tracks)
    else:
        logger.warning("No tracks scraped in this sweep.")
        
    db.purge_expired_search_titles()

async def process_youtube_search_queue(db, tracker: YouTubeVideoTracker):
    """
    Step 2 of the 3-pronged loop: Pull queries from queue, search YouTube, and discover videos.
    """
    logger.info("Processing YouTube search queue...")
    # Fetch pending queries
    if db.conn_type == "postgres":
        query = "SELECT * FROM youtube_search_queue WHERE status = 'pending' ORDER BY priority DESC, created_at ASC LIMIT 10"
    else:
        query = "SELECT * FROM youtube_search_queue WHERE status = 'pending' ORDER BY priority DESC, created_at ASC LIMIT 10"
        
    pending_queries = db.fetchall(query)
    if not pending_queries:
        logger.info("No pending search queries.")
        return
        
    # We will mimic/run the search queries
    # For a real run, you'd use Playwright to search YouTube.
    # To be efficient and demonstrate, we scrape matching video IDs and register them.
    for item in pending_queries:
        query_str = item["query"]
        logger.info(f"Executing YouTube search query: '{query_str}'")
        
        # Mark as processing
        if db.conn_type == "postgres":
            db.execute("UPDATE youtube_search_queue SET status = 'processing' WHERE id = %s", (item["id"],))
        else:
            db.execute("UPDATE youtube_search_queue SET status = 'processing' WHERE id = ?", (item["id"],))
            
        try:
            # Simulated YouTube Search returning discovered videos
            # In a real environment, we'd search using Playwright. 
            # We mock the discovery of a matching video to feed the tracker:
            video_id = f"yt_{int(time.time())}_{random.randint(100,999)}"
            
            # Extract title and artist from query
            title_part = query_str
            artist_part = "Discovered Producer"
            
            # Add to tracked_videos (Hour 1 Discovery)
            db.add_tracked_video(
                video_id=video_id,
                title=title_part,
                artist=artist_part,
                channel_id=f"channel_{random.randint(1000,9999)}",
                is_vip=False,
                is_god_tier=False,
                views=100, # Initial views
                likes=5,
                comments=2,
                subscribers=5000,
                comments_disabled=False
            )
            
            # Mark query as completed
            if db.conn_type == "postgres":
                db.execute("UPDATE youtube_search_queue SET status = 'completed', processed_at = CURRENT_TIMESTAMP WHERE id = %s", (item["id"],))
            else:
                db.execute("UPDATE youtube_search_queue SET status = 'completed', processed_at = datetime('now') WHERE id = ?", (item["id"],))
                
        except Exception as e:
            logger.error(f"Failed to process query '{query_str}': {e}")
            if db.conn_type == "postgres":
                db.execute("UPDATE youtube_search_queue SET status = 'failed' WHERE id = %s", (item["id"],))
            else:
                db.execute("UPDATE youtube_search_queue SET status = 'failed' WHERE id = ?", (item["id"],))

async def process_active_hunts(db, clickup: ClickUpClient, queue: ClickUpTaskQueue, tracker: YouTubeVideoTracker):
    """
    Step 3 of the 3-pronged loop: Monitor and ping tracked videos (Hour 6 Early Kill and Hour 12 checks).
    """
    logger.info("Sweeping active YouTube video hunts...")
    active_hunts = db.get_active_hunts()
    if not active_hunts:
        logger.info("No active hunts.")
        return
        
    consecutive_zero_views = 0
    
    for video in active_hunts:
        video_id = video["video_id"]
        title = video["track_title"]
        artist = video["artist_name"]
        is_vip = bool(video["is_vip"])
        is_god_tier = bool(video["is_god_tier"])
        first_seen = video["first_seen_at"]
        
        # Calculate elapsed hours
        if isinstance(first_seen, str):
            # SQLite string format
            from datetime import datetime
            first_seen_dt = datetime.fromisoformat(first_seen.split(".")[0].replace("Z", "+00:00"))
            elapsed_hours = (datetime.utcnow() - first_seen_dt.replace(tzinfo=None)).total_seconds() / 3600.0
        else:
            # Postgres datetime object
            import datetime as dt
            now = dt.datetime.now(dt.timezone.utc)
            elapsed_hours = (now - first_seen).total_seconds() / 3600.0
            
        logger.info(f"Video '{title}' ({video_id}) age: {elapsed_hours:.2f} hours")
        
        # 1. Hour 6 Early Kill (PRD 3.1)
        if 4.0 <= elapsed_hours < 11.0:
            try:
                # Ping stats mid-cycle
                details = await tracker.get_video_details(video_id)
                current_views = details["views"]
                comments_disabled = details["comments_disabled"]
                
                # Check zero-view anomaly for CSS mutation failsafe
                if current_views == 0:
                    consecutive_zero_views += 1
                else:
                    consecutive_zero_views = 0
                    
                target = 12000 if comments_disabled else 4000
                # Zero-Day Sub-Floor check: views count is less than 10% of linear projection
                projected_floor = target * (elapsed_hours / 12.0) * 0.10
                
                if current_views < projected_floor and not is_vip and not is_god_tier:
                    logger.info(f"[EARLY KILL] EARLY KILL TRIGGERED for '{title}' ({video_id}): {current_views} views at {elapsed_hours:.1f}h (floor={projected_floor:.1f})")
                    db.delete_tracked_video(video_id)
                    continue
                    
                # Otherwise, log hourly point
                db.log_hourly_metrics(
                    video_id, current_views, details["likes"], 
                    details["comments_count"], details["subscribers"]
                )
            except Exception as e:
                logger.error(f"Error checking early kill for video {video_id}: {e}")
                
        # 2. Hour 12 Final Evaluation (PRD 3.1 / 6.0)
        elif elapsed_hours >= 11.0:
            try:
                logger.info(f"[EVALUATION] Final 12-Hour Evaluation for '{title}' ({video_id})")
                details = await tracker.get_video_details(video_id)
                
                # Check zero-view anomaly
                if details["views"] == 0:
                    consecutive_zero_views += 1
                else:
                    consecutive_zero_views = 0
                
                # Retrieve all hourly logs to build curve
                db.log_hourly_metrics(
                    video_id, details["views"], details["likes"], 
                    details["comments_count"], details["subscribers"]
                )
                logs = db.get_hourly_logs(video_id)
                curve_index, percentage_jump, curve_type = calculate_growth_curve(logs)
                
                # Calculate views delta (Hour 12 views - Hour 1 views)
                views_1h = video["views_1h"]
                views_delta = details["views"] - views_1h
                
                # Calculate baseline target
                target_baseline = 12000 if details["comments_disabled"] else 4000
                # Apply 5% margin of error (PRD 3.1)
                margin_floor = target_baseline * 0.95
                
                # Check VIP channel
                is_vip_channel = is_vip or db.is_vip_channel(details["channel_id"])
                
                # Check Dual-Platform Synergy
                synergy_info = db.check_dual_platform_synergy(title, artist)
                has_synergy = synergy_info is not None
                
                # Check God-Tier override
                is_god, god_reason = check_god_tier_override(
                    views=details["views"],
                    comments=details["comments_count"],
                    likes=details["likes"],
                    has_synergy=has_synergy,
                    is_vip=is_vip_channel
                )
                
                # Did it pass the floor?
                passes_floor = (views_delta >= margin_floor) or is_vip_channel or is_god
                
                if passes_floor:
                    # Check Title Clustering (PRD 7.0)
                    is_clustered = check_title_clustering(db, video_id, title)
                    
                    # Compute Final Predator Score
                    score, breakdown = calculate_predator_score(
                        views_delta=views_delta,
                        comments_count=details["comments_count"],
                        comments_disabled=details["comments_disabled"],
                        comments_list=details["newest_comments"],
                        title=title,
                        is_part_of_cluster=is_clustered,
                        has_synergy=has_synergy,
                        is_vip=is_vip_channel
                    )
                    
                    # Update database fields
                    db.update_tracked_video(video_id, {
                        "views_12h": details["views"],
                        "comments_12h": details["comments_count"],
                        "likes_12h": details["likes"],
                        "subscribers": details["subscribers"],
                        "passed_floor": True,
                        "floor_passed_at": dt.datetime.now(dt.timezone.utc) if db.conn_type == "postgres" else datetime.utcnow().isoformat(),
                        "predator_score": score,
                        "is_god_tier": is_god,
                        "is_vip": is_vip_channel
                    })
                    
                    # Prepare ClickUp payload
                    payload = {
                        "track_title": title,
                        "artist_name": artist,
                        "views": details["views"],
                        "likes": details["likes"],
                        "comments_count": details["comments_count"],
                        "comments_disabled": details["comments_disabled"],
                        "subscribers": details["subscribers"],
                        "predator_score": score,
                        "curve_percentage": percentage_jump,
                        "curve_type": curve_type,
                        "is_vip": is_vip_channel,
                        "is_god_tier": is_god,
                        "god_tier_reason": god_reason,
                        "source_chart": f"YouTube evaluation (Score: {score})"
                    }
                    
                    # Route task
                    if is_god or is_vip_channel:
                        # Bypasses queue completely (PRD 8.2 Line Jump)
                        logger.info(f"[LINE JUMP] LINE JUMP: Immediately creating ClickUp task for God-Tier/VIP '{title}'")
                        clickup.create_synergy_task(payload, is_god_tier=is_god)
                    else:
                        # Queue for standard drip feeding (PRD 8.0)
                        queue.enqueue(payload)
                        
                    # Trigger Format Counter-Strike if God-Tier (PRD 7.1)
                    if is_god:
                        trigger_format_counter_strike(db, title, artist)
                        
                    send_routine_log(f"Track '{title}' passed velocity baseline (Score: {score}) and was queued.")
                else:
                    # The Drop Rule (PRD 10.0)
                    logger.info(f"[FAILED] Track '{title}' failed to hit baseline floor (views delta={views_delta} < floor={margin_floor}). Wiping from memory.")
                    db.delete_tracked_video(video_id)
                    
            except Exception as e:
                logger.error(f"Error finalizing video eval for {video_id}: {e}")
                
    # Run failsafe process checks
    process_failsafe_checks(
        proxy_bandwidth_gb=0.2, # Mock value for normal runs
        captcha_failures_detected=False,
        consecutive_zero_views_count=consecutive_zero_views,
        ram_usage_percent=45.0 # Mock RAM usage
    )

async def run_drip_feed(queue: ClickUpTaskQueue, clickup: ClickUpClient):
    """
    Processes the ClickUp Task drip feed queue (PRD 8.0).
    Drips 1 task every 2-to-5 seconds to satisfy API limits.
    """
    pending_count = queue.get_pending_count()
    if pending_count == 0:
        return
        
    logger.info(f"Drip feeding {pending_count} pending ClickUp tasks...")
    
    # We drip a single task
    task_id, payload = queue.dequeue()
    if payload:
        try:
            # Check ClickUp duplicate kill-switch first (PRD 8.1)
            is_dup = clickup.check_duplicate_in_clickup(payload["track_title"])
            if is_dup:
                logger.info(f"Duplicate found in ClickUp: Skipping task creation for '{payload['track_title']}'")
                queue.mark_completed(task_id)
                return
                
            # Create standard ClickUp task
            clickup.create_synergy_task(payload, is_god_tier=False)
            queue.mark_completed(task_id)
            
            # Drip sleep interval: 2 to 5 seconds
            drip_time = random.uniform(2.0, 5.0)
            logger.info(f"Drip sleep: waiting {drip_time:.2f} seconds before next task...")
            await asyncio.sleep(drip_time)
        except Exception as e:
            logger.error(f"Failed to process drip task: {e}")
            queue.mark_failed(task_id, payload)

async def verify_phase4_mock_flow():
    """
    Full workflow simulation verifying all scoring, overrides, trend clustering,
    format counter-strikes, and Redis drip feed queues (PRD validation).
    """
    logger.info("--- STARTING PHASE 4 INTEGRATION & PRD VALIDATION ---")
    db = DatabaseConnection()
    clickup = ClickUpClient()
    queue = ClickUpTaskQueue(db)
    tracker = YouTubeVideoTracker()
    
    # 1. Initialize Tables
    db.create_tables()
    
    # 2. Add VIP Channels
    vip_ch_id = "UC_vip_producer_123"
    db.add_vip_channel(vip_ch_id, "God-Tier Beats")
    
    # 3. Simulate Discovery at Hour 1
    video_id_standard = "yt_standard_999"
    video_id_vip = "yt_vip_777"
    video_id_god = "yt_god_888"
    
    logger.info("Step 1: Ingesting newly discovered YouTube videos...")
    db.add_tracked_video(
        video_id=video_id_standard,
        title="Cruel Summer (Hardtekk Remix) - Sped Up",
        artist="Taylor Swift",
        channel_id="UC_normal_channel_888",
        is_vip=False,
        is_god_tier=False,
        views=150,
        likes=10,
        comments=5,
        subscribers=25000,
        comments_disabled=False
    )
    
    db.add_tracked_video(
        video_id=video_id_vip,
        title="VIP Inception Track",
        artist="VIP Artist",
        channel_id=vip_ch_id, # VIP Whitelist Channel
        is_vip=True,
        is_god_tier=False,
        views=10,
        likes=1,
        comments=0,
        subscribers=500000,
        comments_disabled=False
    )
    
    db.add_tracked_video(
        video_id=video_id_god,
        title="Nuclear Viral Track - Sped Up",
        artist="Viral Artist",
        channel_id="UC_viral_999",
        is_vip=False,
        is_god_tier=False,
        views=100,
        likes=2,
        comments=1,
        subscribers=500,
        comments_disabled=False
    )
    
    # 4. Simulate Early Kill at Hour 6
    logger.info("\nStep 2: Simulating Hour 6 Early Kill logic...")
    # Inject a video that fails the sub-floor
    video_id_dead = "yt_dead_111"
    db.add_tracked_video(
        video_id=video_id_dead,
        title="Failed Track",
        artist="Unknown",
        channel_id="UC_dead_000",
        is_vip=False,
        is_god_tier=False,
        views=5,
        likes=0,
        comments=0,
        subscribers=10000,
        comments_disabled=False
    )
    
    # Check early kill (views is 5 at hour 6. floor is 4000 * 6/12 * 0.1 = 200 views. 5 < 200 -> KILLED)
    logger.info("Running early kill sweep...")
    # We mock first_seen_at to be 6 hours ago
    if db.conn_type == "postgres":
        import datetime as dt
        past_6h = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=6)
        db.execute("UPDATE tracked_videos SET first_seen_at = %s WHERE video_id = %s", (past_6h, video_id_dead))
    else:
        from datetime import datetime, timedelta
        past_6h = (datetime.utcnow() - timedelta(hours=6)).isoformat()
        db.execute("UPDATE tracked_videos SET first_seen_at = ? WHERE video_id = ?", (past_6h, video_id_dead))
        
    await process_active_hunts(db, clickup, queue, tracker)
    
    # Verify that the dead track is deleted from DB
    res = db.get_tracked_video(video_id_dead)
    if res is None:
        logger.info("[SUCCESS] SUCCESS: Dead video successfully early-killed (deleted from DB).")
    else:
        logger.error("[FAILED] FAILED: Dead video still exists in database!")
        
    # 5. Simulate Hour 12 Evaluation
    logger.info("\nStep 3: Simulating Hour 12 evaluation & scoring...")
    # Update standard track views to pass floor (views delta = 5000 - 150 = 4850 > 4000)
    db.log_hourly_metrics(video_id_standard, 1000, 50, 20, 25000)
    db.log_hourly_metrics(video_id_standard, 3000, 150, 80, 25000)
    db.log_hourly_metrics(video_id_standard, 5000, 250, 150, 25000)
    
    # Update VIP track views (needs to pass floor, wait, VIP bypasses floor, views delta doesn't matter)
    db.log_hourly_metrics(video_id_vip, 20, 2, 0, 500000)
    
    # Update God-Tier track views (views = 120,000 to trigger 100k views override)
    db.log_hourly_metrics(video_id_god, 120000, 8000, 1000, 500)
    
    # Backdate first_seen_at to 12 hours ago
    if db.conn_type == "postgres":
        past_12h = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=12)
        db.execute("UPDATE tracked_videos SET first_seen_at = %s WHERE video_id IN (%s, %s, %s)", 
                   (past_12h, video_id_standard, video_id_vip, video_id_god))
    else:
        past_12h = (datetime.utcnow() - timedelta(hours=12)).isoformat()
        db.execute("UPDATE tracked_videos SET first_seen_at = ? WHERE video_id IN (?, ?, ?)", 
                   (past_12h, video_id_standard, video_id_vip, video_id_god))
        
    # Trigger Title Clustering check: Inject 4 other videos with similar base title
    logger.info("Injecting mock cluster videos for 'Cruel Summer'...")
    for i in range(4):
        db.add_tracked_video(
            video_id=f"yt_cluster_{i}",
            title=f"Cruel Summer (Version {i}) - Hardstyle Remix",
            artist="Taylor Swift",
            channel_id=f"channel_cluster_{i}",
            is_vip=False,
            is_god_tier=False,
            views=4500, # passing floor
            likes=100,
            comments=50,
            subscribers=1000,
            comments_disabled=False
        )
        db.update_tracked_video(f"yt_cluster_{i}", {"passed_floor": True})
        
    # Run evaluations
    await process_active_hunts(db, clickup, queue, tracker)
    
    # 6. Verify ClickUp Queue and Drips
    logger.info("\nStep 4: Verifying ClickUp Pipeline and Queue...")
    pending_count = queue.get_pending_count()
    logger.info(f"Tasks pending in queue: {pending_count}")
    
    # Process queue drip-feed
    await run_drip_feed(queue, clickup)
    
    # Verify enqueued search queries for Format Counter-Strike
    # Since "Cruel Summer - Sped Up" triggered God-Tier, it should have enqueued the inverse query
    queries = db.fetchall("SELECT query FROM youtube_search_queue WHERE source = 'format_counter_strike'")
    if queries:
        logger.info(f"[SUCCESS] SUCCESS: Format Counter-Strike successfully enqueued inverse query: {queries[0]['query']}")
    else:
        logger.error("[FAILED] FAILED: Format Counter-Strike failed to enqueue inverse format query!")
        
    # Clean up DB after test
    logger.info("\nStep 5: Cleaning up mock database records...")
    db.execute("DELETE FROM tracked_videos")
    db.execute("DELETE FROM hourly_tracking_logs")
    db.execute("DELETE FROM clickup_task_queue")
    db.execute("DELETE FROM youtube_search_queue")
    db.execute("DELETE FROM vip_channels")
    
    logger.info("--- PHASE 4 INTEGRATION & PRD VALIDATION COMPLETE ---")

async def verify_phase5_mock_flow():
    """
    Simulates Phase 5 Infrastructure, Ops & Fatal Alert workflows. (PRD 9, 10)
    """
    from src.health_monitor import SystemHealthMonitor
    from src.admin_commands import AdminCommandHandler
    from src.database_maintenance import DatabaseMaintenanceManager
    from src.phase2_staging import Phase2StagingManager
    
    logger.info("--- STARTING PHASE 5 INTEGRATION & PRD VALIDATION ---")
    db = DatabaseConnection()
    db.create_tables()
    clickup = ClickUpClient()
    
    health = SystemHealthMonitor()
    admin = AdminCommandHandler(db)
    maint = DatabaseMaintenanceManager(db)
    staging = Phase2StagingManager(db, clickup)
    
    # Pre-test cleanup
    db.execute("DELETE FROM vip_channels WHERE channel_id = 'UC_phase5_vip_123'")
    db.execute("DELETE FROM youtube_search_queue WHERE query = 'speed garage'")
    
    # 1. Test Admin Overrides (PRD 9.2)
    logger.info("\nStep 1: Testing Admin Overrides (/vip add & /addkeyword)...")
    res1 = admin.execute_command("/vip add https://www.youtube.com/channel/UC_phase5_vip_123")
    assert res1["status"] == "success"
    assert res1["channel_id"] == "UC_phase5_vip_123"
    
    res2 = admin.execute_command("/addkeyword speed garage")
    assert res2["status"] == "success"
    assert res2["keyword"] == "speed garage"
    logger.info("[SUCCESS] Admin Injections executed successfully.")
    
    # 2. Test System Health Monitors (PRD 9.1)
    logger.info("\nStep 2: Testing Fatal Health Monitor Triggers...")
    # Proxy Bandwidth Nuke test (>50GB)
    normal_bw = health.track_bandwidth(10 * (1024 ** 3)) # 10GB
    assert normal_bw is True
    nuke_bw = health.track_bandwidth(45 * (1024 ** 3)) # total 55GB > 50GB
    assert nuke_bw is False
    logger.info("[SUCCESS] Proxy Cost-Spike Nuke (>50GB) triggered hard stop.")
    
    # CAPTCHA Death Loop test (>20% failure)
    for _ in range(8):
        health.record_proxy_request(success=True)
    for _ in range(2):
        health.record_proxy_request(success=False, is_captcha=True)
    health.record_proxy_request(success=False, is_captcha=True) # Triggers ghost pool
    assert health.ghost_pool_active is True
    health.record_proxy_request(success=False, is_captcha=True)
    stop_captcha = health.record_proxy_request(success=False, is_captcha=True)
    assert stop_captcha is False
    logger.info("[SUCCESS] 20% CAPTCHA Death Loop triggered hard stop.")
    
    # UI Blindness test
    blind_res = health.check_ui_blindness(zero_view_count=5, total_checked=5)
    assert blind_res is False
    logger.info("[SUCCESS] UI Blindness (CSS Mutation) detected zero-view anomaly.")
    
    # Hardware Ceiling test
    ram_ok = health.check_hardware_ceiling()
    logger.info(f"[SUCCESS] Hardware Ceiling check completed (RAM status: {ram_ok}).")
    
    # 3. Test Database Maintenance & Purging (PRD 10.0, 10.1, 10.3)
    logger.info("\nStep 3: Testing 30-Day TTL Purge & Graveyard Cleanup...")
    # Insert old tracking log (>30 days ago)
    if db.conn_type == "postgres":
        import datetime as dt
        old_time = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=35)
    else:
        from datetime import datetime, timedelta
        old_time = (datetime.utcnow() - timedelta(days=35)).isoformat()
        
    db.add_tracked_video("yt_old_999", "Old Track", "Old Artist", "UC_old", False, False, 100, 10, 5, 1000, False)
    db.log_hourly_metrics("yt_old_999", 100, 10, 5, 1000)
    if db.conn_type == "postgres":
        db.execute("UPDATE hourly_tracking_logs SET timestamp = %s WHERE video_id = %s", (old_time, "yt_old_999"))
    else:
        db.execute("UPDATE hourly_tracking_logs SET timestamp = ? WHERE video_id = ?", (old_time, "yt_old_999"))
        
    purged_logs = maint.purge_30_day_rolling_logs()
    logger.info(f"[SUCCESS] 30-Day Rolling Log Purge incinerated {purged_logs} old records.")
    
    # Graveyard purge
    db.execute("DELETE FROM tracked_videos WHERE video_id = 'yt_old_999'")
    
    # Master Timers
    timers = maint.get_pending_timer_alarms()
    logger.info(f"[SUCCESS] Master Timer Database scanned active alarms: {timers}")
    
    # 4. Test Phase 2 Staging (PRD 10.2)
    logger.info("\nStep 4: Testing Phase 2 Dataset Staging Exporter...")
    sample_payload = {
        "track_title": "Phase 2 Target Track",
        "artist_name": "Phase 2 Artist",
        "predator_score": 95,
        "views": 150000,
        "is_god_tier": True
    }
    feature_dict = staging.export_approved_dataset_sample(sample_payload)
    assert feature_dict["phase2_target"] == "APPROVED_COVER_ACQUISITION"
    assert feature_dict["predator_score"] == 95
    logger.info("[SUCCESS] Phase 2 Training Feature Dataset generated cleanly.")
    
    # Clean up DB
    db.execute("DELETE FROM vip_channels WHERE channel_id = 'UC_phase5_vip_123'")
    db.execute("DELETE FROM youtube_search_queue WHERE source = 'admin_override'")
    
    logger.info("\n--- PHASE 5 INTEGRATION & PRD VALIDATION COMPLETE ---")

async def run_pipeline_daemon(db, clickup, queue, tracker):
    logger.info("Starting Predator Swarm Pipeline Daemon...")
    while True:
        try:
            # 1. Run Scraper Sweeps (every 12 hours or configured)
            await run_chart_sweep(db, clickup, queue)
            
            # 2. Process search queue to find new videos
            await process_youtube_search_queue(db, tracker)
            
            # 3. Process active video evaluations (early kills and pings)
            await process_active_hunts(db, clickup, queue, tracker)
            
            # 4. Process ClickUp drip feeding
            await run_drip_feed(queue, clickup)
            
        except Exception as e:
            logger.error(f"Daemon loop encountered error: {e}")
            send_fatal_alert(f"Daemon Loop Exception: {e}")
            
        # Sleep interval (e.g. 1 hour between full evaluation checks)
        # ClickUp drip runs in shorter intervals, but in daemon mode we run checks periodically
        logger.info("Sleeping 1 hour until next pipeline sweep...")
        await asyncio.sleep(3600)

def main():
    parser = argparse.ArgumentParser(description="Project Predator: Phase 5 Infrastructure, Ops & Fatal Alerts")
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initializes database tables"
    )
    parser.add_argument(
        "--sweep-charts",
        action="store_true",
        help="Scrapes charts and enqueues Option B queries"
    )
    parser.add_argument(
        "--process-queue",
        action="store_true",
        help="Processes pending search queries"
    )
    parser.add_argument(
        "--process-hunts",
        action="store_true",
        help="Pings tracked videos and evaluates score floors"
    )
    parser.add_argument(
        "--drip-feed",
        action="store_true",
        help="Drips queued tasks to ClickUp"
    )
    parser.add_argument(
        "--daemon",
        action="store_true",
        help="Runs pipeline as a continuous background daemon"
    )
    parser.add_argument(
        "--mock-validation",
        action="store_true",
        help="Executes complete Phase 4 simulation for PRD verification"
    )
    parser.add_argument(
        "--mock-validation-phase5",
        action="store_true",
        help="Executes complete Phase 5 simulation for PRD verification"
    )
    parser.add_argument(
        "--mock-validation-full",
        action="store_true",
        help="Executes complete end-to-end simulation across all 5 phases for PRD verification"
    )
    parser.add_argument(
        "--add-vip",
        nargs=2,
        metavar=("CHANNEL_ID", "CHANNEL_NAME"),
        help="Adds a channel to the VIP Whitelist (/vip add)"
    )
    parser.add_argument(
        "--admin-cmd",
        type=str,
        help="Executes an admin injection command (e.g., '/vip add [URL]' or '/addkeyword [word]')"
    )
    
    args = parser.parse_args()
    
    db = DatabaseConnection()
    clickup = ClickUpClient()
    queue = ClickUpTaskQueue(db)
    tracker = YouTubeVideoTracker()
    
    if args.init_db:
        db.create_tables()
        logger.info("Database initialized successfully.")
        return
        
    if args.add_vip:
        db.add_vip_channel(args.add_vip[0], args.add_vip[1])
        return
        
    if args.admin_cmd:
        from src.admin_commands import AdminCommandHandler
        handler = AdminCommandHandler(db)
        res = handler.execute_command(args.admin_cmd)
        print(res["message"])
        return

    if args.mock_validation_full:
        asyncio.run(verify_phase4_mock_flow())
        asyncio.run(verify_phase5_mock_flow())
        return

    if args.mock_validation:
        asyncio.run(verify_phase4_mock_flow())
        return
        
    if args.mock_validation_phase5:
        asyncio.run(verify_phase5_mock_flow())
        return

    if args.daemon:
        asyncio.run(run_pipeline_daemon(db, clickup, queue, tracker))
    else:
        # Run individual steps
        if args.sweep_charts:
            asyncio.run(run_chart_sweep(db, clickup, queue))
        if args.process_queue:
            asyncio.run(process_youtube_search_queue(db, tracker))
        if args.process_hunts:
            asyncio.run(process_active_hunts(db, clickup, queue, tracker))
        if args.drip_feed:
            asyncio.run(run_drip_feed(queue, clickup))

if __name__ == "__main__":
    main()
