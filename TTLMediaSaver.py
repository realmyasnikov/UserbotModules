# meta developer: @realmyasnikov
# scope: hikka/heroku

import asyncio
import os
import tempfile
from datetime import datetime, timedelta, timezone

from telethon.tl.types import Message
from telethon.utils import get_peer_id

from .. import loader, utils


@loader.tds
class TTLMediaSaver(loader.Module):
    """Сохраняет все входящие медиа и файлы из личных чатов (фото, видео, кружки, голосовые, документы), включая самоуничтожающиеся, в указанную группу"""

    strings = {
        "name": "TTLSaver",
        "on": "✅ Сохранение медиа включено",
        "off": "❌ Сохранение медиа выключено",
        "already_on": "ℹ️ Уже включено",
        "already_off": "ℹ️ Уже выключено",
        "status": "📊 Статус: {state}\n📁 Группа: {target}\n👤 Источник: только личные чаты",
        "state_on": "включено",
        "state_off": "выключено",
        "no_target": "не задана",
        "target_set": "✅ Группа для сохранения: <b>{title}</b> (<code>{id}</code>)",
        "target_fail": "🚫 Не удалось найти чат. Отправь команду прямо в нужной группе или укажи ID/юзернейм.",
        "target_missing": "⚠️ Сначала задай группу командой .setg",
        "hist_start": "⏳ Сохраняю медиа из ЛС за последние {days} дн. ...",
        "hist_done": "✅ Готово: сохранено {ok}, ошибок {fail}.",
        "hist_bad_args": "⚠️ Укажи число дней: .savehistory 5",
        "caption": "💾 {kind} от {sender}{ttl}\n{tags}",
        "ttl_part": " ⏱ таймер {ttl} с",
    }

    async def client_ready(self, client, db):
        self._client = client
        self._db = db

    # ---------- настройки ----------

    def _get(self, key, default=None):
        return self._db.get(self.strings["name"], key, default)

    def _set(self, key, value):
        self._db.set(self.strings["name"], key, value)

    def _enabled(self):
        return self._get("enabled", True)

    # ---------- команды ----------

    @loader.command(ru_doc="Включить сохранение медиа")
    async def saveon(self, message: Message):
        """Enable media saving"""
        if self._enabled():
            await utils.answer(message, self.strings["already_on"])
            return
        self._set("enabled", True)
        await utils.answer(message, self.strings["on"])

    @loader.command(ru_doc="Выключить сохранение медиа")
    async def saveoff(self, message: Message):
        """Disable media saving"""
        if not self._enabled():
            await utils.answer(message, self.strings["already_off"])
            return
        self._set("enabled", False)
        await utils.answer(message, self.strings["off"])

    @loader.command(
        ru_doc="[ID/юзернейм] — задать группу для сохранения (без аргумента — текущий чат)"
    )
    async def setg(self, message: Message):
        """[id/username] — set target group (current chat if no args)"""
        args = utils.get_args_raw(message).strip()
        try:
            if args:
                ref = int(args) if args.lstrip("-").isdigit() else args
                entity = await self._client.get_entity(ref)
            else:
                entity = await message.get_chat()
        except Exception:
            await utils.answer(message, self.strings["target_fail"])
            return

        chat_id = get_peer_id(entity)
        title = (
            getattr(entity, "title", None)
            or getattr(entity, "first_name", None)
            or str(chat_id)
        )
        self._set("target", chat_id)
        await utils.answer(
            message, self.strings["target_set"].format(title=title, id=chat_id)
        )

    @loader.command(ru_doc="Показать статус")
    async def savestatus(self, message: Message):
        """Show current status"""
        target = self._get("target")
        await utils.answer(
            message,
            self.strings["status"].format(
                state=self.strings["state_on" if self._enabled() else "state_off"],
                target=target if target else self.strings["no_target"],
            ),
        )

    @loader.command(
        ru_doc="[дни] — сохранить медиа из ЛС за последние N дней (по умолчанию 5)"
    )
    async def savehistory(self, message: Message):
        """[days] — save media from private chats for the last N days (default 5)"""
        args = utils.get_args_raw(message).strip()
        if args and not args.isdigit():
            await utils.answer(message, self.strings["hist_bad_args"])
            return
        days = int(args) if args else 5

        target = self._get("target")
        if not target:
            await utils.answer(message, self.strings["target_missing"])
            return

        await utils.answer(message, self.strings["hist_start"].format(days=days))

        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        me = await self._client.get_me()
        ok = fail = 0

        async for dialog in self._client.iter_dialogs():
            if (
                not dialog.is_user
                or dialog.entity.id == me.id
                or getattr(dialog.entity, "bot", False)
            ):
                continue

            msgs = []
            try:
                async for m in self._client.iter_messages(dialog.entity):
                    if m.date < cutoff:
                        break
                    if m.out or not m.media:
                        continue
                    msgs.append(m)
            except Exception:
                fail += 1
                continue

            for m in reversed(msgs):  # от старых к новым
                try:
                    if await self._save(m, target):
                        ok += 1
                except Exception:
                    fail += 1
                await asyncio.sleep(0.5)

        await utils.answer(
            message, self.strings["hist_done"].format(ok=ok, fail=fail)
        )

    # ---------- логика ----------

    @staticmethod
    def _kind(message: Message):
        """Возвращает (название, kwargs для send_file) или None."""
        if message.sticker:
            return None
        if message.photo:
            return "Фото", {}
        if message.video_note:
            return "Видеосообщение", {"supports_streaming": True}
        if message.voice:
            return "Голосовое", {"voice_note": True}
        if message.gif:
            return "GIF", {}
        if message.video:
            return "Видео", {"supports_streaming": True}
        if message.audio:
            return "Аудио", {}
        if message.document:
            return "Файл", {"force_document": True}
        return None

    @loader.watcher("in", "only_media")
    async def watcher(self, message: Message):
        if not self._enabled():
            return

        target = self._get("target")
        if not target:
            return

        # только личные чаты
        if not message.is_private:
            return

        await self._save(message, target)

    async def _save(self, message: Message, target) -> bool:
        """Сохраняет одно сообщение в группу. True — если что-то отправлено."""
        kind_info = self._kind(message)
        if not kind_info:
            return False
        kind, send_kwargs = kind_info

        ttl = getattr(message.media, "ttl_seconds", None)

        sender = await message.get_sender()
        if getattr(sender, "bot", False):
            return False
        sender_id = getattr(sender, "id", None) or message.sender_id
        name = (
            " ".join(
                x
                for x in (
                    getattr(sender, "first_name", None),
                    getattr(sender, "last_name", None),
                )
                if x
            )
            or getattr(sender, "title", None)
            or "unknown"
        )
        username = getattr(sender, "username", None)
        if username:
            link = f"https://t.me/{username}"
        elif sender_id:
            link = f"tg://user?id={sender_id}"
        else:
            link = None

        sender_html = utils.escape_html(name)
        if link:
            sender_html = f'<a href="{link}">{sender_html}</a>'

        tags = []
        if sender_id:
            tags.append(f"#id{sender_id}")
        if ttl:
            tags.append("#ttl")

        caption = self.strings["caption"].format(
            kind=kind,
            sender=sender_html,
            ttl=self.strings["ttl_part"].format(ttl=ttl) if ttl else "",
            tags=" ".join(tags),
        ).strip()

        # обычное медиа — пробуем переслать без скачивания
        # кружки пересылать нельзя: у них не бывает подписи, поэтому перезаливаем как видео
        if not ttl and not message.video_note:
            try:
                await self._client.send_file(
                    target, message.media, caption=caption, parse_mode="html", **send_kwargs
                )
                return True
            except Exception:
                pass  # упадём на скачивание ниже

        # самоуничтожающееся (или fallback) — скачиваем и отправляем заново
        tmpdir = tempfile.mkdtemp()
        try:
            path = await message.download_media(file=tmpdir + "/")
            if not path:
                return False
            await self._client.send_file(
                target, path, caption=caption, parse_mode="html", **send_kwargs
            )
            return True
        finally:
            for f in os.listdir(tmpdir):
                os.remove(os.path.join(tmpdir, f))
            os.rmdir(tmpdir)
