import re
import logging
from src.database import DatabaseConnection
from src.discord_alerts import send_routine_log

logger = logging.getLogger("AdminCommands")

class AdminCommandHandler:
    def __init__(self, db: DatabaseConnection):
        self.db = db

    def execute_command(self, command_text: str) -> dict:
        """
        Parses and executes administrative override commands. (PRD 9.2)
        Supported:
          - /vip add [Channel_URL or Channel_ID]
          - /addkeyword [word]
        """
        cmd_clean = command_text.strip()
        
        # 1. VIP Whitelist Injection (/vip add [Channel_URL])
        if cmd_clean.startswith("/vip add"):
            parts = cmd_clean.split(maxsplit=2)
            if len(parts) < 3:
                return {"status": "error", "message": "Usage: /vip add [Channel_URL or Channel_ID]"}
            
            raw_input = parts[2].strip()
            # Extract channel ID if a full URL was provided
            channel_id = self._extract_channel_id(raw_input)
            channel_name = f"VIP Channel ({channel_id})"
            
            added = self.db.add_vip_channel(channel_id, channel_name)
            if added:
                msg = f"VIP INJECTION: Added {channel_id} to VIP Whitelist. Bypassing velocity floor for future uploads."
                logger.info(msg)
                send_routine_log(msg)
                return {"status": "success", "channel_id": channel_id, "message": msg}
            else:
                return {"status": "info", "message": f"Channel {channel_id} is already in the VIP Whitelist."}

        # 2. Dictionary Keyword Injection (/addkeyword [word])
        elif cmd_clean.startswith("/addkeyword"):
            parts = cmd_clean.split(maxsplit=1)
            if len(parts) < 2:
                return {"status": "error", "message": "Usage: /addkeyword [word]"}
            
            keyword = parts[1].strip()
            # Enqueue high priority keyword search into YouTube queue without restarting sweeps
            inserted = self.db.enqueue_youtube_search(keyword, priority=10, source="admin_override")
            if inserted:
                msg = f"DICTIONARY INJECTION: Injected keyword '{keyword}' into live search queue at Priority 10."
                logger.info(msg)
                send_routine_log(msg)
                return {"status": "success", "keyword": keyword, "message": msg}
            else:
                return {"status": "info", "message": f"Keyword '{keyword}' already exists in search queue."}

        else:
            return {"status": "error", "message": f"Unknown admin command: '{command_text}'"}

    def _extract_channel_id(self, input_str: str) -> str:
        """
        Extracts channel ID from YouTube URLs like https://www.youtube.com/channel/UC... or returns raw ID.
        """
        if "/channel/" in input_str:
            match = re.search(r"/channel/([a-zA-Z0-9_-]+)", input_str)
            if match:
                return match.group(1)
        elif "/c/" in input_str or "/@" in input_str:
            match = re.search(r"/(?:c|@)/([a-zA-Z0-9_-]+)", input_str)
            if match:
                return match.group(1)
        return input_str
