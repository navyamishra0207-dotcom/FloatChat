"""Request-scoped performance timing. No prompts, keys or user identifiers."""
import time,contextvars,functools
from contextlib import contextmanager
state=contextvars.ContextVar('timings',default=None)
@contextmanager
def interval(name):
    start=time.perf_counter()
    try:yield
    finally:
        d=state.get()
        if d is not None:d[name]=round(d.get(name,0)+time.perf_counter()-start,5)
def timed(name):
    def decorate(f):
        @functools.wraps(f)
        def wrapper(*args,**kw):
            with interval(name):return f(*args,**kw)
        return wrapper
    return decorate
def track(bot,q,answer):
    from metrics_v9 import measured
    token=state.set({})
    try:
        r=measured(bot,q,answer)
        r=dict(r)
        r['timings_s']=state.get().copy()
        return r
    finally:state.reset(token)
