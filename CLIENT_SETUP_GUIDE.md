# 📘 PROJECT PREDATOR: CLIENT INSTALLATION & SETUP GUIDE

**CONFIDENTIAL A&R INFRASTRUCTURE – PRODUCTION DEPLOYMENT MANUAL**

This document provides a step-by-step guide for setting up and hosting **Project Predator** on your server.

---

## 🔑 1. Required API Keys, Webhooks & Credentials

Before launching the system, prepare the following API keys and credentials to configure the environment:

### A. ClickUp Workspace Configuration
1. **`CLICKUP_API_KEY`**: Your ClickUp API Personal Token.  
   *(Obtain from: ClickUp Settings $\rightarrow$ Apps $\rightarrow$ Personal API Token)*
2. **`CLICKUP_LIST_ID`**: The List ID for the primary incoming/unassigned Predator queue.  
   *(Found in the ClickUp URL when viewing the list: `app.clickup.com/v/l/li/<LIST_ID>`)*
3. **`CLICKUP_LIVE_PROJECTS_LIST_ID`**: List ID for active covers in production (used by the Duplicate Kill-Switch).
4. **`CLICKUP_ARCHIVE_LIST_ID`**: List ID for archived/released covers (used by the Duplicate Kill-Switch).
5. **`CLICKUP_USER_ID_AYDEN`**: ClickUp User ID for tagging A&R members in comments (`81352468`).

### B. Discord Webhook Channels (Two-Channel Command Center)
1. **`DISCORD_LOGS_WEBHOOK_URL`**: Webhook URL for `#swarm-logs` (receives routine updates, queue pushes, and sweep notifications).
2. **`DISCORD_FATAL_WEBHOOK_URL`**: Webhook URL for `#swarm-fatal` (receives critical alerts like proxy cost nukes, 20% CAPTCHA shifts, or hardware thresholds).  
   *(Obtain in Discord: Channel Settings $\rightarrow$ Integrations $\rightarrow$ Webhooks $\rightarrow$ New Webhook)*

### C. Database Connection (PostgreSQL)
1. **`DB_HOST`**: PostgreSQL server hostname or IP (e.g., `localhost` or Supabase host).
2. **`DB_PORT`**: Database port (default: `5432`).
3. **`DB_NAME`**: Database name (e.g., `predator_db`).
4. **`DB_USER`**: Database username.
5. **`DB_PASSWORD`**: Database password.

### D. Optional Performance Services
1. **`REDIS_URL`**: Redis queue connection URL (e.g., `redis://localhost:6379/0`).  
   *(Note: If Redis is not installed, the system automatically falls back to PostgreSQL/SQLite queuing seamlessly).*
2. **`VIDIQ_API_KEY`**: Enterprise API Key for vidIQ velocity data.

---

## 🖥️ 2. System Requirements

### Hardware Recommendations (Bare-Metal / VPS)
- **OS**: Linux Ubuntu 22.04 LTS (recommended), Debian, or Windows Server.
- **CPU**: Minimum 4 Cores (8+ Cores recommended for high-volume sweeps).
- **RAM**: Minimum 8GB (16GB+ recommended for headless browser contexts).
- **Storage**: 20GB+ SSD storage.

---

## 🚀 3. Step-by-Step Installation Guide (Standard Python)

Follow these steps to deploy directly on your server without Docker.

### Step 1: Copy Codebase to Server
Upload or extract the `PREDATOR_PRODUCTION` folder to your server directory (e.g., `/opt/predator`).

```bash
cd /opt/predator
```

### Step 2: Setup Python Virtual Environment & Dependencies
Ensure Python 3.11+ is installed, then create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
```

Install the Python dependencies:
```bash
pip install -r requirements.txt
```

Install Playwright Chromium browser binaries and system libraries:
```bash
python -m playwright install chromium
python -m playwright install-deps chromium
```

### Step 3: Configure Environment Variables
Copy `.env.example` to create `.env`:

```bash
cp .env.example .env
```

Edit `.env` using your text editor (e.g., `nano .env`) and insert your credentials:

```env
# ClickUp API Settings
CLICKUP_API_KEY=pk_your_actual_api_token
CLICKUP_LIST_ID=123456789
CLICKUP_LIVE_PROJECTS_LIST_ID=987654321
CLICKUP_ARCHIVE_LIST_ID=555444333
CLICKUP_USER_ID_AYDEN=81352468

# Discord Webhooks
DISCORD_LOGS_WEBHOOK_URL=https://discord.com/api/webhooks/YOUR_LOGS_WEBHOOK
DISCORD_FATAL_WEBHOOK_URL=https://discord.com/api/webhooks/YOUR_FATAL_WEBHOOK

# Database Credentials
DB_HOST=localhost
DB_PORT=5432
DB_NAME=predator_db
DB_USER=postgres
DB_PASSWORD=your_secure_password

# Redis Queue (Optional)
REDIS_URL=redis://localhost:6379/0
```

### Step 4: Initialize Database Tables
Run the table initialization command:

```bash
python -m src.main --init-db
```

### Step 5: Test & Validate Installation
Run the built-in system verification suite to confirm all components, scrapers, and alerts are working cleanly:

```bash
python -m src.main --mock-validation-full
```

If you see `--- PHASE 5 INTEGRATION & PRD VALIDATION COMPLETE ---`, your system is 100% operational!

### Step 6: Run as a Background Daemon (Linux Systemd)
To ensure the Swarm runs continuously 24/7/365 and automatically restarts on system reboot, create a Systemd service:

Create `/etc/systemd/system/predator.service`:
```ini
[Unit]
Description=Project Predator Swarm Daemon
After=network.target postgresql.service

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/opt/predator
ExecStart=/opt/predator/.venv/bin/python -m src.main --daemon
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable predator
sudo systemctl start predator
```

Check status and logs:
```bash
sudo systemctl status predator
journalctl -u predator -f
```

---

## 🐳 4. Alternative Setup Option: Docker Compose (Optional)

If your team prefers containerized deployments, you can use Docker:

1. Edit `.env` with your API keys.
2. Initialize database:
   ```bash
   docker-compose run --rm predator_swarm python -m src.main --init-db
   ```
3. Start all services in the background:
   ```bash
   docker-compose up -d
   ```

---

## 🛠️ 5. Admin Commands & Dynamic Overrides (PRD 9.2)

Admins can inject VIP channels or new search keywords into the live running system at any time without restarting the daemon:

### Add a VIP Channel (Bypasses view floors):
```bash
python -m src.main --admin-cmd "/vip add https://www.youtube.com/channel/UC_channel_id"
```

### Inject a New Keyword into Live Search Sweeps:
```bash
python -m src.main --admin-cmd "/addkeyword hardstyle sped up"
```

---

## 📞 Support & Troubleshooting

- **Check System Health**: Run `pytest tests/test_full_suite.py -v` to verify unit test status.
- **Discord Fatal Alerts**: Check your `#swarm-fatal` channel for hardware, proxy, or CAPTCHA alerts.
