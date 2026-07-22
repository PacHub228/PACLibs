"""
Защищённый загрузчик PACLibs по ссылке.

Проще всего — скопировать блок-сниппет из README прямо в начало плагина
(он не требует, чтобы loader.py лежал рядом). Этот файл — то же самое,
но оформленное функцией:

    from loader import require
    PAC = require().PAC

Безопасность:
  * URL привязан к конкретному коммиту (неизменяем) — подмена ветки не сработает.
  * SHA-256 скачанного кода сверяется с зашитым хешом; при несовпадении exec НЕ выполняется.
  * SSL-сертификат проверяется явно.
  * Загрузка в отдельном потоке (иначе NetworkOnMainThreadException).

Обновление либы: подними коммит в PACLIBS_URL и хеш в PACLIBS_SHA256.
"""

import sys
import types
import threading
import hashlib
import ssl
import urllib.request

# Пин к неизменяемому коммиту + хеш загружаемого paclibs.py
PACLIBS_COMMIT = "a60fdaab8e88587f85727098c23efb628e8c25fe"
PACLIBS_URL = f"https://raw.githubusercontent.com/PacHub228/PACLibs/{PACLIBS_COMMIT}/paclibs.py"
PACLIBS_SHA256 = "d9670f98531112ecd8206481c984216f7e178a59bb0194d23331d4cd0806ab39"


def require(url: str = PACLIBS_URL, sha256: str = PACLIBS_SHA256, timeout: int = 20):
    """
    Возвращает модуль paclibs, скачивая его по ссылке один раз за сессию
    и проверяя целостность по SHA-256. Повторные вызовы (и другие плагины)
    переиспользуют уже загруженный модуль.
    """
    if "paclibs" in sys.modules:
        return sys.modules["paclibs"]

    box = {}

    def _dl():
        try:
            ctx = ssl.create_default_context()
            req = urllib.request.Request(url, headers={"User-Agent": "paclibs"})
            box["data"] = urllib.request.urlopen(req, timeout=timeout, context=ctx).read()
        except Exception as e:
            box["err"] = e

    t = threading.Thread(target=_dl)
    t.start()
    t.join(timeout + 5)

    if "data" not in box:
        raise RuntimeError("PACLibs: ошибка загрузки: %r" % box.get("err"))

    digest = hashlib.sha256(box["data"]).hexdigest()
    if sha256 and digest != sha256:
        raise RuntimeError("PACLibs: проверка целостности не пройдена (%s) — код НЕ выполнен" % digest)

    mod = types.ModuleType("paclibs")
    exec(compile(box["data"].decode("utf-8"), "paclibs.py", "exec"), mod.__dict__)
    sys.modules["paclibs"] = mod
    return mod
