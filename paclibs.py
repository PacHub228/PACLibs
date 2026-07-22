"""
PACLibs — набор хелперов (API) для разработки плагинов exteraGram.

Это НЕ плагин, а библиотека-инструмент. Подключай её к своему плагину
(положи paclibs.py рядом и импортируй) и пиши коротко:

    from paclibs import PAC, Commands, hook

Весь публичный API — ниже. Каждый хелпер завёрнут в try/except и
логируется, чтобы ошибка внутри не роняла твой плагин.

Работает только в рантайме exteraGram (импорты base_plugin / ui / java
доступны там). Вне клиента модуль не предназначен для запуска.
"""

__version__ = "1.0.0"
__author__ = "@pacperlar"

from typing import Any, Callable, List, Optional

from base_plugin import BasePlugin, HookResult, HookStrategy, MethodHook
from hook_utils import find_class
from client_utils import get_messages_controller, get_last_fragment
from android_utils import run_on_ui_thread

# Ре-экспорт UI-компонентов, чтобы плагину не тянуть их отдельно
from ui.settings import Header, Switch, Input, Text, Divider  # noqa: F401
from ui.bulletin import BulletinHelper

FLAG_SECURE = 0x2000  # WindowManager.LayoutParams.FLAG_SECURE


def _log(msg: str):
    try:
        print(f"[PACLibs] {msg}")
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────
# Универсальный хук: before/after-колбэки без своего класса MethodHook
# ─────────────────────────────────────────────────────────────

class _FuncHook(MethodHook):
    def __init__(self, before: Optional[Callable] = None, after: Optional[Callable] = None):
        self._before = before
        self._after = after

    def before_hooked_method(self, param):
        if self._before is None:
            return
        try:
            self._before(param)
        except Exception as e:
            _log(f"before hook error: {e}")

    def after_hooked_method(self, param):
        if self._after is None:
            return
        try:
            self._after(param)
        except Exception as e:
            _log(f"after hook error: {e}")


def hook(plugin: BasePlugin, class_name: str, method_name: str,
         before: Optional[Callable] = None, after: Optional[Callable] = None) -> list:
    """
    Хукает метод Java-класса. Возвращает список хендлов.

        hook(self, "org.telegram.ui.ChatActivity", "onResume", after=lambda p: ...)
    """
    handles = []
    try:
        cls = find_class(class_name)
        if cls is None:
            _log(f"class not found: {class_name}")
            return handles
        r = plugin.hook_all_methods(cls, method_name, _FuncHook(before, after))
        if r:
            handles.extend(r)
    except Exception as e:
        _log(f"hook {class_name}.{method_name}: {e}")
    return handles


# ─────────────────────────────────────────────────────────────
# Bulletin (всплывашки)
# ─────────────────────────────────────────────────────────────

def info(text: str):
    try:
        BulletinHelper.show_info(text)
    except Exception:
        pass


def success(text: str):
    try:
        BulletinHelper.show_success(text)
    except Exception:
        pass


def error(text: str):
    try:
        BulletinHelper.show_error(text)
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────
# Работа с id чатов / сообщений
# ─────────────────────────────────────────────────────────────

def dialog_id_of(msg_obj) -> Optional[int]:
    """dialog_id из MessageObject или TLRPC.Message."""
    try:
        did = msg_obj.getDialogId()
        if did:
            return int(did)
    except Exception:
        pass
    owner = getattr(msg_obj, "messageOwner", None) or msg_obj
    try:
        did = getattr(owner, "dialog_id", None)
        if did:
            return int(did)
    except Exception:
        pass
    return dialog_id_from_peer(getattr(owner, "peer_id", None))


def dialog_id_from_peer(peer) -> Optional[int]:
    """Считает dialog_id из TLRPC.Peer (user/chat/channel)."""
    if peer is None:
        return None
    try:
        uid = int(getattr(peer, "user_id", 0) or 0)
        if uid:
            return uid
        cid = int(getattr(peer, "chat_id", 0) or 0)
        if cid:
            return -cid
        chan = int(getattr(peer, "channel_id", 0) or 0)
        if chan:
            return -1000000000000 - chan
    except Exception:
        return None
    return None


# ─────────────────────────────────────────────────────────────
# Удаление сообщений
# ─────────────────────────────────────────────────────────────

def delete_message(msg_id: int, dialog_id: int, revoke: bool = False):
    """
    Удаляет сообщение. revoke=False — только у себя, revoke=True — у всех.

        delete_message(msg.id, dialog_id, revoke=False)
    """
    try:
        from java.lang import Integer
        from java.util import ArrayList
        ids = ArrayList()
        ids.add(Integer(int(msg_id)))
        get_messages_controller().deleteMessages(
            ids, None, None, int(dialog_id), 0, bool(revoke), 0
        )
    except Exception as e:
        _log(f"delete_message: {e}")


# ─────────────────────────────────────────────────────────────
# Локальная верификация (синяя галочка только у себя)
# ─────────────────────────────────────────────────────────────

def set_local_verified(obj, value: bool = True):
    """Ставит/снимает флаг verified у TLRPC.User или TLRPC.Chat."""
    try:
        obj.verified = bool(value)
    except Exception as e:
        _log(f"set_local_verified: {e}")


def force_verified_user(user_id: int, value: bool = True):
    try:
        from java.lang import Long
        u = get_messages_controller().getUser(Long(int(user_id)))
        if u is not None:
            set_local_verified(u, value)
    except Exception as e:
        _log(f"force_verified_user: {e}")


def force_verified_chat(chat_id: int, value: bool = True):
    try:
        from java.lang import Long
        c = get_messages_controller().getChat(Long(int(chat_id)))
        if c is not None:
            set_local_verified(c, value)
    except Exception as e:
        _log(f"force_verified_chat: {e}")


# ─────────────────────────────────────────────────────────────
# Скриншоты: снятие FLAG_SECURE в защищённых чатах
# ─────────────────────────────────────────────────────────────

def allow_screenshots(plugin: BasePlugin) -> list:
    """
    Разрешает скриншоты (снимает FLAG_SECURE). Возвращает хендлы хуков.
    Вызови один раз в on_plugin_load:

        def on_plugin_load(self):
            allow_screenshots(self)
    """
    handles = []

    def _strip_secure_setflags(param):
        args = param.args
        if args and len(args) >= 2:
            from java.lang import Integer
            flags, mask = int(args[0]), int(args[1])
            if (flags & FLAG_SECURE) or (mask & FLAG_SECURE):
                args[0] = Integer(flags & ~FLAG_SECURE)
                args[1] = Integer(mask & ~FLAG_SECURE)

    def _strip_secure_addflags(param):
        args = param.args
        if args and len(args) >= 1:
            from java.lang import Integer
            flags = int(args[0])
            if flags & FLAG_SECURE:
                args[0] = Integer(flags & ~FLAG_SECURE)

    def _force_false(param):
        args = param.args
        if not args:
            return
        from java.lang import Boolean
        for i in range(len(args)):
            a = args[i]
            if isinstance(a, bool) or (a is not None and a.__class__.__name__ == "Boolean"):
                args[i] = Boolean(False)

    handles += hook(plugin, "org.telegram.messenger.AndroidUtilities",
                    "setFlagSecure", before=_force_false)
    handles += hook(plugin, "com.android.internal.policy.PhoneWindow",
                    "setFlags", before=_strip_secure_setflags)
    handles += hook(plugin, "com.android.internal.policy.PhoneWindow",
                    "addFlags", before=_strip_secure_addflags)
    handles += hook(plugin, "org.telegram.ui.ChatActivity",
                    "onResume", after=lambda p: clear_window_secure())
    clear_window_secure()
    return handles


def clear_window_secure():
    """Снимает FLAG_SECURE с текущего окна."""
    def do():
        try:
            frag = get_last_fragment()
            act = frag.getParentActivity() if frag is not None else None
            if act is not None:
                act.getWindow().clearFlags(FLAG_SECURE)
        except Exception:
            pass
    run_on_ui_thread(do)


# ─────────────────────────────────────────────────────────────
# Команды в чате (.cmd)
# ─────────────────────────────────────────────────────────────

class Commands:
    """
    Простой роутер команд для on_send_message_hook.

        cmds = Commands()

        @cmds.on(".ping")
        def _(params):
            info("pong")

        def on_send_message_hook(self, account, params):
            return cmds.process(params)
    """

    def __init__(self, cancel: bool = True):
        self._map = {}
        self._cancel = cancel

    def on(self, cmd: str):
        def deco(func):
            self._map[cmd.strip().lower()] = func
            return func
        return deco

    def add(self, cmd: str, func: Callable):
        self._map[cmd.strip().lower()] = func

    def process(self, params) -> HookResult:
        text = getattr(params, "message", None)
        if not isinstance(text, str):
            return HookResult()
        func = self._map.get(text.strip().lower())
        if func is None:
            return HookResult()
        try:
            func(params)
        except Exception as e:
            _log(f"command error: {e}")
        if self._cancel:
            return HookResult(strategy=HookStrategy.CANCEL)
        return HookResult()


# ─────────────────────────────────────────────────────────────
# Хранилище (json в настройках плагина)
# ─────────────────────────────────────────────────────────────

def load_set(plugin: BasePlugin, key: str) -> set:
    import json
    try:
        return set(int(x) for x in json.loads(plugin.get_setting(key, "[]")))
    except Exception:
        return set()


def save_set(plugin: BasePlugin, key: str, value) -> None:
    import json
    try:
        plugin.set_setting(key, json.dumps(list(value)), reload_settings=True)
    except Exception as e:
        _log(f"save_set: {e}")


# ─────────────────────────────────────────────────────────────
# Фасад PAC — весь API в одном месте
# ─────────────────────────────────────────────────────────────

class PAC:
    # хуки
    hook = staticmethod(hook)
    # bulletin
    info = staticmethod(info)
    success = staticmethod(success)
    error = staticmethod(error)
    # id
    dialog_id_of = staticmethod(dialog_id_of)
    dialog_id_from_peer = staticmethod(dialog_id_from_peer)
    # удаление
    delete_message = staticmethod(delete_message)
    # верификация
    set_local_verified = staticmethod(set_local_verified)
    force_verified_user = staticmethod(force_verified_user)
    force_verified_chat = staticmethod(force_verified_chat)
    # скриншоты
    allow_screenshots = staticmethod(allow_screenshots)
    clear_window_secure = staticmethod(clear_window_secure)
    # хранилище
    load_set = staticmethod(load_set)
    save_set = staticmethod(save_set)
    # команды
    Commands = Commands
