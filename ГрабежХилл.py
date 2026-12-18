# meta developer: @you
# scope: hikka_only

import asyncio
import time

from telethon.utils import resolve_id

from .. import loader, utils


@loader.tds
class GrabezhHillMod(loader.Module):
    """Автоотправка: 💰 Грабёж -> 🚑 Лечение по кругу"""

    strings = {"name": "ГрабежХилл"}

    def __init__(self):
        self.config = loader.ModuleConfig(
            loader.ConfigValue(
                "interval_grab",
                180,
                "Пауза после 💰 Грабёж (сек)",
                validator=loader.validators.Integer(minimum=1),
            ),
            loader.ConfigValue(
                "interval_heal",
                180,
                "Пауза после 🚑 Лечение (сек)",
                validator=loader.validators.Integer(minimum=1),
            ),
            loader.ConfigValue(
                "fast_delay",
                2,
                "Через сколько сек слать Грабёж после ответа на Лечение",
                validator=loader.validators.Integer(minimum=0),
            ),
            loader.ConfigValue(
                "text_grab",
                "💰 Грабёж",
                "Текст первого сообщения",
                validator=loader.validators.String(),
            ),
            loader.ConfigValue(
                "text_heal",
                "🚑 Лечение",
                "Текст второго сообщения",
                validator=loader.validators.String(),
            ),
            loader.ConfigValue(
                "remote_ids",
                [1941482165],
                "ID аккаунтов, которые могут управлять модулем через префикс",
                validator=loader.validators.Series(loader.validators.TelegramID()),
            ),
            loader.ConfigValue(
                "remote_prefix",
                "!",
                "Префикс команд для удалённого управления",
                validator=loader.validators.String(),
            ),
        )
        self._task = None
        self._started_at = 0
        self._next_at = 0
        self._grab_count = 0
        self._heal_count = 0
        self._last_error = None
        self._fast_count = 0
        self._waiting_heal = False
        self._heal_event = asyncio.Event()
        self._waiting_grab = False
        self._grab_event = asyncio.Event()
        self._stamina_count = 0

    async def client_ready(self, client, db):
        self._client = client
        self._db = db

    def _chat_id(self):
        return self.get("chat_id", None)

    def _running(self):
        return self._task is not None and not self._task.done()

    async def _loop(self):
        chat_id = self._chat_id()
        step = 0
        while True:
            is_grab = step % 2 == 0
            try:
                if is_grab:
                    self._grab_event.clear()
                    self._waiting_grab = True
                    await self._client.send_message(chat_id, self.config["text_grab"])
                    self._grab_count += 1
                else:
                    self._heal_event.clear()
                    self._waiting_heal = True
                    await self._client.send_message(chat_id, self.config["text_heal"])
                    self._heal_count += 1
                self._last_error = None
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self._last_error = str(e)
            delay = int(self.config["interval_grab" if is_grab else "interval_heal"])
            self._next_at = time.time() + delay
            if is_grab:
                try:
                    await asyncio.wait_for(self._grab_event.wait(), timeout=delay)
                    # не хватает стамины -> сразу лечение
                    self._stamina_count += 1
                except asyncio.TimeoutError:
                    pass
                finally:
                    self._waiting_grab = False
            else:
                try:
                    await asyncio.wait_for(self._heal_event.wait(), timeout=delay)
                    # пришёл ответ на лечение -> быстрый Грабёж
                    self._fast_count += 1
                    fast = int(self.config["fast_delay"])
                    self._next_at = time.time() + fast
                    await asyncio.sleep(fast)
                except asyncio.TimeoutError:
                    pass
                finally:
                    self._waiting_heal = False
            step += 1

    async def watcher(self, message):
        if not self._running() or not (self._waiting_heal or self._waiting_grab):
            return
        chat_id = self._chat_id()
        try:
            if resolve_id(utils.get_chat_id(message))[0] != resolve_id(chat_id)[0]:
                return
        except Exception:
            return
        text = getattr(message, "raw_text", None) or getattr(message, "text", "") or ""
        if self._waiting_grab and "Нужно 2 стамины" in text:
            self._waiting_grab = False
            self._grab_event.set()
        elif self._waiting_heal and (
            "Вы успешно вылечили" in text or "В этот раз лечить было некого." in text
        ):
            self._waiting_heal = False
            self._heal_event.set()

    async def чатгхcmd(self, message):
        """<id> — задать ID чата для отправки"""
        args = utils.get_args_raw(message).strip()
        if not args:
            cur = self._chat_id()
            return await utils.answer(
                message, f"ℹ️ Текущий чат: <code>{cur}</code>" if cur else "❌ Укажи ID: <code>.чатгх -100123456</code>"
            )
        try:
            chat_id = int(args)
        except ValueError:
            return await utils.answer(message, "❌ ID должен быть числом")
        self.set("chat_id", chat_id)
        await utils.answer(message, f"✅ Чат установлен: <code>{chat_id}</code>")

    async def стартгхcmd(self, message):
        """— запустить цикл Грабёж/Лечение"""
        if not self._chat_id():
            return await utils.answer(message, "❌ Сначала задай чат: <code>.чатгх id</code>")
        if self._running():
            return await utils.answer(message, "⚠️ Уже запущено")
        self._grab_count = 0
        self._heal_count = 0
        self._fast_count = 0
        self._stamina_count = 0
        self._started_at = time.time()
        self._task = asyncio.ensure_future(self._loop())
        await utils.answer(
            message,
            f"▶️ Запущено. Паузы: {self.config['interval_grab']}/{self.config['interval_heal']} сек\nЧат: <code>{self._chat_id()}</code>",
        )

    async def стопгхcmd(self, message):
        """— остановить цикл"""
        if not self._running():
            return await utils.answer(message, "⚠️ Не запущено")
        self._task.cancel()
        self._task = None
        await utils.answer(message, "⏹ Остановлено")

    async def статгхcmd(self, message):
        """— статистика"""
        running = self._running()
        text = (
            f"📊 <b>ГрабежХилл</b>\n"
            f"Статус: {'🟢 работает' if running else '🔴 остановлен'}\n"
            f"Чат: <code>{self._chat_id()}</code>\n"
            f"Пауза после Грабежа: {self.config['interval_grab']} сек\n"
            f"Пауза после Лечения: {self.config['interval_heal']} сек\n"
            f"💰 Грабёж: {self._grab_count}\n"
            f"🚑 Лечение: {self._heal_count}\n"
            f"⚡ Быстрых Грабежей: {self._fast_count}\n"
            f"🔋 Быстрых Лечений (нет стамины): {self._stamina_count}"
        )
        if running:
            up = int(time.time() - self._started_at)
            nxt = max(0, int(self._next_at - time.time()))
            text += f"\nРаботает: {up // 3600}ч {up % 3600 // 60}м {up % 60}с\nСледующее через: {nxt} сек"
        if self._last_error:
            text += f"\n⚠️ Ошибка: {self._last_error}"
        await utils.answer(message, text)

    @loader.watcher("in", only_messages=True)
    async def remote_watcher(self, message):
        """Управление командами модуля с разрешённых аккаунтов (префикс из конфига)"""
        try:
            allowed = [int(i) for i in self.config["remote_ids"]]
        except Exception:
            return
        if getattr(message, "sender_id", None) not in allowed:
            return
        text = (getattr(message, "raw_text", None) or "").strip()
        prefix = self.config["remote_prefix"]
        if not prefix or not text.startswith(prefix):
            return
        parts = text[len(prefix):].split()
        if not parts:
            return
        handlers = {
            "чатгх": self.чатгхcmd,
            "стартгх": self.стартгхcmd,
            "стопгх": self.стопгхcmd,
            "статгх": self.статгхcmd,
        }
        handler = handlers.get(parts[0].lower())
        if handler:
            await handler(message)

    async def on_unload(self):
        if self._running():
            self._task.cancel()
