# Health Discord Agent

This project runs an AI-assisted health reminder agent with:

- Discord medicine reminders at 8:00 AM, 9:00 AM, 2:00 PM, and 10:00 PM
- Recurring LFT reminders every 15 days
- Recurring doctor appointment reminders every month
- Medicine response tracking (Taken/Skipped) from Discord button responses
- PostgreSQL persistence for schedules, logs, reminders, and lab reports
- Prometheus metrics and Grafana dashboards for progress visualization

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

## Notes

- The app seeds default medicine placeholders. Replace these in DB with actual medicine names/dose.
- Reminder times are currently hardcoded to your requested schedule in `app/seed.py`.
- For cloud VM deployment, run this same Docker stack on your EC2/VM.
