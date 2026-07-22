"""
Загрузчик PACLibs по ссылке.

Самый простой способ — скопировать блок-сниппет из README прямо в начало
своего плагина (он не требует, чтобы loader.py лежал рядом).

Этот файл — то же самое, но оформленное функцией, если хочешь держать
загрузчик отдельно.

    from loader import require
    PAC = require().PAC

Важно: скачивание идёт в отдельном потоке, иначе Android кидает
NetworkOnMainThreadException при загрузке плагина.
"""

import sys
import types
import threading
import urllib.request

PACLIBS_URL = "https://raw.githubusercontent.com/PacHub228/PACLibs/master/paclibs.py"


def require(url: str = PACLIBS_URL, timeout: int = 20):
    """
    Возвращает модуль paclibs, скачивая его по ссылке один раз за сессию.
    Повторные вызовы (и другие плагины) переиспользуют уже загруженный модуль.
    """
    if "paclibs" in sys.modules:
        return sys.modules["paclibs"]

    box = {}

    def _dl():
        try:
            box["src"] = urllib.request.urlopen(url, timeout=timeout).read().decode("utf-8")
        except Exception as e:
            box["err"] = e

    t = threading.Thread(target=_dl)
    t.start()
    t.join(timeout + 5)

    if "src" not in box:
        raise RuntimeError("PACLibs load failed: %r" % box.get("err"))

    mod = types.ModuleType("paclibs")
    exec(compile(box["src"], "paclibs.py", "exec"), mod.__dict__)
    sys.modules["paclibs"] = mod
    return mod
