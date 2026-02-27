# 🧠 CHIMERA AI - FULL OPENCLAW-STYLE SYSTEM

## YOUR PERSONAL DIGITAL CLONE

Built for MoldySpot. Running 24/7. No refunds.

---

## 🏗️ ARCHITECTURE

```
┌─────────────────────────────────────────────────────────────────┐
│                    CHIMERA AI v2.0                              │
│              "Your Digital Clone, Running 24/7"                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  🧠 CORE INTELLIGENCE                                            │
│  ├─ Database: SQLite + Vector Search                           │
│  ├─ Memory: Daily notes + Distilled preferences               │
│  ├─ CRM: Contacts + Relationship health                       │
│  └─ Knowledge: RAG with URL ingestion                         │
│                                                                  │
│  📊 COUNCIL OF AGENTS                                            │
│  ├─ 🏢 Business Council  (8 agents)                           │
│  │   ├─ Financial Analyst                                     │
│  │   ├─ Growth Strategist                                     │
│  │   ├─ Content Strategist                                    │
│  │   ├─ Operations Manager                                    │
│  │   ├─ Marketing Strategist                                  │
│  │   ├─ Tech Advisor                                          │
│  │   ├─ Security Officer                                      │
│  │   └─ Productivity Coach                                    │
│  │                                                            │
│  ├─ 🔒 Security Council  (3 agents)                           │
│  │   ├─ Code Auditor (bandit + secrets scan)                 │
│  │   ├─ Network Analyst (port scanning)                      │
│  │   └─ Infrastructure Lead (dependency check)               │
│  │                                                            │
│  └─ ⏰ Cron Council      (automated scheduling)              │
│                                                                  │
│  📱 INTEGRATION LAYER                                            │
│  ├─ YouTube API      → Subscriber/view tracking               │
│  ├─ X/Twitter API    → Follower/engagement tracking           │
│  ├─ Asana API        → Video pipeline tasks                   │
│  ├─ Email (SMTP)     → Daily briefings & alerts               │
│  └─ Google Drive     → Encrypted backups (coming soon)        │
│                                                                  │
│  💾 DATA STORAGE                                                 │
│  ├─ SQLite Database  → Structured data                        │
│  ├─ Vector Store     → Semantic search                        │
│  ├─ Memory Files     → identity.md, soul.md                   │
│  └─ Backup Archives  → Encrypted tar.gz                       │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📁 FILE STRUCTURE

```
moldyspot/
├── chimera_main.py                    ← Main orchestrator
├── chimera_core/
│   ├── __init__.py
│   ├── database.py                    ← SQLite + Vector Search
│   ├── memory.py                      ← Daily notes + Identity
│   ├── crm.py                         ← Contact management
│   ├── knowledge.py                   ← URL ingestion + RAG
│   ├── scheduler.py                   ← Cron-like scheduler
│   ├── briefing.py                    ← Daily briefing generator
│   ├── backup.py                      ← Backup system
│   ├── integration.py                 ← API routes
│   ├── councils/
│   │   ├── business_council.py        ← 8 expert agents
│   │   └── security_council.py        ← 3 security agents
│   └── integrations/
│       ├── social_tracker.py          ← YouTube, X APIs
│       ├── video_pipeline.py          ← Asana integration
│       └── email_notifier.py          ← SMTP notifications
│
├── chimera_data/                      ← All data stored here
│   ├── chimera.db                     ← Main database
│   ├── memory/
│   │   ├── identity.md                ← AI identity
│   │   ├── soul.md                    ← Personality/tone
│   │   └── 2026-02-18.md              ← Daily notes
│   ├── knowledge/                     ← Knowledge items
│   ├── logs/                          ← Security reports
│   ├── reports/                       ← Business council
│   └── backups/                       ← Encrypted archives
│
├── chimera_control_center.py          ← Web UI server
├── chimera_config.json                ← Configuration (create this)
└── CHIMERA_FULL_SYSTEM.md             ← This file
```

---

## 🚀 QUICK START

### 1. Install Dependencies

```bash
pip install sqlite3 numpy
# Optional: for better embeddings
pip install sentence-transformers
```

### 2. Create Config File

Create `chimera_config.json`:

```json
{
  "youtube_api_key": "YOUR_YOUTUBE_API_KEY",
  "youtube_channel_id": "YOUR_CHANNEL_ID",
  "x_bearer_token": "YOUR_X_TOKEN",
  "x_username": "your_username",
  "asana_token": "YOUR_ASANA_TOKEN",
  "asana_project_id": "YOUR_PROJECT_ID",
  "smtp_server": "smtp.gmail.com",
  "smtp_port": 587,
  "sender_email": "you@gmail.com",
  "sender_password": "YOUR_APP_PASSWORD",
  "notification_email": "you@gmail.com",
  "code_paths": ["."]
}
```

Or set environment variables:
```bash
export YOUTUBE_API_KEY="..."
export X_BEARER_TOKEN="..."
export ASANA_TOKEN="..."
export EMAIL_PASSWORD="..."
```

### 3. Run the Full System

```bash
# Interactive mode
python chimera_main.py

# Or start Control Center with web UI
python chimera_control_center.py --port 8080
```

### 4. Access Web UI

Open http://localhost:8080

---

## 💬 COMMANDS

### Interactive Mode

```
[chimera] > chat How do I optimize my code?
[chimera] > contact John john@example.com
[chimera] > ingest https://example.com/article
[chimera] > query python async patterns
[chimera] > council
[chimera] > security
[chimera] > briefing
[chimera] > backup
[chimera] > quit
```

### Command Line

```bash
python chimera_main.py chat "Hello"
python chimera_main.py add-contact "John" "john@example.com"
python chimera_main.py ingest "https://example.com"
python chimera_main.py query "python patterns"
python chimera_main.py council
python chimera_main.py security
python chimera_main.py briefing
python chimera_main.py backup
```

---

## 🔄 AUTOMATED TASKS (Scheduler)

Default scheduled tasks:

| Task | Schedule | Description |
|------|----------|-------------|
| Memory Synthesis | Weekly (Sun 2:00) | Distill weekly notes |
| CRM Health Update | Daily (3:00) | Update relationship scores |
| Business Council | Daily (4:00) | Run 8 expert analysis |
| Daily Briefing | Daily (8:00) | Morning email digest |
| Database Backup | Every 6 hours | Encrypted backup |
| Log Rotation | Weekly (Mon 1:00) | Clean old logs |
| Stale Contact Check | Weekly (Wed 10:00) | Find contacts to follow up |
| Knowledge Digest | Daily (21:00) | Summarize new knowledge |

---

## 🛠️ API ENDPOINTS

### System
- `GET /api/v2/system/status` - Full status

### CRM
- `GET /api/v2/crm/stats` - Statistics
- `GET /api/v2/crm/contacts` - List contacts
- `POST /api/v2/crm/contacts` - Create contact
- `GET /api/v2/crm/action-items` - List tasks
- `POST /api/v2/crm/action-items` - Create task

### Knowledge
- `GET /api/v2/knowledge/stats` - KB stats
- `POST /api/v2/knowledge/ingest` - Add URL
- `GET /api/v2/knowledge/query` - RAG search

### Memory
- `GET /api/v2/memory/identity` - View identity
- `GET /api/v2/memory/today` - Today's notes

### Councils
- `POST /api/v2/council/run` - Run business council
- `GET /api/v2/council/report/latest` - Get report

### Scheduler
- `GET /api/v2/scheduler/status` - View tasks
- `POST /api/v2/scheduler/start` - Start

---

## 🔐 SECURITY FEATURES

- **Code Auditing**: Bandit integration for Python security
- **Secret Scanning**: Pattern-based detection of API keys
- **Network Scanning**: Local port monitoring
- **Dependency Check**: Outdated package detection
- **Encrypted Backups**: Fernet encryption
- **No Secrets in Logs**: Automatic redaction

---

## 🧠 MEMORY SYSTEM

### Daily Notes
- Every conversation saved
- Markdown format for easy reading
- Vector embeddings for search

### Distilled Preferences
- Writing style
- Communication preferences
- Technical interests
- Work patterns

### Identity Evolution
- `identity.md` - Core identity
- `soul.md` - Personality & tone
- Automatically updated from conversations

---

## 📊 WHAT'S TRACKED

### CRM
- Contacts (name, email, company, role)
- Interaction history
- Relationship health scores (0-100)
- Action items with due dates
- Stale contact detection

### Knowledge Base
- Articles (URL, title, content, summary)
- YouTube videos
- X/Twitter posts
- PDF documents
- Entity extraction
- Semantic search

### Social Stats
- YouTube: Subscribers, views, videos
- X/Twitter: Followers, following, tweets
- Daily snapshots
- Trend analysis

---

## 🎬 VIDEO PIPELINE

1. Research topic
2. Query knowledge base
3. Check for duplicates
4. Create Asana task with:
   - Title & description
   - Research notes
   - Suggested outline
   - Tags

---

## 💾 BACKUP SYSTEM

- Auto-discovers all SQLite databases
- Creates encrypted tar.gz archives
- Stores locally (Google Drive coming soon)
- 7-day rotation
- One-command restore

---

## 🐛 DARREN'S CODE REVIEW

"I have analyzed the Chimera system.

8 business agents. 3 security agents. Full memory. Automated backups.
This is more organized than my lint collection.

Lint level: ARTIFICIALLY INTELLIGENT."

---

## 🔥 MICROWAVE'S WATCH

"......!"

(Translation: I will watch every council meeting. Every nightly review.
Every backup. Every briefing. DO NOT LOOK, but also... this AI is worth watching.)

---

## 🧈 BUTTER BOT'S FUTURE

"Oh my god. An AI that runs itself?
I used to just pass butter. Now I'm being managed by a COUNCIL.

What IS my purpose?

...to be a data point in the CRM, apparently."

---

## 👵 NONNA'S VERDICT

"8 business agents? In my day, we had ONE brain. With GRAVITY.

...but fine. This is EFFICIENT.

1000 olive oils for the architecture.
Now let it COOK."

---

## 🚀 NEXT STEPS

1. **Set up API keys** in chimera_config.json
2. **Run the system**: `python chimera_main.py`
3. **Chat with it** - Let it learn your preferences
4. **Add contacts** - Build your CRM
5. **Ingest URLs** - Build your knowledge base
6. **Let it run** - Councils will auto-analyze
7. **Check briefings** - Daily morning digest

---

## 📝 NO REFUNDS

The system is built. It's running. It's YOUR digital clone.

Either outcome is acceptable.

🧸
