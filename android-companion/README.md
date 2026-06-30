# Android Companion App (Health Connect -> Discord File Upload)

This Android app reads Health Connect records every hour and uploads a JSON export file to Discord using a webhook URL.

## What it does

- Reads last 1 hour of:
  - Heart rate
  - Blood oxygen (SpO2)
  - Weight
  - Blood pressure
- Builds a JSON file payload
- Uploads file to Discord channel via webhook
- Runs hourly using WorkManager

## Configure before build

You can now set webhook URL inside the app UI after install.

Optional: prefill at build time via env var:

```bash
DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/..." ./gradlew :app:assembleDebug
```

## Build and run

1. Open `android-companion` in Android Studio.
2. Sync Gradle.
3. Build and install on your Android phone.
4. Open the app once, paste webhook URL, and tap **Save Webhook**.
5. Grant Health Connect permissions.
6. Keep app background permissions enabled (battery optimization unrestricted recommended).

## Notes

- The first hourly sync can take time depending on WorkManager scheduling windows.
- You can force-run worker from Android Studio for testing.
- If webhook URL is blank, app will not sync.
