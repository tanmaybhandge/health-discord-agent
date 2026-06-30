import discord
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal
from app.lab_parser import parse_lft_pdf
from app.metrics import medication_responses_total
from app.models import LabReport, LogStatus, MedicationLog


def _fmt(value: float | None, precision: int) -> str:
    if value is None:
        return "-"
    return f"{value:.{precision}f}"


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
        intents.message_content = True
        super().__init__(intents=intents)
        self.started_at = datetime.utcnow()

    async def on_ready(self):
        print(f"Discord bot ready as {self.user}")

    async def on_message(self, message: discord.Message):
        if message.author == self.user:
            return
        if settings.discord_channel_id and message.channel.id != settings.discord_channel_id:
            return
        if settings.discord_allowed_user_id and message.author.id != settings.discord_allowed_user_id:
            return
        content = message.content.strip().lower()
        if content == "/status":
            await self._handle_status(message)
            return
        if content == "/lft":
            await self._handle_lft(message)
            return
        if not message.attachments:
            return

        for attachment in message.attachments:
            if not attachment.filename.lower().endswith(".pdf"):
                continue

            try:
                data = await attachment.read()
                parsed = parse_lft_pdf(data)
                db: Session = SessionLocal()
                try:
                    report = LabReport(**parsed.model_dump())
                    db.add(report)
                    db.commit()
                    db.refresh(report)
                finally:
                    db.close()

                await message.reply(
                    "LFT PDF parsed and saved.\n"
                    f"Total Bilirubin: {report.bilirubin_total}\n"
                    f"ALT: {report.alt}, AST: {report.ast}, ALP: {report.alp}"
                )
            except Exception as exc:
                await message.reply(f"Failed to parse this PDF: {exc}")

    async def _handle_status(self, message: discord.Message):
        db_ok = True
        try:
            db: Session = SessionLocal()
            try:
                db.execute(text("SELECT 1"))
            finally:
                db.close()
        except Exception:
            db_ok = False

        uptime = datetime.utcnow() - self.started_at
        uptime_mins = int(uptime.total_seconds() // 60)
        await message.reply(
            "Agent Status\n"
            f"- Bot: online\n"
            f"- DB: {'online' if db_ok else 'offline'}\n"
            f"- Uptime: {uptime_mins} minute(s)"
        )

    async def _handle_lft(self, message: discord.Message):
        db: Session = SessionLocal()
        try:
            reports = db.query(LabReport).order_by(LabReport.collected_at.desc()).limit(5).all()
        finally:
            db.close()

        if not reports:
            await message.reply("No LFT reports found yet.")
            return

        lines = [
            "| Date | Bili T | ALT | AST | ALP |",
            "|------|--------|-----|-----|-----|",
        ]
        for r in reports:
            lines.append(
                f"| {r.collected_at.strftime('%Y-%m-%d')} | "
                f"{_fmt(r.bilirubin_total, 2)} | "
                f"{_fmt(r.alt, 1)} | "
                f"{_fmt(r.ast, 1)} | "
                f"{_fmt(r.alp, 1)} |"
            )

        await message.reply("Latest 5 LFT reports:\n" + "\n".join(lines))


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
