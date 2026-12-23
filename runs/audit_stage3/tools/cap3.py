"""pytest plugin / import: at most 3 threads per pool, so at most 3 copies."""
import concurrent.futures as cf, concurrent.futures.thread as t
_o = t.ThreadPoolExecutor.__init__
def _i(self, max_workers=None, *a, **k): _o(self, min(max_workers or 3, 3), *a, **k)
t.ThreadPoolExecutor.__init__ = _i
