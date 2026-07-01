# Android Companion App (Health Connect -> Discord File Upload)

This Android app reads Health Connect records every 10 minutes and uploads JSON exports to Discord webhook.

## What it does

- Reads last 1 hour of:
  - Heart rate
  - Blood oxygen (SpO2)
  - Weight
  - Blood pressure
- Steps
- Uploads JSON file to Discord webhook
- Runs every 10 minutes using chained WorkManager jobs

## Configure before build

Set this in app UI after install:

- Discord webhook URL

Optional: prefill at build time via env var:

```bash
DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/..." ./gradlew :app:assembleDebug
```

## Build and run

1. Open `android-companion` in Android Studio.
2. Sync Gradle.
3. Build and install on your Android phone.
4. Open app once, fill Discord webhook URL, tap **Save Settings**.
5. Tap **Grant Health Connect Permissions** and allow requested health data.
6. Tap **Sync Now** to immediately validate upload (no waiting for scheduler).
7. Keep app background permissions enabled (battery optimization unrestricted recommended).

## Notes

- The first hourly sync can take time depending on WorkManager scheduling windows.
- You can force-run worker from Android Studio for testing.
- If webhook URL is blank, app will not sync.
