# meta developer: @your_username
# meta pic: https://example.com/icon.png
# meta banner: https://example.com/banner.png
# scope: hikka_only
# scope: hikka_min 1.6.0

import asyncio
import time
from hikka import loader, utils
from telethon.tl.types import Message

@loader.tds
class GameBotSpammerMod(loader.Module):
    """Автоматическая отправка команд игровому боту с настраиваемыми интервалами"""
    
    strings = {
        "name": "GameBotSpammer",
        "no_chat": "<b>❌ Чат не настроен!</b>\nУкажи ID чата в конфиге: <code>.config GameBotSpammer</code>",
        "started": "<b>✅ Автоотправка запущена!</b>\nПауза между командами: <b>{} сек</b>\nПауза между циклами: <b>{} сек</b>",
        "stopped": "<b>⏹ Автоотправка остановлена!</b>",
        "already_running": "<b>⚠️ Автоотправка уже запущена!</b>",
        "not_running": "<b>⚠️ Автоотправка не запущена!</b>",
        "status": (
            "<b>📊 Статус автоотправки</b>\n\n"
            "<b>Состояние:</b> {}\n"
            "<b>Чат:</b> <code>{}</code>\n"
            "<b>Отправлено циклов:</b> {}\n"
            "<b>24ч команд отправлено:</b> {}\n"
            "<b>Пауза между командами:</b> {} сек\n"
            "<b>Пауза между циклами:</b> {} сек"
        ),
    }
    
    strings_ru = {
        "no_chat": "<b>❌ Чат не настроен!</b>\nУкажи ID чата в конфиге: <code>.config GameBotSpammer</code>",
        "started": "<b>✅ Автоотправка запущена!</b>\nПауза между командами: <b>{} сек</b>\nПауза между циклами: <b>{} сек</b>",
        "stopped": "<b>⏹ Автоотправка остановлена!</b>",
        "already_running": "<b>⚠️ Автоотправка уже запущена!</b>",
        "not_running": "<b>⚠️ Автоотправка не запущена!</b>",
        "status": (
            "<b>📊 Статус автоотправки</b>\n\n"
            "<b>Состояние:</b> {}\n"
            "<b>Чат:</b> <code>{}</code>\n"
            "<b>Отправлено циклов:</b> {}\n"
            "<b>24ч команд отправлено:</b> {}\n"
            "<b>Пауза между командами:</b> {} сек\n"
            "<b>Пауза между циклами:</b> {} сек"
        ),
        "_cmd_doc_стартпара": "Запустить автоотправку команд",
        "_cmd_doc_стоппара": "Остановить автоотправку команд",
        "_cmd_doc_статус": "Показать статус автоотправки",
        "_cmd_doc_суткоманды": "Принудительно отправить 24-часовые команды сейчас",
        "_cls_doc": "Автоматическая отправка команд игровому боту с настраиваемыми интервалами",
    }
    
    def __init__(self):
        self.config = loader.ModuleConfig(
            loader.ConfigValue(
                "chat_id",
                0,
                "ID чата для отправки команд (0 = не настроено, можно узнать через .id в нужном чате)",
                validator=loader.validators.Integer()
            ),
            loader.ConfigValue(
                "delay_between_commands",
                1.5,
                "Пауза между командами основного цикла (в секундах)",
                validator=loader.validators.Float(minimum=0.5)
            ),
            loader.ConfigValue(
                "delay_between_cycles",
                315,
                "Пауза между основными циклами (в секундах)",
                validator=loader.validators.Integer(minimum=1)
            ),
            loader.ConfigValue(
                "daily_delay",
                86400,
                "Интервал для 24-часовых команд (в секундах, по умолчанию 86400 = 24 часа)",
                validator=loader.validators.Integer(minimum=60)
            ),
            # Основные команды цикла
            loader.ConfigValue(
                "command_1",
                "!завтрак",
                "Команда 1",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "command_2",
                "!мем",
                "Команда 2",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "command_3",
                "!прогулка",
                "Команда 3",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "command_4",
                "!поговорить",
                "Команда 4",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "command_5",
                "!поддержать",
                "Команда 5",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "command_6",
                "!обнять",
                "Команда 6",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "command_7",
                "!поцеловать",
                "Команда 7",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "command_8",
                "!комплимент",
                "Команда 8",
                validator=loader.validators.String()
            ),
            # 24-часовые команды
            loader.ConfigValue(
                "daily_command_1",
                "!искра",
                "24ч команда: !искра",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "daily_command_2",
                "!доходбизнеса",
                "24ч команда: !доходбизнеса",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "daily_command_3",
                "!подарок 30000",
                "24ч команда: !подарок 30000 (отправляется 2 раза с паузой 10 сек)",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "daily_command_4",
                "!ребенок",
                "24ч команда: !ребенок",
                validator=loader.validators.String()
            ),
            loader.ConfigValue(
                "daily_gift_double",
                True,
                "Отправлять !подарок 30000 дважды с паузой 10 секунд",
                validator=loader.validators.Boolean()
            ),
            loader.ConfigValue(
                "daily_gift_delay",
                10,
                "Пауза между двумя отправками !подарок (в секундах)",
                validator=loader.validators.Integer(minimum=1)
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
        self.running = False
        self.task = None
        self.daily_task = None
        self.cycles_count = 0
        self.daily_count = 0
        self.last_daily_time = 0
        
    async def client_ready(self):
        """Вызывается при готовности клиента"""
        pass
    
    def _get_commands(self):
        """Получить список непустых команд основного цикла из конфига"""
        commands = []
        for i in range(1, 9):
            cmd = self.config[f"command_{i}"]
            if cmd and cmd.strip():
                commands.append(cmd.strip())
        return commands
    
    def _get_daily_commands(self):
        """Получить список 24-часовых команд"""
        commands = []
        for i in range(1, 5):
            cmd = self.config[f"daily_command_{i}"]
            if cmd and cmd.strip():
                commands.append(cmd.strip())
        return commands
    
    @loader.command(
        ru_doc="Запустить автоотправку команд"
    )
    async def стартпара(self, message: Message):
        """Запустить автоотправку команд"""
        if not self.config["chat_id"] or self.config["chat_id"] == 0:
            await utils.answer(message, self.strings["no_chat"])
            return
        
        if self.running:
            await utils.answer(message, self.strings["already_running"])
            return
        
        self.running = True
        self.task = asyncio.ensure_future(self._spam_loop())
        self.daily_task = asyncio.ensure_future(self._daily_loop())
        
        await utils.answer(
            message,
            self.strings["started"].format(
                self.config["delay_between_commands"],
                self.config["delay_between_cycles"]
            )
        )
    
    @loader.command(
        ru_doc="Остановить автоотправку команд"
    )
    async def стоппара(self, message: Message):
        """Остановить автоотправку команд"""
        if not self.running:
            await utils.answer(message, self.strings["not_running"])
            return
        
        self.running = False
        if self.task:
            self.task.cancel()
        if self.daily_task:
            self.daily_task.cancel()
        
        await utils.answer(message, self.strings["stopped"])
    
    @loader.command(
        ru_doc="Показать статус автоотправки"
    )
    async def статус(self, message: Message):
        """Показать статус автоотправки"""
        status = "🟢 Запущена" if self.running else "🔴 Остановлена"
        chat_info = str(self.config["chat_id"]) if self.config["chat_id"] and self.config["chat_id"] != 0 else "Не настроен"
        
        # Время до следующей отправки 24-часовых команд
        if self.last_daily_time > 0 and self.running:
            next_daily = self.last_daily_time + self.config["daily_delay"] - time.time()
            if next_daily > 0:
                hours = int(next_daily // 3600)
                minutes = int((next_daily % 3600) // 60)
                daily_info = f"⏳ Следующая через: {hours}ч {minutes}мин"
            else:
                daily_info = "🟢 Скоро будет отправлена"
        else:
            daily_info = "❓ Ещё не отправлялась" if self.running else "⏹ Остановлена"
        
        await utils.answer(
            message,
            self.strings["status"].format(
                status,
                chat_info,
                self.cycles_count,
                self.daily_count,
                self.config["delay_between_commands"],
                self.config["delay_between_cycles"]
            ) + f"\n<b>24ч команды:</b> {daily_info}"
        )
    
    @loader.command(
        ru_doc="Принудительно отправить 24-часовые команды сейчас"
    )
    async def суткоманды(self, message: Message):
        """Отправить 24-часовые команды вручную"""
        if not self.config["chat_id"] or self.config["chat_id"] == 0:
            await utils.answer(message, self.strings["no_chat"])
            return
        
        await utils.answer(message, "<b>🔄 Отправляю 24-часовые команды...</b>")
        await self._send_daily_commands()
        await utils.answer(message, "<b>✅ 24-часовые команды отправлены!</b>")
    
    async def _send_daily_commands(self):
        """Отправить все 24-часовые команды"""
        daily_commands = self._get_daily_commands()
        gift_command = self.config["daily_command_3"].strip()
        send_gift_double = self.config["daily_gift_double"]
        gift_delay = self.config["daily_gift_delay"]
        
        for cmd in daily_commands:
            if not self.running and self.task is not None:
                break
            
            # Проверяем, является ли команда подарком
            if cmd == gift_command and send_gift_double:
                # Отправляем подарок дважды с паузой
                await self._client.send_message(self.config["chat_id"], cmd)
                await asyncio.sleep(gift_delay)
                await self._client.send_message(self.config["chat_id"], cmd)
            else:
                await self._client.send_message(self.config["chat_id"], cmd)
                await asyncio.sleep(1.5)  # Небольшая пауза между разными daily командами
        
        self.daily_count += 1
        self.last_daily_time = time.time()
    
    async def _spam_loop(self):
        """Основной цикл отправки команд"""
        commands = self._get_commands()
        
        if not commands:
            self.running = False
            return
        
        while self.running:
            try:
                for command in commands:
                    if not self.running:
                        break
                    
                    await self._client.send_message(
                        self.config["chat_id"],
                        command
                    )
                    await asyncio.sleep(self.config["delay_between_commands"])
                
                if self.running:
                    self.cycles_count += 1
                    await asyncio.sleep(self.config["delay_between_cycles"])
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                await asyncio.sleep(5)
                continue
        
        self.running = False
    
    async def _daily_loop(self):
        """Цикл отправки 24-часовых команд"""
        daily_commands = self._get_daily_commands()
        
        if not daily_commands:
            return
        
        # Ждём 10 секунд после запуска перед первой отправкой
        await asyncio.sleep(10)
        
        while self.running:
            try:
                await self._send_daily_commands()
                
                # Ждём указанный интервал
                await asyncio.sleep(self.config["daily_delay"])
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                await asyncio.sleep(60)
                continue
    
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
            "стартпара": self.стартпара,
            "стоппара": self.стоппара,
            "статус": self.статус,
            "суткоманды": self.суткоманды,
        }
        handler = handlers.get(parts[0].lower())
        if handler:
            await handler(message)

    async def on_unload(self):
        """Вызывается при выгрузке модуля"""
        self.running = False
        if self.task:
            self.task.cancel()
        if self.daily_task:
            self.daily_task.cancel()