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

### Способ 1 (самый безопасный): файлом рядом

Скачай [`paclibs.py`](paclibs.py), положи рядом со своим плагином и просто импортируй:

```python
from paclibs import PAC
```

Никакой сети и `exec` внешнего кода — для публикации в сторах это самый чистый вариант.

### Способ 2: по ссылке с проверкой целостности

Скопируй этот блок в начало плагина — он скачает PACLibs с **конкретного коммита** и выполнит только если **SHA-256 совпал**. Файл рядом класть не нужно:

```python
# --- PACLibs secure loader (по ссылке, с проверкой целостности) ---
import sys, types, threading, hashlib, ssl, urllib.request

_PACLIBS_URL = ("https://raw.githubusercontent.com/PacHub228/PACLibs/"
                "a60fdaab8e88587f85727098c23efb628e8c25fe/paclibs.py")
_PACLIBS_SHA256 = "d9670f98531112ecd8206481c984216f7e178a59bb0194d23331d4cd0806ab39"

if "paclibs" not in sys.modules:
    _box = {}
    def _dl():
        try:
            ctx = ssl.create_default_context()
            req = urllib.request.Request(_PACLIBS_URL, headers={"User-Agent": "paclibs"})
            _box["data"] = urllib.request.urlopen(req, timeout=20, context=ctx).read()
        except Exception as e:
            _box["err"] = e
    _t = threading.Thread(target=_dl); _t.start(); _t.join(25)
    if "data" not in _box:
        raise RuntimeError("PACLibs: ошибка загрузки: %r" % _box.get("err"))
    if hashlib.sha256(_box["data"]).hexdigest() != _PACLIBS_SHA256:
        raise RuntimeError("PACLibs: проверка целостности не пройдена — код НЕ выполнен")
    _m = types.ModuleType("paclibs")
    exec(compile(_box["data"].decode("utf-8"), "paclibs.py", "exec"), _m.__dict__)
    sys.modules["paclibs"] = _m
# --- конец loader ---

from paclibs import PAC
```

Библиотека скачивается один раз за сессию: первый плагин её подгружает, остальные переиспользуют модуль из `sys.modules`. Нужен интернет при первом запуске.

## 🔒 Безопасность

Способ 2 загружает и исполняет код по сети, поэтому сделан с защитой:

| Риск | Как закрыт |
|------|-----------|
| Подмена кода в репозитории (ветка `master`) | URL привязан к **неизменяемому коммиту**, а не к ветке |
| Нарушение целостности / MITM | **SHA-256** скачанного кода сверяется с зашитым; при несовпадении `exec` не выполняется |
| Поддельный сертификат | SSL проверяется явно через `ssl.create_default_context()` |
| Блокировка загрузки плагина | Скачивание в отдельном потоке (иначе `NetworkOnMainThreadException`) |

Даже так это **выполнение удалённого кода** — если тебе нужна максимальная строгость (или требование стора), используй **Способ 1** (файлом рядом), без сети.

### Как обновить библиотеку при Способе 2

1. Внеси изменения в `paclibs.py`, закоммить и запушь.
2. Возьми новый коммит и хеш:
   ```bash
   SHA=$(git rev-parse HEAD)
   curl -sSL "https://raw.githubusercontent.com/PacHub228/PACLibs/$SHA/paclibs.py" | sha256sum
   ```
3. Подставь новый коммит в URL и новый хеш в `_PACLIBS_SHA256`.

> Плагин не появляется в списке плагинов и сам ничего не делает — это только код-API для разработки.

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
