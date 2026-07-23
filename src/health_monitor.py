import os
import sys
import time
import logging
import datetime
import psutil
from src.discord_alerts import send_fatal_alert, send_routine_log

logger = logging.getLogger("PredatorHealthMonitor")

class SystemHealthMonitor:
    def __init__(self):
        self.daily_bandwidth_bytes = 0.0
        self.bandwidth_window_start = time.time()
        
        self.total_proxy_requests = 0
        self.captcha_failure_count = 0
        
        self.ghost_pool_active = False
        self.ghost_pool_captchas = 0
        
        self.consecutive_high_ram_cycles = 0 # Track cycles over 90% RAM
        self.last_ram_warning_time = 0
        
    def track_bandwidth(self, bytes_used: float) -> bool:
        """
        Tracks Decodo proxy bandwidth consumption.
        Nukes operations if bandwidth > 50GB within 24 hours. (PRD 9.1)
        """
        now = time.time()
        # Reset 24-hour window
        if now - self.bandwidth_window_start > 86400:
            self.daily_bandwidth_bytes = 0.0
            self.bandwidth_window_start = now
            
        self.daily_bandwidth_bytes += bytes_used
        gb_used = self.daily_bandwidth_bytes / (1024 ** 3)
        
        if gb_used > 50.0:
            msg = f"PROXY COST-SPIKE NUKE TRIGGERED: Server consumed {gb_used:.2f}GB proxy bandwidth in 24h (>50GB limit). Violent hard stop executed."
            logger.critical(msg)
            send_fatal_alert(msg)
            return False # Trigger hard shutdown
        return True

    def record_proxy_request(self, success: bool, is_captcha: bool = False):
        """
        Tracks proxy pool failure rates. (PRD 1.2 / 9.1)
        If failure/CAPTCHA rate > 20%, drops down to Ghost Pool.
        If Ghost Pool also hits CAPTCHAs, executes hard stop.
        """
        self.total_proxy_requests += 1
        if not success or is_captcha:
            self.captcha_failure_count += 1
            if self.ghost_pool_active:
                self.ghost_pool_captchas += 1
                
        # Calculate failure rate after minimum 10 requests
        if self.total_proxy_requests >= 10:
            failure_rate = (self.captcha_failure_count / self.total_proxy_requests) * 100.0
            
            if failure_rate >= 20.0 and not self.ghost_pool_active:
                self.ghost_pool_active = True
                send_routine_log("Code Red: 20% proxy failure threshold hit. Scaling down to 10-agent Ghost Pool with 3x delays.")
                
            if self.ghost_pool_active and self.ghost_pool_captchas >= 3:
                msg = "GOOGLE ALGORITHM SHIFT. EVASION TACTICS COMPROMISED. REWRITE BROWSER FINGERPRINTS."
                logger.critical(msg)
                send_fatal_alert(f"20% CAPTCHA DEATH LOOP: {msg}")
                return False # Hard stop
        return True

    def check_ui_blindness(self, zero_view_count: int, total_checked: int) -> bool:
        """
        Detects YouTube CSS/HTML tag mutation where view counts read 0 across the board. (PRD 9.1)
        """
        if total_checked >= 5 and zero_view_count == total_checked:
            msg = f"UI BLINDNESS DETECTED (CSS Mutation): {zero_view_count}/{total_checked} video sweeps returned 0 views. Pausing all operations to prevent DB corruption."
            logger.critical(msg)
            send_fatal_alert(msg)
            return False # Pause operations
        return True

    def check_hardware_ceiling(self) -> bool:
        """
        Monitors RAM usage. If >90% for 2+ consecutive checks/hours, fires #swarm-fatal alert. (PRD 9.1)
        """
        ram_percent = psutil.virtual_memory().percent
        if ram_percent >= 90.0:
            self.consecutive_high_ram_cycles += 1
            if self.consecutive_high_ram_cycles >= 2:
                now = time.time()
                # Alert at most once per 30 minutes to avoid spam
                if now - self.last_ram_warning_time > 1800:
                    msg = f"HARDWARE CEILING WARNING: Server RAM at {ram_percent:.1f}% for 2+ consecutive cycles. Rent secondary bare-metal server to split load."
                    logger.warning(msg)
                    send_fatal_alert(msg)
                    self.last_ram_warning_time = now
                return False # High RAM threshold warning triggered
        else:
            self.consecutive_high_ram_cycles = 0
        return True
