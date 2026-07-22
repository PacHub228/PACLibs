<div align="center">

# 🧰 PACLibs

**Инструмент (API) для разработки плагинов [exteraGram](https://exteragram.app/)**

Пиши плагины в пару строк вместо больших блоков boilerplate-кода.

![version](https://img.shields.io/badge/version-1.0.0-blueviolet)
![exteraGram](https://img.shields.io/badge/exteraGram-%3E%3D12.5.1-ff6600)
![license](https://img.shields.io/badge/license-MIT-green)

</div>

---

## 📌 Что это

PACLibs — это **библиотека-инструмент**, а не устанавливаемый плагин. Это набор готовых хелперов (API) поверх SDK exteraGram: хуки Java-методов, команды в чате, удаление сообщений, локальная верификация, снятие `FLAG_SECURE`, хранилище и всплывашки.

Всё завёрнуто в `try/except` и логируется, чтобы ошибка в хелпере не роняла твой плагин.

## 🚀 Как подключить

### Способ 1 (рекомендуется): по ссылке

Скопируй этот блок в начало своего плагина — он сам скачает PACLibs по ссылке и подключит. Файл рядом класть не нужно:

```python
# --- PACLibs loader (подключение по ссылке) ---
# Качаем в отдельном потоке: иначе Android кидает NetworkOnMainThreadException.
import sys, types, threading, urllib.request
if "paclibs" not in sys.modules:
    _box = {}
    def _dl():
        try:
            _box["src"] = urllib.request.urlopen(
                "https://raw.githubusercontent.com/PacHub228/PACLibs/master/paclibs.py",
                timeout=20).read().decode("utf-8")
        except Exception as e:
            _box["err"] = e
    _t = threading.Thread(target=_dl); _t.start(); _t.join(25)
    if "src" not in _box:
        raise RuntimeError("PACLibs load failed: %r" % _box.get("err"))
    _m = types.ModuleType("paclibs")
    exec(compile(_box["src"], "paclibs.py", "exec"), _m.__dict__)
    sys.modules["paclibs"] = _m
# --- конец loader ---

from paclibs import PAC
```

Библиотека скачивается один раз за сессию: первый плагин её подгружает, остальные переиспользуют уже загруженный модуль из `sys.modules`. Нужен интернет при первом запуске.

> ⚠️ Скачивание вынесено в отдельный поток намеренно. Если сделать `urlopen` прямо в главном потоке загрузки плагина, Android бросит `NetworkOnMainThreadException` и плагин не установится.

### Способ 2: файлом рядом

Скачай [`paclibs.py`](paclibs.py), положи рядом со своим плагином и просто импортируй:

```python
from paclibs import PAC
```

> В отличие от плагинов, PACLibs сам ничего не делает и не появляется в списке плагинов — это только код-API, который ты используешь при разработке.

## ✨ Пример: весь плагин в 3 строки

Плагин «разрешить скриншоты в защищённых чатах»:

```python
from base_plugin import BasePlugin
from paclibs import PAC

class AllowScreenshotsPlugin(BasePlugin):
    def on_plugin_load(self):
        PAC.allow_screenshots(self)
```

## 📖 API

### Хуки Java-методов

Без своего класса `MethodHook` — просто передай `before`/`after`:

```python
PAC.hook(self, "org.telegram.ui.ChatActivity", "onResume",
         after=lambda param: PAC.info("Чат открыт"))
```

### Команды в чате

```python
cmds = PAC.Commands()

@cmds.on(".ping")
def _(params):
    PAC.info("pong")

def on_send_message_hook(self, account, params):
    return cmds.process(params)   # сама команда не отправляется
```

### Удаление сообщений

```python
PAC.delete_message(msg_id, dialog_id, revoke=False)  # revoke=True — у всех
```

### Локальная верификация (синяя галочка только у себя)

```python
PAC.force_verified_user(user_id, True)
PAC.force_verified_chat(chat_id, True)
# или прямо на объекте:
PAC.set_local_verified(user, True)
```

### Скриншоты (снятие FLAG_SECURE)

```python
PAC.allow_screenshots(self)      # один вызов в on_plugin_load
PAC.clear_window_secure()        # снять флаг с текущего окна вручную
```

### id чатов и сообщений

```python
did = PAC.dialog_id_of(message_object)      # из MessageObject / TLRPC.Message
did = PAC.dialog_id_from_peer(peer)         # из TLRPC.Peer
```

### Хранилище (json в настройках плагина)

```python
s = PAC.load_set(self, "my_key")   # -> set[int]
s.add(123)
PAC.save_set(self, "my_key", s)
```

### Всплывашки

```python
PAC.info("текст")
PAC.success("готово")
PAC.error("ошибка")
```

### UI настроек

Компоненты ре-экспортируются, отдельный импорт не нужен:

```python
from paclibs import Header, Switch, Input, Text, Divider
```

## 🧩 Примеры

В папке [`examples/`](examples):

- [`allow_screenshots_url.plugin`](examples/allow_screenshots_url.plugin) — разрешить скриншоты, PACLibs **по ссылке** (файл рядом не нужен).
- [`allow_screenshots.plugin`](examples/allow_screenshots.plugin) — то же, но с `paclibs.py` рядом (3 строки).
- [`shadow_delete.plugin`](examples/shadow_delete.plugin) — теневое удаление сообщений чата (команды + хранилище + удаление).

## 📄 Лицензия

MIT © [@pacperlar](https://t.me/pacperlar)
