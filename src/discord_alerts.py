import logging
import requests
import json
import time
import os
from src.config import (
    DB_HOST, DB_PORT # Load anything basic or custom webhook variables
)

logger = logging.getLogger(__name__)

# Webhook URLs loaded from environment variables
DISCORD_LOGS_WEBHOOK = os.getenv("DISCORD_LOGS_WEBHOOK_URL")
DISCORD_FATAL_WEBHOOK = os.getenv("DISCORD_FATAL_WEBHOOK_URL")

# Keep track of RAM history in memory for the 2-hour rule
# Stores timestamps of when RAM exceeded 90%
ram_exceeded_timestamps = []

def post_to_webhook(url: str, content: str) -> bool:
    """
    Posts raw text content to a Discord webhook URL (no embeds, no visual bloat - PRD 9.3).
    """
    if not url or "mock" in url or "your_discord" in url:
        logger.info(f"[Mock Discord Alert] URL: {url} | Message: {content}")
        return True
        
    payload = {
        "content": content
    }
    
    try:
        response = requests.post(
            url, 
            data=json.dumps(payload),
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        if response.status_code in [200, 204]:
            return True
        else:
            logger.error(f"Failed to post to Discord webhook: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error posting to Discord webhook: {e}")
        return False

def send_routine_log(message: str):
    """
    Sends routine notifications to #swarm-logs (PRD 9.0).
    """
    formatted_msg = f"[Routine Log - {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}]: {message}"
    post_to_webhook(DISCORD_LOGS_WEBHOOK, formatted_msg)

def send_fatal_alert(message: str):
    """
    Sends catastrophic failure notifications to #swarm-fatal (PRD 9.0).
    """
    formatted_msg = f"[CRITICAL SWARM FATAL ALERT - {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}]\n{message}"
    post_to_webhook(DISCORD_FATAL_WEBHOOK, formatted_msg)

def process_failsafe_checks(proxy_bandwidth_gb: float, 
                            captcha_failures_detected: bool,
                            consecutive_zero_views_count: int, 
                            ram_usage_percent: float) -> tuple:
    """
    Monitors all fatal alert conditions and executes hard stops / alerts (PRD 9.1).
    Returns (should_shutdown, alert_triggered)
    """
    global ram_exceeded_timestamps
    
    # 1. Proxy Cost-Spike Nuke (>50GB proxy bandwidth within 24h)
    if proxy_bandwidth_gb > 50.0:
        alert_msg = f"PROXY COST-SPIKE NUKE DETECTED. Swarm consumed {proxy_bandwidth_gb}GB proxy bandwidth in 24 hours. Shutting down operations immediately."
        send_fatal_alert(alert_msg)
        return True, "proxy_bandwidth"
        
    # 2. 20% CAPTCHA Death Loop
    if captcha_failures_detected:
        alert_msg = "GOOGLE ALGORITHM SHIFT. EVASION TACTICS COMPROMISED. REWRITE BROWSER FINGERPRINTS."
        send_fatal_alert(alert_msg)
        return True, "captcha_loop"
        
    # 3. UI Blindness (CSS Mutation) - 5+ consecutive tracked videos return 0 views
    if consecutive_zero_views_count >= 5:
        alert_msg = f"UI BLINDNESS DETECTED: YouTube returned '0 views' for {consecutive_zero_views_count} consecutive videos. Pausing operations immediately to prevent DB corruption."
        send_fatal_alert(alert_msg)
        return True, "css_mutation"
        
    # 4. Hardware Ceiling (RAM > 90% for 2+ consecutive hours)
    now = time.time()
    if ram_usage_percent > 90.0:
        if not ram_exceeded_timestamps:
            ram_exceeded_timestamps.append(now)
        else:
            # Check elapsed time since RAM first exceeded 90%
            elapsed_hours = (now - ram_exceeded_timestamps[0]) / 3600.0
            if elapsed_hours >= 2.0:
                alert_msg = f"HARDWARE CEILING EXCEEDED: Server RAM has been at {ram_usage_percent:.1%}% for {elapsed_hours:.1f} consecutive hours. Alerting team to split load."
                send_fatal_alert(alert_msg)
                # We alert but don't strictly shut down the script automatically unless it crashes, 
                # but we trigger the alert.
                return False, "ram_ceiling"
    else:
        # Reset RAM exceeded tracking
        ram_exceeded_timestamps = []
        
    return False, None
