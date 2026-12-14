"""Measure language startup in an isolated Briefcase app copy, without Telegram.

Run with the directory holding tg_ascii and tg_ascii_mobile. To compare the
releases, use the same interpreter for both copies and no cached bytecode.
"""
import json
from pathlib import Path
from statistics import median
import subprocess
import sys


def probe(memory):
    from time import process_time_ns
    if memory:
        import gc
        import tracemalloc
        tracemalloc.start()
    start = process_time_ns()
    from tg_ascii_mobile import strings
    from tg_ascii import i18n
    from tg_ascii.translations_extended import _read
    strings.install()
    installed = process_time_ns()
    misses = _read.cache_info().misses
    i18n.set_language('es')
    keys = strings.web_keys()
    first = [i18n.tr(key) for key in keys]
    end = process_time_ns()
    if memory:
        gc.collect()
        return dict(zip(('retained_bytes', 'peak_bytes'), tracemalloc.get_traced_memory()))
    repeats = []
    for _ in range(5):
        then = process_time_ns()
        assert first == [i18n.tr(key) for key in keys]
        repeats.append((process_time_ns() - then) / 1e6)
    return dict(install_ms=(installed - start) / 1e6, first_ms=(end - start) / 1e6,
                repeat_ms=median(repeats), web_keys=len(keys), shared_json_misses=misses)


if __name__ == '__main__':
    app = Path(sys.argv[1]).resolve()
    if len(sys.argv) > 2:
        sys.path.insert(0, str(app))
        print(json.dumps(probe(sys.argv[2] == 'memory')))
    else:
        for mode, count in (('cpu', 9), ('memory', 3)):
            cmd = [sys.executable, '-I', '-B', __file__, app, mode]
            runs = [json.loads(subprocess.check_output(cmd)) for _ in range(count)]
            print({k: median(r[k] for r in runs) for k in runs[0]})
