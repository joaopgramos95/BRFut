"""Reading a world or a save makes millions of objects that all stay: Python's search for garbage only slows it down
(by a third to a half). @paused() switches it off for the length of a function."""
import gc
from contextlib import contextmanager


@contextmanager
def paused():
    was = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        if was:
            gc.enable()
