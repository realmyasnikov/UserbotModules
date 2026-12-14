# meta developer: @your_username
# meta pic: https://img.icons8.com/emoji/48/money-bag-emoji.png
# meta banner: https://via.placeholder.com/300x100.png?text=Game+Stats

import re
import asyncio
import json
import os
from datetime import datetime, time, timedelta
from hikkatl.types import Message
from .. import loader, utils

@loader.tds
class GameStatsMod(loader.Module):
    """Сбор статистики грабежей, лечения, патруля и работы из чат-бота"""
    
    strings = {"name": "GameStats"}
    
    def __init__(self):
        self.config = loader.ModuleConfig(
            loader.ConfigValue(
                "bot_id",
                "0",
                "ID чат-бота, чьи сообщения отслеживать (0 - все)",
                validator=loader.validators.String()
            )
        )
        
        self._empty_category = lambda: {
            "grab": {"money": 0, "power": 0, "boxes": 0, "count": 0},
            "heal": {"money": 0, "boxes": 0, "count": 0},
            "patrol": {"money": 0, "power": 0, "count": 0},
            "work": {"money": 0, "boxes": 0, "xp": 0, "count": 0}
        }
        
        self.stats = {
            "day": self._empty_category(),
            "week": self._empty_category(),
            "month": self._empty_category(),
            "total": self._empty_category()
        }
        
        self.stats_start_date = None
        self.day_counter = 0
        self.reset_task = None
        self.reset_time = None
    
    async def client_ready(self, client, db):
        self.client = client
        self.db = db
        
        saved = self.db.get("GameStats", "stats", {})
        if saved:
            for period in ["day", "week", "month", "total"]:
                if period in saved:
                    self.stats[period] = {
                        "grab": saved[period].get("grab", {"money": 0, "power": 0, "boxes": 0, "count": 0}),
                        "heal": saved[period].get("heal", {"money": 0, "boxes": 0, "count": 0}),
                        "patrol": saved[period].get("patrol", {"money": 0, "power": 0, "count": 0}),
                        "work": saved[period].get("work", {"money": 0, "boxes": 0, "xp": 0, "count": 0})
                    }
        
        self.stats_start_date = self.db.get("GameStats", "stats_start_date", None)
        self.day_counter = self.db.get("GameStats", "day_counter", 0)
        
        reset_time_str = self.db.get("GameStats", "reset_time", None)
        if reset_time_str:
            try:
                h, m = reset_time_str.split(":")
                self.reset_time = time(int(h), int(m))
                self._start_reset_timer()
            except (ValueError, TypeError):
                self.reset_time = None
    
    def _get_bot_id(self):
        val = self.config["bot_id"].strip()
        if val == "0" or val == "":
            return None
        try:
            return int(val)
        except ValueError:
            return None
    
    def _save_stats(self):
        self.db.set("GameStats", "stats", self.stats)
        if self.stats_start_date:
            self.db.set("GameStats", "stats_start_date", self.stats_start_date)
        self.db.set("GameStats", "day_counter", self.day_counter)
    
    def _start_reset_timer(self):
        if self.reset_task:
            self.reset_task.cancel()
        
        if self.reset_time:
            self.reset_task = asyncio.ensure_future(self._auto_reset_day())
    
    async def _send_report(self, period_key: str, period_name: str):
        """Отправляет отчёт в избранное"""
        report = self._format_stats(period_key, period_name)
        if report is None:
            return
        
        try:
            await self.client.send_message("me", report)
        except Exception:
            pass
    
    async def _auto_reset_day(self):
        while self.reset_time:
            now = datetime.now()
            target = now.replace(hour=self.reset_time.hour, minute=self.reset_time.minute, second=0, microsecond=0)
            
            if target <= now:
                target = target + timedelta(days=1)
            
            seconds_until = (target - now).total_seconds()
            
            try:
                await asyncio.sleep(seconds_until)
                
                # Отправляем отчёт за день
                await self._send_report("day", "день")
                
                # Сброс дня
                self.stats["day"] = self._empty_category()
                
                self.day_counter += 1
                
                # Сброс недели
                if self.day_counter % 7 == 0:
                    await self._send_report("week", f"неделя · день 7/7")
                    self.stats["week"] = self._empty_category()
                
                # Сброс месяца
                if self.day_counter % 30 == 0:
                    await self._send_report("month", f"месяц · день 30/30")
                    self.stats["month"] = self._empty_category()
                
                self._save_stats()
            except asyncio.CancelledError:
                break
    
    def _get_week_day(self):
        return (self.day_counter % 7) + 1
    
    def _get_month_day(self):
        return (self.day_counter % 30) + 1
    
    def _add_to_all_periods(self, category, field, value):
        for period in ["day", "week", "month", "total"]:
            self.stats[period][category][field] += value
    
    @loader.watcher(only_messages=True)
    async def watcher(self, message: Message):
        bot_id = self._get_bot_id()
        if bot_id is not None and message.sender_id != bot_id:
            return
        
        text = message.raw_text or ""
        
        is_grab = "Удачный грабёж!" in text or "удачный грабёж" in text.lower()
        is_heal = "Вы успешно вылечили" in text
        is_patrol = "Вы успешно защитили магазин" in text
        is_work_v1 = "✅ Работа завершена!" in text
        is_work_v2 = "🧱 Работа:" in text
        
        if not is_grab and not is_heal and not is_patrol and not is_work_v1 and not is_work_v2:
            return
        
        if not self.stats_start_date:
            self.stats_start_date = datetime.now().strftime("%d.%m.%Y")
            self.db.set("GameStats", "stats_start_date", self.stats_start_date)
        
        if is_grab:
            self._parse_grab(text)
        elif is_heal:
            self._parse_heal(text)
        elif is_patrol:
            self._parse_patrol(text)
        elif is_work_v1:
            self._parse_work_v1(text)
        elif is_work_v2:
            self._parse_work_v2(text)
        
        self._save_stats()
    
    def _parse_grab(self, text: str):
        money = re.search(r'💵\s*\+\s*(\d+)', text)
        power = re.search(r'👊\s*\+\s*(\d+)', text)
        boxes = re.search(r'📦\s*\+\s*(\d+)', text)
        
        if not (money and power and boxes):
            return
        
        self._add_to_all_periods("grab", "money", int(money.group(1)))
        self._add_to_all_periods("grab", "power", int(power.group(1)))
        self._add_to_all_periods("grab", "boxes", int(boxes.group(1)))
        self._add_to_all_periods("grab", "count", 1)
    
    def _parse_heal(self, text: str):
        money = re.search(r'💵\s*([\d\s]+)\s*монет', text)
        boxes = re.search(r'📦\s*Материалы:\s*(\d+)', text)
        
        if not (money and boxes):
            return
        
        self._add_to_all_periods("heal", "money", int(money.group(1).replace(" ", "")))
        self._add_to_all_periods("heal", "boxes", int(boxes.group(1)))
        self._add_to_all_periods("heal", "count", 1)
    
    def _parse_patrol(self, text: str):
        money = re.search(r'💵\s*([\d\s]+)\s*монет', text)
        power = re.search(r'👊\s*([\d\s]+)\s*опыта', text)
        
        if not (money and power):
            return
        
        self._add_to_all_periods("patrol", "money", int(money.group(1).replace(" ", "")))
        self._add_to_all_periods("patrol", "power", int(power.group(1).replace(" ", "")))
        self._add_to_all_periods("patrol", "count", 1)
    
    def _parse_work_v1(self, text: str):
        money = re.search(r'💵\s*Деньги:\s*\+\s*(\d+)', text)
        boxes = re.search(r'📦\s*Материалы:\s*\+\s*(\d+)', text)
        xp = re.search(r'🛠\s*Производственный XP:\s*\+\s*(\d+)', text)
        
        if not (money and boxes and xp):
            return
        
        self._add_to_all_periods("work", "money", int(money.group(1)))
        self._add_to_all_periods("work", "boxes", int(boxes.group(1)))
        self._add_to_all_periods("work", "xp", int(xp.group(1)))
        self._add_to_all_periods("work", "count", 1)
    
    def _parse_work_v2(self, text: str):
        money = re.search(r'\+(\d+)\s*💵', text)
        boxes = re.search(r'\+(\d+)\s*📦', text)
        xp = re.search(r'\+(\d+)\s*🛠\s*XP', text)
        
        if not (money and boxes and xp):
            return
        
        self._add_to_all_periods("work", "money", int(money.group(1)))
        self._add_to_all_periods("work", "boxes", int(boxes.group(1)))
        self._add_to_all_periods("work", "xp", int(xp.group(1)))
        self._add_to_all_periods("work", "count", 1)
    
    def _get_total_actions(self, period):
        s = self.stats[period]
        return s["grab"]["count"] + s["heal"]["count"] + s["patrol"]["count"] + s["work"]["count"]
    
    def _format_stats(self, period_key: str, period_name: str):
        if self._get_total_actions(period_key) == 0:
            return None
        
        s = self.stats[period_key]
        grab, heal, patrol, work = s["grab"], s["heal"], s["patrol"], s["work"]
        
        total_money = grab["money"] + heal["money"] + patrol["money"] + work["money"]
        total_boxes = grab["boxes"] + heal["boxes"] + work["boxes"]
        total_power = grab["power"] + patrol["power"]
        total_xp = work["xp"]
        total_actions = self._get_total_actions(period_key)
        
        if period_key == "week":
            title = f"<b>📊 Общая статистика {period_name} · день {self._get_week_day()}/7</b>"
        elif period_key == "month":
            title = f"<b>📊 Общая статистика {period_name} · день {self._get_month_day()}/30</b>"
        elif period_key == "day":
            title = f"<b>📊 Общая статистика {period_name}</b>"
        else:
            title = f"<b>📊 Общая статистика</b>"
        
        lines = [title]
        
        if period_key == "total" and self.stats_start_date:
            lines.append(f"📅 Начало: {self.stats_start_date}")
        
        lines.extend([
            "",
            f"Грабёж: 💵 {grab['money']} | 👊 {grab['power']} | 📦 {grab['boxes']} | 🔄 {grab['count']}",
            f"Лечение: 💵 {heal['money']} | 📦 {heal['boxes']} | 🔄 {heal['count']}",
            f"Патруль: 💵 {patrol['money']} | 👊 {patrol['power']} | 🔄 {patrol['count']}",
            f"Работа: 💵 {work['money']} | 📦 {work['boxes']} | 🛠 {work['xp']} | 🔄 {work['count']}",
            "",
            f"💰 Всего монет: {total_money}",
            f"📦 Всего материалов: {total_boxes}",
            f"👊 Всего опыта: {total_power}",
            f"🛠 Всего п.опыта: {total_xp}",
            f"📋 Всего действий: {total_actions}"
        ])
        
        return "\n".join(lines)
    
    @loader.command(ru_doc="Показать статистику за день. .статсв о — общая, .статсв н — неделя, .статсв м — месяц")
    async def статсв(self, message: Message):
        args = utils.get_args_raw(message).strip().lower()
        
        period_map = {
            "н": ("week", "неделя"),
            "м": ("month", "месяц"),
            "о": ("total", "")
        }
        
        if args in period_map:
            key, name = period_map[args]
        else:
            key, name = "day", "день"
        
        response = self._format_stats(key, name)
        
        if response is None:
            await utils.answer(message, "❌ Нет данных.")
            return
        
        await utils.answer(message, response)
    
    @loader.command(ru_doc="Сбросить статистику")
    async def статсвресет(self, message: Message):
        self.stats = {
            "day": self._empty_category(),
            "week": self._empty_category(),
            "month": self._empty_category(),
            "total": self._empty_category()
        }
        self.stats_start_date = None
        self.day_counter = 0
        self.db.set("GameStats", "stats_start_date", None)
        self.db.set("GameStats", "day_counter", 0)
        self._save_stats()
        await utils.answer(message, "✅ Вся статистика сброшена.")
    
    @loader.command(ru_doc="Задать время ежедневного сброса: .статсввремя <ЧЧ:ММ>")
    async def статсввремя(self, message: Message):
        args = utils.get_args_raw(message).strip()
        
        if not args:
            await utils.answer(
                message,
                "❌ Укажите время.\n"
                "Пример: <code>.статсввремя 22:00</code>\n"
                "Для отключения: <code>.статсввремя 0</code>"
            )
            return
        
        if args == "0":
            self.reset_time = None
            if self.reset_task:
                self.reset_task.cancel()
                self.reset_task = None
            self.db.set("GameStats", "reset_time", None)
            await utils.answer(message, "✅ Автосброс отключён.")
            return
        
        match = re.match(r'^(\d{1,2}):(\d{2})$', args)
        if not match:
            await utils.answer(message, "❌ Неверный формат. Используйте ЧЧ:ММ.\nПример: <code>.статсввремя 22:00</code>")
            return
        
        h, m = int(match.group(1)), int(match.group(2))
        
        if h < 0 or h > 23 or m < 0 or m > 59:
            await utils.answer(message, "❌ Часы: 0-23, минуты: 0-59.")
            return
        
        self.reset_time = time(h, m)
        self._start_reset_timer()
        self.db.set("GameStats", "reset_time", f"{h}:{m:02d}")
        await utils.answer(
            message,
            f"✅ Сброс в <b>{h:02d}:{m:02d}</b>:\n"
            f"• День — каждые 24ч\n"
            f"• Неделя — каждые 7 дней\n"
            f"• Месяц — каждые 30 дней\n"
            f"• Общая — не сбрасывается\n"
            f"• Отчёты уходят в Избранное"
        )
    
    @loader.command(ru_doc="Бэкап статистики в файл")
    async def статсвбк(self, message: Message):
        reset_time_str = f"{self.reset_time.hour}:{self.reset_time.minute:02d}" if self.reset_time else None
        
        backup = {
            "stats": self.stats,
            "stats_start_date": self.stats_start_date,
            "day_counter": self.day_counter,
            "reset_time": reset_time_str,
            "timestamp": datetime.now().isoformat()
        }
        
        file_path = "statsbackup.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(backup, f, ensure_ascii=False, indent=2)
        
        await message.respond("✅ Бэкап сохранён.", file=file_path)
        os.remove(file_path)
    
    @loader.command(ru_doc="Восстановить статистику из файла бэкапа")
    async def статсввс(self, message: Message):
        reply = await message.get_reply_message()
        
        if not reply or not reply.file:
            await utils.answer(message, "❌ Ответьте на сообщение с файлом бэкапа.")
            return
        
        file_path = await reply.download_media()
        
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                backup = json.load(f)
            
            saved_stats = backup.get("stats", {})
            for period in ["day", "week", "month", "total"]:
                if period in saved_stats:
                    self.stats[period] = {
                        "grab": saved_stats[period].get("grab", {"money": 0, "power": 0, "boxes": 0, "count": 0}),
                        "heal": saved_stats[period].get("heal", {"money": 0, "boxes": 0, "count": 0}),
                        "patrol": saved_stats[period].get("patrol", {"money": 0, "power": 0, "count": 0}),
                        "work": saved_stats[period].get("work", {"money": 0, "boxes": 0, "xp": 0, "count": 0})
                    }
            
            self.stats_start_date = backup.get("stats_start_date", None)
            self.day_counter = backup.get("day_counter", 0)
            self.db.set("GameStats", "stats_start_date", self.stats_start_date)
            self.db.set("GameStats", "day_counter", self.day_counter)
            
            reset_time_str = backup.get("reset_time", None)
            if reset_time_str:
                try:
                    h, m = reset_time_str.split(":")
                    self.reset_time = time(int(h), int(m))
                    self._start_reset_timer()
                    self.db.set("GameStats", "reset_time", reset_time_str)
                except (ValueError, TypeError):
                    self.reset_time = None
                    self.db.set("GameStats", "reset_time", None)
            else:
                self.reset_time = None
                self.db.set("GameStats", "reset_time", None)
            
            self._save_stats()
            
            ts = backup.get("timestamp", "неизвестно")
            await utils.answer(message, f"✅ Статистика восстановлена.\n📅 Дата бэкапа: {ts}")
        except json.JSONDecodeError:
            await utils.answer(message, "❌ Файл повреждён или не является бэкапом.")
        except Exception as e:
            await utils.answer(message, f"❌ Ошибка: {e}")
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)