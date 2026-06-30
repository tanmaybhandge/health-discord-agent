# Health Connect Companion App Guide

This guide is for the Android developer who will build the companion app integration.

## Goal

Read vitals from Health Connect on Android and push them to this backend:

- Single ingest: `POST /integrations/samsung-health/vitals`
- Batch ingest: `POST /integrations/health-connect/vitals/batch` (recommended)

## Backend configuration

The backend requires API-key auth for ingestion endpoints.

Set in backend `.env`:

```env
INGEST_API_KEY=<strong-random-secret>
```

All ingestion calls must send:

```http
X-API-Key: <INGEST_API_KEY>
```

## Android-side setup

### 1) Dependencies

Add Health Connect client dependency in Android app:

```kotlin
implementation("androidx.health.connect:connect-client:1.1.0-alpha07")
```

### 2) Manifest permissions

```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.health.READ_HEART_RATE" />
<uses-permission android:name="android.permission.health.READ_OXYGEN_SATURATION" />
<uses-permission android:name="android.permission.health.READ_WEIGHT" />
<uses-permission android:name="android.permission.health.READ_BLOOD_PRESSURE" />
```

### 3) Runtime Health Connect permissions

Request read permissions for:

- HeartRateRecord
- OxygenSaturationRecord
- WeightRecord
- BloodPressureRecord

### 4) Sync model

- Keep a `lastSyncedAt` timestamp locally (SharedPreferences/Room).
- Read records from `lastSyncedAt` to `now`.
- Map records to backend schema.
- Send batch payload.
- Update `lastSyncedAt` after successful response.

### 5) Background sync

Use `WorkManager` every 15–30 minutes with network constraint.

## Payload contract

Each sample should have a stable unique `external_id` to support de-duplication.

Fields:

- `external_id` (string, optional but strongly recommended)
- `recorded_at` (ISO datetime)
- `pulse` (int, optional)
- `systolic_bp` (int, optional)
- `diastolic_bp` (int, optional)
- `weight_kg` (float, optional)
- `spo2` (int, optional)
- `source` (string: use `health_connect`)
- `device` (string, optional)
- `notes` (string, optional)

## API examples

### Batch ingest (recommended)

```bash
curl -X POST http://<HOST>:8000/integrations/health-connect/vitals/batch \
  -H "X-API-Key: <INGEST_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "records": [
      {
        "external_id": "hc-hr-2026-06-29T16:50:00Z",
        "recorded_at": "2026-06-29T16:50:00Z",
        "pulse": 88,
        "source": "health_connect",
        "device": "Galaxy Watch4 Classic LTE"
      },
      {
        "external_id": "hc-spo2-2026-06-29T16:51:00Z",
        "recorded_at": "2026-06-29T16:51:00Z",
        "spo2": 97,
        "source": "health_connect",
        "device": "Galaxy Watch4 Classic LTE"
      }
    ]
  }'
```

### Single ingest

```bash
curl -X POST http://<HOST>:8000/integrations/samsung-health/vitals \
  -H "X-API-Key: <INGEST_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "external_id": "hc-single-1",
    "recorded_at": "2026-06-29T16:45:00Z",
    "pulse": 86,
    "systolic_bp": 119,
    "diastolic_bp": 78,
    "weight_kg": 61.0,
    "spo2": 98,
    "source": "health_connect",
    "device": "Galaxy Watch4 Classic LTE"
  }'
```

## Verify integration

After sync, verify:

1. `GET /vitals` returns newly ingested records.
2. Grafana dashboard shows updated vitals/weight panels.
3. `GET /safety-checks` runs alerts on latest reading.

## Error handling

- `401 Unauthorized`: wrong or missing `X-API-Key`.
- `500 INGEST_API_KEY is not configured`: backend env missing key.
- De-duplication: same `external_id` should not create duplicate records.

## Notes for deployment

- For local tests with phone on different network, expose backend via tunnel (ngrok/cloudflared) or deploy to VM.
- For production, use HTTPS and rotate API keys periodically.
