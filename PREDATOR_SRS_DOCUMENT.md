# Software Requirements Specification (SRS)
## Project Predator: Autonomous Algorithmic Trend Hunting Machine
**Document Version:** 1.0 (Production Release)  
**Prepared by:** NeoDev Studio  
**Date:** 23 July 2026  

---

## 1. Document Control & Revision History

| Version | Date | Author | Description / Changes |
| :--- | :--- | :--- | :--- |
| **1.0** | 23 Jul 2026 | NeoDev Studio | Initial Complete Software Requirements Specification for Production Deployment |

---

## 2. Table of Contents
- 1. Document Control & Revision History
- 2. Table of Contents
- 3. Introduction
  - 3.1 Purpose
  - 3.2 Scope
  - 3.3 Definitions & Acronyms
  - 3.4 References
- 4. Overall Description
  - 4.1 Product Perspective
  - 4.2 Product Functions
  - 4.3 User Classes & Characteristics
  - 4.4 Operating Environment
  - 4.5 Design Constraints
  - 4.6 Assumptions & Dependencies
- 5. Functional Requirements
  - 5.1 FR-1.0: Cross-Platform Scraper Engine
  - 5.2 FR-2.0: Format Formatting & Blacklist/Whitelist Locks
  - 5.3 FR-3.0: 12-Hour Kinetic Velocity Floor & Early Kill
  - 5.4 FR-4.0: 0-100 Predator Score & Engagement Engine
  - 5.5 FR-5.0: Title Clustering (Replication Proof) Engine
  - 5.6 FR-6.0: Format Counter-Strike (Inverse Virality) Engine
  - 5.7 FR-7.0: High-Speed Redis Queue & Failover
  - 5.8 FR-8.0: ClickUp API Payload Routing & Line Jump
  - 5.9 FR-9.0: Health Monitoring & Fatal Alert System
  - 5.10 FR-10.0: Admin Injections & Command Listener
- 6. Non-Functional Requirements
  - 6.1 Performance Requirements
  - 6.2 Security Requirements
  - 6.3 Reliability & Availability Requirements
  - 6.4 Scalability Requirements
  - 6.5 Maintainability & Zero-Bloat Requirements
- 7. External Interface Requirements
  - 7.1 User Interface (CLI & Discord Commands)
  - 7.2 API Interfaces
  - 7.3 Database Interfaces
- 8. Database Architecture & Schema Design
- 9. System Use Cases
- 10. User Stories
- 11. Acceptance Criteria
- 12. Risk Management & Mitigation Matrix
- 13. Future Enhancements (Phase 2 Readiness)
- 14. Appendix & Glossary

---

## 3. Introduction

### 3.1 Purpose
This Software Requirements Specification (SRS) document defines the complete functional, non-functional, and architectural requirements for **Project Predator**, an autonomous, mathematically driven music trend-hunting system developed by **NeoDev Studio**. 

The objective of Project Predator is to eliminate manual human scouting by continuously ingesting real-world platform data, analyzing view velocity curves, scoring cultural hype, and automatically pushing verified underground viral tracks to the A&R team's ClickUp workspace.

### 3.2 Scope
Project Predator encompasses:
1. **Multi-Platform Scraping**: Automated chart ingestion from Spotify (Viral 50, Local Pulse), Shazam (Global & City Top 200), Beatport Top 100, Apple Music Trending, and YouTube Trending Music.
2. **YouTube Video Tracking**: 12-hour velocity tracking of individual video metrics (views, likes, comments count, subscriber count, newest comments).
3. **Master Dictionary & Format Locking**: Enforcement of 6-minute maximum runtimes, Desktop Shorts filters, format blacklists, and micro-genre whitelists.
4. **Predator Scoring Engine**: 0-100 scoring based on velocity delta, Hype Comment density matching, growth parabolic curve indexing (exponential vs linear), keyword collisions, and God-Tier overrides.
5. **Trend Logic**: 48-hour Title Clustering across 5+ distinct underground channels and Format Counter-Strikes (silent high-priority inverse format hunts).
6. **Queue & Ingestion Pipeline**: Redis drip-feed queue (1 task every 2-5 seconds) with database failover, Google Trends custom column URLs, ClickUp duplicate kill-switch, and native `@Ayden` assignee comment mentions.
7. **System Health & Fatal Alerts**: Health monitoring for proxy cost spikes (>50GB/24h), 20% CAPTCHA death loops, UI blindness (CSS mutations), and 90% hardware RAM ceilings.
8. **Ops & Maintenance**: Dynamic `/vip add` and `/addkeyword` admin overrides, 30-day rolling log TTL purges, and zero-bloat graveyard cleanups.

### 3.3 Definitions & Acronyms
| Term / Acronym | Meaning |
| :--- | :--- |
| **VPH** | Views Per Hour (velocity metric). |
| **Predator Score** | 0-100 mathematical score representing track virality and engagement quality. |
| **Hype Comment Density** | Percentage of newest comments matching conversion strings ("Spotify", "drop this") or cultural slang ("aura", "rizz"). |
| **Title Clustering** | Algorithmic detection of 5+ distinct channels uploading variations of the same base track within 48 hours. |
| **Format Counter-Strike** | Automated secondary search triggered for inverse formats (e.g. *Sped Up* triggers *Slowed + Reverb*). |
| **Line Jump** | Immediate ClickUp task creation bypassing standard queues for God-Tier/VIP uploads. |
| **Ghost Pool** | Scaled-down pool of 10 proxy agents operating with 3x human delays during Code Red CAPTCHA events. |
| **Graveyard Purge** | Immediate hard drop of non-passing videos from database storage to ensure zero bloat. |

### 3.4 References
- Project Predator Master Specification Document (2026 Deployment)
- ClickUp API v2 Developer Reference
- vidIQ Enterprise API Guide
- PostgreSQL & TimescaleDB Performance Manual
- Discord Webhook API Documentation

---

## 4. Overall Description

### 4.1 Product Perspective
Project Predator operates as an autonomous, backend data hose sitting between public music streaming platforms (YouTube, Spotify, Shazam, SoundCloud, Beatport, Apple Music), a central PostgreSQL/TimescaleDB data layer, a Redis task queue, and external CRM/Communication interfaces (ClickUp & Discord).

```
[Streaming Platforms] ──> [Playwright / Scraper Swarm] ──> [PostgreSQL / Redis] ──> [ClickUp & Discord Webhooks]
```

### 4.2 Product Functions
- **Autonomous Multi-Platform Sweep**: Ingests mainstream viral seeds every 12 hours.
- **Option B YouTube Cross-Breeding**: Injects viral titles into micro-genre search arrays.
- **12-Hour Tracking Lifecycle**: Logs Hour 1 metrics, enters blind mode, sweeps Hour 6 (Early Kill), and evaluates Hour 12.
- **Predator Scoring Engine**: Computes scores (0-100) using velocity, engagement, and metadata multipliers.
- **ClickUp Drip Pipeline**: Drips tasks every 2-5 seconds, setting custom fields and tagging A&R members.
- **Health Monitoring & Code Red**: Violently shuts down on 50GB proxy bandwidth spikes or CAPTCHA loops; alerts `#swarm-fatal`.
- **Admin Command Listener**: Supports dynamic CLI / Discord commands (`/vip add` and `/addkeyword`).

### 4.3 User Classes & Characteristics
1. **System Administrator (NeoDev Studio / Infrastructure Lead)**: Configures environment, monitors system health, inspects `#swarm-fatal` alerts, and manages server hardware.
2. **A&R Scouting Team (Ayden & Scouters)**: Consumes output tasks exclusively inside ClickUp; uses `/vip add` and `/addkeyword` commands to direct the Swarm.

### 4.4 Operating Environment
- **Operating System**: Linux Ubuntu 22.04 LTS (bare-metal bare server or Docker container).
- **Runtime Environment**: Python 3.11+.
- **Database Engine**: PostgreSQL 14+ (or SQLite for lightweight local testing).
- **Queue Engine**: Redis Server 7+ (with automatic DB queue fallback).
- **Headless Browser**: Playwright Chromium.

### 4.5 Design Constraints
- **C-1 (6-Minute Maximum Rule)**: Videos exceeding 6:00 total runtime must be immediately killed.
- **C-2 (Disabled Comments Multiplier)**: Videos with disabled comments require 12,000 views in 12 hours instead of 4,000.
- **C-3 (ClickUp API Rate Limit)**: Tasks must be drip-fed every 2.0 to 5.0 seconds to maintain safety margins under 1,000 requests/minute.
- **C-4 (Text-Only Alerts)**: Discord payloads must contain raw text and URLs only; no embedded thumbnail images or visual bloat.

### 4.6 Assumptions & Dependencies
- YouTube and streaming platforms remain accessible via Playwright Chromium headless instances.
- PostgreSQL database and ClickUp API endpoints remain accessible via network interface.

---

## 5. Functional Requirements

### 5.1 FR-1.0: Cross-Platform Scraper Engine
- **FR-1.1**: The system shall scrape the Top 50 tracks from Spotify Global Viral 50 and Spotify Local Pulse City Charts every 12 hours.
- **FR-1.2**: The system shall scrape the Top 200 tracks from Shazam Global Discovery and Shazam Regional/City Discovery charts every 12 hours.
- **FR-1.3**: The system shall scrape the Top 100 tracks from Beatport Global Top 100 and trending search queries from Apple Music.
- **FR-1.4**: The system shall scrape YouTube Trending Music titles and forcefully cross-breed them with the Master Dictionary (Option B Injection).

### 5.2 FR-2.0: Format Formatting & Blacklist/Whitelist Locks
- **FR-2.1**: The system shall analyze video runtime metadata and kill any video exceeding 6 minutes and 0 seconds.
- **FR-2.2**: The system shall execute background JavaScript checks to detect 9:16 vertical aspect ratios and kill vertical Desktop Shorts.
- **FR-2.3**: The system shall check titles and descriptions against the Absolute Blacklist array (`Tutorial`, `How To`, `FL Studio`, `Ableton`, `Vlog`, `Podcast`, `Reaction`, `Review`, `Karaoke`, `Official Music Video`, `1 Hour Loop`).
- **FR-2.4**: The system shall normalize aesthetic fonts and foreign Unicode characters into clean text before dictionary checking.

### 5.3 FR-3.0: 12-Hour Kinetic Velocity Floor & Early Kill
- **FR-3.1**: The system shall track videos for a strict 12-hour lifecycle from discovery.
- **FR-3.2**: A video must hit 4,000 views within 12 hours to pass the baseline (allowing a 5% leniency of 3,800 views).
- **FR-3.3**: At Hour 6, if a standard video views count is less than 10% of linear projection ($<200$ views), the system shall execute an Early Kill and wipe it from memory.
- **FR-3.4**: If comments are disabled, the system shall multiply the required view floor by 3x (12,000 views in 12 hours).

### 5.4 FR-4.0: 0-100 Predator Score & Engagement Engine
- **FR-4.1**: The system shall calculate a 0-100 Predator Score for every tracked video based on view velocity delta, growth curve, and engagement ratios.
- **FR-4.2**: The system shall scan the 10 newest comments for conversion strings (`Spotify`, `Apple Music`, `release this`, `drop this`, `need this ID`) and cultural slang (`aura`, `rizz`, `bop`, `canon event`, `serve`, `slay`, `pop off`, `based`).
- **FR-4.3**: High hype comment density shall inject a `+10` or `+20` point score boost.
- **FR-4.4**: Parabolic growth curves with accelerating velocity ratios $>1.2$ shall be classified as `exponential` and prioritized over `linear` curves.
- **FR-4.5**: If a video contains 2+ Master Dictionary keywords, the system shall apply a `+15` point Collision Multiplier boost.
- **FR-4.6**: The system shall trigger a God-Tier Code Red override if views $\ge 100,000$, comment-to-view ratio $> 20\%$, or if Likes/Comments indicate a YouTube view counter freeze.

### 5.5 FR-5.0: Title Clustering (Replication Proof) Engine
- **FR-5.1**: The system shall monitor tracked videos for base song title matches across 5+ distinct channel IDs within a rolling 48-hour window.
- **FR-5.2**: The system shall validate a Title Cluster only if the constituent videos are actively passing velocity floors, applying a `+15` point score boost.

### 5.6 FR-6.0: Format Counter-Strike (Inverse Virality) Engine
- **FR-6.1**: When a God-Tier track with a format modifier (e.g. *Sped Up*) passes floor, the system shall automatically enqueue a high-priority search query for its inverse format (e.g. *Slowed + Reverb*).
- **FR-6.2**: The inverse format track shall be independently tracked and only submitted to ClickUp if it hits the velocity floor.

### 5.7 FR-7.0: High-Speed Redis Queue & Failover
- **FR-7.1**: Passed tasks shall be pushed into a Redis queue and drip-fed to ClickUp at a rate of 1 task every 2.0 to 5.0 seconds.
- **FR-7.2**: If Redis is offline, the system shall automatically fall back to the PostgreSQL/SQLite `clickup_task_queue` table.

### 5.8 FR-8.0: ClickUp API Payload Routing & Line Jump
- **FR-8.1**: God-Tier overrides and VIP channel uploads shall execute a Line Jump, bypassing the drip queue to create tasks immediately.
- **FR-8.2**: For God-Tier tracks, the system shall post a ClickUp task comment natively tagging Ayden (`[mention:81352468]`).
- **FR-8.3**: For God-Tier tracks, the system shall generate a free Google Trends URL and populate the dedicated ClickUp column.
- **FR-8.4**: Before logging or queuing, the system shall check "Live Projects" and "Master Archive" lists in ClickUp to kill duplicate submissions.

### 5.9 FR-9.0: Health Monitoring & Fatal Alert System
- **FR-9.1 (Proxy Cost-Spike Nuke)**: If proxy bandwidth exceeds 50GB in 24 hours, the system shall execute a violent hard stop and alert `#swarm-fatal`.
- **FR-9.2 (20% CAPTCHA Death Loop)**: If failure rate exceeds 20% and Ghost Pool hits CAPTCHAs, the system shall hard stop and alert `#swarm-fatal` with `"GOOGLE ALGORITHM SHIFT. EVASION TACTICS COMPROMISED. REWRITE BROWSER FINGERPRINTS."`
- **FR-9.3 (UI Blindness)**: If 5 consecutive video sweeps return 0 views, the system shall pause operations and alert `#swarm-fatal`.
- **FR-9.4 (Hardware Ceiling)**: If server RAM exceeds 90% for $>2$ consecutive hours, the system shall alert `#swarm-fatal`.

### 5.10 FR-10.0: Admin Injections & Command Listener
- **FR-10.1**: The system shall intercept `/vip add [URL]` commands, extract channel IDs, insert them into `vip_channels`, and alert `#swarm-logs`.
- **FR-10.2**: The system shall intercept `/addkeyword [word]` commands and inject keywords into `youtube_search_queue` at Priority 10.

---

## 6. Non-Functional Requirements

### 6.1 Performance Requirements
- **NFR-1.1**: Individual video page metric scraping shall complete within 30 seconds per Playwright context.
- **NFR-1.2**: Database query execution time for baseline evaluations shall be $< 50\text{ ms}$.

### 6.2 Security Requirements
- **NFR-2.1**: All database passwords, ClickUp API keys, and webhooks shall be loaded exclusively from environment variables (`.env`).
- **NFR-2.2**: Automated, encrypted snapshots of the database shall be pushed to AWS S3 storage.

### 6.3 Reliability & Availability Requirements
- **NFR-3.1**: The Swarm daemon shall maintain 99.9% operational availability in 24/7/365 background execution.
- **NFR-3.2**: On system crash or server reboot, Systemd shall auto-restart the daemon within 10 seconds.

### 6.4 Scalability Requirements
- **NFR-4.1**: The Playwright architecture shall support up to 10 core browser processes with 50 isolated contexts.
- **NFR-4.2**: Time-series tables shall support storing $>100,000$ hourly tracking logs without performance degradation.

### 6.5 Maintainability & Zero-Bloat Requirements
- **NFR-5.1**: Hourly tracking logs older than 30 days shall be autonomously incinerated via a 30-day TTL purge worker.
- **NFR-5.2**: Non-passing videos shall be hard-dropped from database storage to maintain zero graveyard bloat.

---

## 7. External Interface Requirements

### 7.1 User Interface
- **CLI Command Runner**: `python -m src.main [--daemon | --mock-validation-full | --admin-cmd | --init-db]`
- **Discord Command Interceptor**: Responds to `/vip add` and `/addkeyword` text triggers.

### 7.2 API Interfaces
- **ClickUp API v2**: `POST /api/v2/list/{list_id}/task`, `POST /api/v2/task/{task_id}/comment`, `POST /api/v2/task/{task_id}/field/{field_id}`.
- **Discord Webhooks**: `POST https://discord.com/api/webhooks/...`
- **Google Trends API**: Direct query URL generation (`https://trends.google.com/trends/explore?q=...`).

### 7.3 Database Interfaces
- PostgreSQL native connector (`psycopg2-binary`) with `RealDictCursor` and SQLite3 fallback connector.

---

## 8. Database Architecture & Schema Design

```
+-------------------+        +------------------------+        +-----------------------+
|  tracked_videos   | 1────N |  hourly_tracking_logs  |        |    vip_channels       |
+-------------------+        +------------------------+        +-----------------------+
| video_id (PK)     |        | id (PK)                |        | channel_id (PK)       |
| track_title       |        | video_id (FK)          |        | channel_name          |
| artist_name       |        | timestamp              |        | added_at              |
| channel_id        |        | views                  |        +-----------------------+
| predator_score    |        | likes                  |
| passed_floor      |        | comments               |        +-----------------------+
| is_god_tier       |        | subscribers            |        | youtube_search_queue  |
| is_vip            |        +------------------------+        +-----------------------+
+-------------------+                                         | id (PK)               |
                                                               | query (UNIQUE)        |
+-------------------+        +------------------------+        | priority              |
|    chart_logs     |        |  clickup_task_queue    |        | status                |
+-------------------+        +------------------------+        +-----------------------+
| id (PK)           |        | id (PK)                |
| chart_name        |        | payload (TEXT)         |
| track_title       |        | status ('pending')     |
| rank              |        | created_at             |
+-------------------+        +------------------------+
```

---

## 9. System Use Cases

### Use Case UC-1: Autonomous Viral Track Ingestion & Delivery
- **Primary Actor**: PREDATOR Swarm
- **Preconditions**: Target video uploaded to YouTube; Swarm daemon running.
- **Main Flow**:
  1. Swarm discovers video during keyword sweep and logs metrics at Hour 1.
  2. Swarm enters blind mode until Hour 12.
  3. At Hour 12, Swarm pings video, calculates VPH delta, growth curve, and Hype Comment density.
  4. Swarm calculates Predator Score (e.g. 78/100) and confirms velocity floor passed.
  5. System enqueues task payload into Redis queue.
  6. Queue drip-feeds task to ClickUp in 3.2 seconds.
- **Postconditions**: Task appears in ClickUp Unassigned list.

### Use Case UC-2: Admin VIP Whitelist Injection
- **Primary Actor**: System Administrator / A&R Admin
- **Preconditions**: System daemon active; user has VIP producer URL.
- **Main Flow**:
  1. Admin issues CLI/Discord command `/vip add https://www.youtube.com/channel/UC_producer_id`.
  2. System extracts channel ID `UC_producer_id`.
  3. System inserts channel into `vip_channels` table.
  4. System sends routine log to `#swarm-logs`.
- **Postconditions**: All future uploads from `UC_producer_id` bypass velocity floors and jump queue.

---

## 10. User Stories

1. **US-1 (A&R Scout)**: *As an A&R Scout, I want high-velocity viral tracks automatically delivered to ClickUp with calculated growth curves so that I can make instant acquisition decisions without manual scouting.*
2. **US-2 (System Administrator)**: *As a System Administrator, I want hard stop alerts sent to `#swarm-fatal` when proxy limits or CAPTCHA loops occur so that server budgets are protected.*
3. **US-3 (A&R Lead)**: *As an A&R Lead, I want God-Tier viral anomalies to natively @tag me in ClickUp comments so that I am notified instantly of breakout trends.*

---

## 11. Acceptance Criteria

- [x] **AC-1**: 100% of tracked videos exceeding 6 minutes are killed immediately.
- [x] **AC-2**: 100% of videos with disabled comments require 12,000 views in 12 hours to pass floor.
- [x] **AC-3**: ClickUp tasks are drip-fed strictly every 2.0 to 5.0 seconds.
- [x] **AC-4**: Proxy bandwidth $> 50\text{ GB}$ triggers a hard stop and fires a `#swarm-fatal` alert.
- [x] **AC-5**: 30-day TTL purges incinerate historical logs older than 30 days automatically.
- [x] **AC-6**: 18/18 unit and integration tests pass cleanly.

---

## 12. Risk Management & Mitigation Matrix

| Risk Event | Severity | Impact | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **YouTube HTML/CSS Selector Change** | High | Sweeps read 0 views across board | UI Blindness detection auto-pauses operations and alerts `#swarm-fatal`. |
| **Proxy IP CAPTCHA Blockade** | High | Sweeps fail reCAPTCHA checks | System drops down to 10-agent Ghost Pool; hard stops if failure rate $> 20\%$. |
| **Proxy Cost Overrun** | Critical | Financial loss on residential data | Proxy Cost-Spike Nuke violently shuts down system if bandwidth $> 50\text{ GB}$ in 24h. |
| **ClickUp API Outage** | Medium | Queue delivery fails | Redis/PostgreSQL queue holds payloads locally indefinitely until ClickUp recovers. |

---

## 13. Future Enhancements (Phase 2 Readiness)

In Phase 2, a self-learning neural network agent will plug into the ClickUp API to read the `PREDATOR - Approved` zone. The `Phase2StagingManager` module in Phase 5 provides clean data feature dictionaries (`track_title`, `artist_name`, `predator_score`, `curve_type`, `views`) to train Phase 2 models to autonomously refine Phase 1 search parameters.

---

## 14. Appendix & Glossary

- **Developer**: NeoDev Studio
- **Package Location**: `PREDATOR_PRODUCTION/`
- **Validation Runner**: `python -m src.main --mock-validation-full`
- **Test Runner**: `pytest tests/test_full_suite.py -v`
