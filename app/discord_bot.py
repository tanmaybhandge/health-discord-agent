import discord
from datetime import datetime
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.metrics import medication_responses_total
from app.models import LogStatus, MedicationLog


class MedicineResponseView(discord.ui.View):
    def __init__(self, log_id: int):
        super().__init__(timeout=None)
        self.log_id = log_id

    async def _save_status(self, interaction: discord.Interaction, status: LogStatus):
        if settings.discord_allowed_user_id and interaction.user.id != settings.discord_allowed_user_id:
            await interaction.response.send_message("You are not allowed to update this medicine log.", ephemeral=True)
            return

        db: Session = SessionLocal()
        try:
            log = db.get(MedicationLog, self.log_id)
            if not log:
                await interaction.response.send_message("Medicine log not found.", ephemeral=True)
                return

            if log.status != LogStatus.PENDING:
                await interaction.response.send_message(f"Already marked as {log.status.value}.", ephemeral=True)
                return

            log.status = status
            log.responded_at = datetime.utcnow()
            medication_responses_total.labels(status=status.value).inc()
            db.commit()
        finally:
            db.close()

        await interaction.response.send_message(f"Saved: {status.value}", ephemeral=True)

    @discord.ui.button(label="Taken", style=discord.ButtonStyle.success)
    async def taken_button(self, interaction: discord.Interaction, _button: discord.ui.Button):
        await self._save_status(interaction, LogStatus.TAKEN)

    @discord.ui.button(label="Skipped", style=discord.ButtonStyle.danger)
    async def skipped_button(self, interaction: discord.Interaction, _button: discord.ui.Button):
        await self._save_status(interaction, LogStatus.SKIPPED)


class HealthDiscordClient(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(intents=intents)

    async def on_ready(self):
        print(f"Discord bot ready as {self.user}")


discord_client = HealthDiscordClient()


async def send_medicine_notification(log_id: int, text: str):
    if not settings.discord_bot_token or not settings.discord_channel_id:
        return

    channel = discord_client.get_channel(settings.discord_channel_id)
    if channel is None:
        channel = await discord_client.fetch_channel(settings.discord_channel_id)

    view = MedicineResponseView(log_id=log_id)
    await channel.send(content=text, view=view)


async def send_event_notification(text: str):
    if not settings.discord_bot_token or not settings.discord_channel_id:
        return

    channel = discord_client.get_channel(settings.discord_channel_id)
    if channel is None:
        channel = await discord_client.fetch_channel(settings.discord_channel_id)

    await channel.send(content=text)
