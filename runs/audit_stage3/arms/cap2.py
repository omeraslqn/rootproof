"""pytest plugin: at most 2 threads per pool, so at most 2 copies at a time."""
import concurrent.futures.thread as t
_o = t.ThreadPoolExecutor.__init__
def _i(self, max_workers=None, *a, **k): _o(self, min(max_workers or 2, 2), *a, **k)
t.ThreadPoolExecutor.__init__ = _i
