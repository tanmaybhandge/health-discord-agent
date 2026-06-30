# Health Discord Agent

This project runs an AI-assisted health reminder agent with:

- Discord medicine reminders at 8:00 AM, 9:00 AM, 2:00 PM, and 10:00 PM
- Recurring LFT reminders every 15 days
- Recurring doctor appointment reminders every month
- Medicine response tracking (Taken/Skipped) from Discord button responses
- PostgreSQL persistence for schedules, logs, reminders, and lab reports
- Prometheus metrics and Grafana dashboards for progress visualization
- Adherence summary scoring and streak calculation
- 30-minute escalation re-text for pending medicine reminders
- Dose change history when medication plan is updated
- PDF lab report upload parsing for LFT auto-entry

## Architecture

- **App**: FastAPI + APScheduler + Discord bot (`app` container)
- **Database**: PostgreSQL (`postgres` container)
- **Metrics**: Prometheus scrapes `/metrics`
- **Visualization**: Grafana dashboards (Prometheus + PostgreSQL data sources)

## Quick start

1. Copy environment values:

```bash
cp .env.example .env
```

2. Edit `.env` with your real Discord values:
- `DISCORD_BOT_TOKEN`
- `DISCORD_CHANNEL_ID`
- `DISCORD_ALLOWED_USER_ID`

3. Start stack:

```bash
docker compose up -d --build
```

4. Access services:
- App API: [http://localhost:8000](http://localhost:8000)
- Prometheus: [http://localhost:9090](http://localhost:9090)
- Grafana: [http://localhost:3000](http://localhost:3000)

Default Grafana credentials: `admin/admin`

## Lab report APIs

Create a lab report:

```bash
curl -X POST http://localhost:8000/lab-reports \
  -H "Content-Type: application/json" \
  -d '{
    "collected_at": "2026-07-15T10:00:00",
    "bilirubin_total": 1.2,
    "alt": 42,
    "ast": 36,
    "alp": 118,
    "notes": "Routine LFT"
  }'
```

List reports:

```bash
curl http://localhost:8000/lab-reports
```

Upload and parse a PDF report:

```bash
curl -X POST http://localhost:8000/lab-reports/upload \
  -F "file=@/absolute/path/to/lft.pdf"
```

Ingest vitals from Samsung Health connector:

```bash
curl -X POST http://localhost:8000/integrations/samsung-health/vitals \
  -H "X-API-Key: <INGEST_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "external_id": "hc-2026-06-29T08:15:00-heart-rate-1",
    "recorded_at": "2026-06-29T08:15:00",
    "pulse": 82,
    "systolic_bp": 118,
    "diastolic_bp": 78,
    "weight_kg": 61.2,
    "spo2": 98,
    "source": "samsung_health",
    "device": "Galaxy Watch4 Classic LTE"
  }'
```

Batch ingest from Health Connect:

```bash
curl -X POST http://localhost:8000/integrations/health-connect/vitals/batch \
  -H "X-API-Key: <INGEST_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "records": [
      {
        "external_id": "hc-1",
        "recorded_at": "2026-06-29T08:15:00",
        "pulse": 82,
        "spo2": 98,
        "source": "health_connect",
        "device": "Galaxy Watch4 Classic LTE"
      }
    ]
  }'
```

## Adherence and dose history

- `GET /adherence/summary?days=30` for adherence %, daily trend, and streak
- `PATCH /medication-schedules/{schedule_id}` to apply dose change updates
- `GET /medication-dose-changes` to view full dose change history
- `GET /safety-checks` to evaluate latest vitals against alert thresholds

## Discord chat commands

- `/status` shows bot/db status and uptime
- `/lft` shows latest 5 LFT summaries in table form
- Uploading an LFT PDF in the configured channel auto-parses and stores it
- `health-watchdog` container checks `/health` every 10 minutes and posts `#health` alerts/recovery to Discord webhook when configured
- Daily at 9:00 PM, agent posts health summary table (pulse, SpO2, weight, steps, medication adherence)

## Health Connect companion app

- Integration handoff doc for Android developer:
  - `docs/HEALTH_CONNECT_COMPANION_APP_GUIDE.md`
- Companion Android app scaffold (hourly Health Connect export to Discord file upload):
  - `android-companion/`

## Notes

- The app seeds default medicine placeholders. Replace these in DB with actual medicine names/dose.
- Reminder times are currently based on your configured schedule and can be changed through the medication schedule API.
- For cloud VM deployment, run this same Docker stack on your EC2/VM.
