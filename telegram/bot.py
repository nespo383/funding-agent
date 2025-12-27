"""
telegram/bot.py
Client Telegram - Fase 4: Alert + Comandi
"""

import ssl
import asyncio
import aiohttp
import certifi
from typing import Optional, Callable, Dict, Any

from config import settings, constants
from utils import logger

log = logger.get_logger("funding_agent.telegram")


class TelegramBot:
    """Client Telegram per alert e comandi"""
    
    def __init__(self):
        self.token = settings.TELEGRAM_BOT_TOKEN
        self.chat_id = settings.TELEGRAM_CHAT_ID
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.ssl_ctx = ssl.create_default_context(cafile=certifi.where())
        self._session: Optional[aiohttp.ClientSession] = None
        self._commands: Dict[str, Callable] = {}
        self._running = False
        self._last_update_id = 0
        
        if self.token and self.chat_id:
            log.info(f"TelegramBot initialized | Chat ID: {self.chat_id}")
        else:
            log.warning("TelegramBot: token o chat_id mancante")
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            connector = aiohttp.TCPConnector(ssl=self.ssl_ctx)
            self._session = aiohttp.ClientSession(connector=connector)
        return self._session
    
    async def close(self):
        self._running = False
        if self._session and not self._session.closed:
            await self._session.close()
    
    # ============================================
    # MESSAGING
    # ============================================
    async def send_message(self, text: str, parse_mode: str = "Markdown") -> bool:
        if not self.token or not self.chat_id:
            log.warning(f"[TG LOCAL] {text}")
            return False
        
        session = await self._get_session()
        url = f"{self.base_url}/sendMessage"
        
        payload = {
            'chat_id': self.chat_id,
            'text': text,
            'parse_mode': parse_mode,
            'disable_web_page_preview': True
        }
        
        try:
            async with session.post(url, json=payload, timeout=20) as resp:
                if resp.status == 200:
                    return True
                else:
                    log.error(f"Telegram error: {resp.status}")
                    return False
        except Exception as e:
            log.error(f"Telegram exception: {e}")
            return False
    
    # ============================================
    # ALERT FORMATTERS
    # ============================================
    async def send_startup_alert(self, mode: str, positions: int):
        """Alert di avvio bot"""
        text = f"""🚀 *FUNDING AGENT v{constants.VERSION} STARTED*

Mode: {mode}
Active Positions: {positions}
Funding Poll: {settings.FUNDING_POLL_INTERVAL}s
Position Check: {settings.POSITION_CHECK_INTERVAL}s

_Bot is now monitoring..._"""
        await self.send_message(text)
    
    async def send_entry_alert(self, coin: str, side: str, price: float, 
                                leverage: float, funding: float, sl: float, tp: float):
        """Alert di entry"""
        emoji = "🟢" if side == "long" else "🔴"
        text = f"""{emoji} *ENTRY {side.upper()}*

Coin: *{coin}*
Price: ${price:.4f}
Leverage: {leverage}x
Funding: {funding*100:+.3f}%/h

SL: ${sl:.4f}
TP: ${tp:.4f}"""
        await self.send_message(text)
    
    async def send_exit_alert(self, coin: str, side: str, reason: str,
                               entry_price: float, exit_price: float,
                               pnl_usd: float, pnl_pct: float):
        """Alert di exit"""
        emoji = "✅" if pnl_usd >= 0 else "❌"
        text = f"""{emoji} *EXIT {side.upper()}*

Coin: *{coin}*
Reason: {reason}

Entry: ${entry_price:.4f}
Exit: ${exit_price:.4f}
PnL: *${pnl_usd:+.2f}* ({pnl_pct:+.1f}%)"""
        await self.send_message(text)
    
    async def send_three_strikes_alert(self):
        """Alert Three-Strikes attivato"""
        text = f"""⚠️ *THREE-STRIKES ACTIVATED*

3 consecutive losses detected.
Safety lock enabled for {settings.SAFETY_LOCK_DAYS} days.
Max leverage reduced to {settings.SAFETY_LOCK_MAX_LEVERAGE}x.

_Trading continues with reduced risk._"""
        await self.send_message(text)
    
    async def send_error_alert(self, error: str):
        """Alert di errore"""
        text = f"""🚨 *ERROR*

{error}

_Check logs for details._"""
        await self.send_message(text)
    
    # ============================================
    # COMMANDS
    # ============================================
    def register_command(self, name: str, handler: Callable):
        """Registra un comando"""
        self._commands[name.lower()] = handler
    
    async def _get_updates(self) -> list:
        """Ottiene nuovi messaggi"""
        if not self.token:
            return []
        
        session = await self._get_session()
        url = f"{self.base_url}/getUpdates"
        
        params = {
            'offset': self._last_update_id + 1,
            'timeout': 5,
            'allowed_updates': ['message']
        }
        
        try:
            async with session.get(url, params=params, timeout=10) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get('result', [])
        except asyncio.TimeoutError:
            pass
        except Exception as e:
            log.error(f"Get updates error: {e}")
        
        return []
    
    async def _process_update(self, update: dict):
        """Processa un update"""
        self._last_update_id = update.get('update_id', self._last_update_id)
        
        message = update.get('message', {})
        text = message.get('text', '')
        chat_id = str(message.get('chat', {}).get('id', ''))
        
        # Verifica che sia dal chat autorizzato
        if chat_id != self.chat_id:
            return
        
        # Parse comando
        if text.startswith('/'):
            parts = text[1:].split()
            cmd = parts[0].lower()
            args = parts[1:] if len(parts) > 1 else []
            
            if cmd in self._commands:
                try:
                    await self._commands[cmd](args)
                except Exception as e:
                    log.error(f"Command error: {e}")
                    await self.send_message(f"❌ Error: {e}")
    
    async def start_polling(self):
        """Avvia polling per comandi"""
        self._running = True
        log.info("Telegram polling started")
        
        while self._running:
            try:
                updates = await self._get_updates()
                for update in updates:
                    await self._process_update(update)
            except Exception as e:
                log.error(f"Polling error: {e}")
            
            await asyncio.sleep(1)
    
    def stop_polling(self):
        """Ferma polling"""
        self._running = False


# ============================================
# SINGLETON
# ============================================
_bot: Optional[TelegramBot] = None

def get_bot() -> TelegramBot:
    global _bot
    if _bot is None:
        _bot = TelegramBot()
    return _bot

async def close_bot():
    global _bot
    if _bot:
        await _bot.close()
        _bot = None


# ============================================
# SHORTCUTS
# ============================================
async def send_message(text: str) -> bool:
    return await get_bot().send_message(text)

async def send_alert(title: str, body: str) -> bool:
    return await get_bot().send_message(f"*{title}*\n\n{body}")
