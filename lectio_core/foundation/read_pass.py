"""Reuse pure reads only while building one locked, consistent response.

The memo never survives a request. File edits, removed outputs and item mutations
are therefore checked again on the next response without expiry heuristics.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

_CURRENT=ContextVar('lectio_read_pass',default=None)


@contextmanager
def state_read_pass():
    if _CURRENT.get() is not None:
        yield
        return
    token=_CURRENT.set({})
    try:yield
    finally:_CURRENT.reset(token)


def memoized_item_read(function):
    @wraps(function)
    def read(owner,item):
        memo=_CURRENT.get()
        if memo is None:return function(owner,item)
        key=(function,id(owner),id(item))
        entry=memo.get(key)
        if entry is not None and entry[0] is item:return entry[1]
        result=function(owner,item)
        # Hold the source object alive: transient receipt dictionaries can
        # otherwise reuse a previous dictionary's id within the same response.
        if len(memo)<1024:memo[key]=(item,result)
        return result
    return read


def memoized_path_read(function):
    @wraps(function)
    def read(owner,path):
        memo=_CURRENT.get()
        if memo is None:return function(owner,path)
        key=(function,id(owner),str(path))
        if key not in memo:memo[key]=function(owner,path)
        return memo[key]
    return read
