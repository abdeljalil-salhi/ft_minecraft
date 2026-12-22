from hashlib import sha1
from glob import glob
from os import environ, path
from re import MULTILINE, findall, search


def find_compiled_files() -> list[str]:
    """Returns the files that use numba, and all the ones they import."""
    files = {}
    for folder in ("srcs", "objects", "meshes"):
        for name in glob(f"{folder}/*.py"):
            with open(name, encoding="utf-8") as file:
                files[name] = file.read()

    found = set()
    waiting = [n for n in files if search("^from numba import", files[n], MULTILINE)]
    while waiting:
        name = waiting.pop()
        if name in found or name not in files:
            continue
        found.add(name)
        modules = findall(r"^from ([\w.]+) import", files[name], MULTILINE)
        waiting += [f"{path.join(*module.split('.'))}.py" for module in modules]
    return sorted(found)


def set_compile_cache() -> None:
    """
    Tells numba where to keep the compiled functions, to not compile them again at each
    launch. Must be called before importing anything that uses numba.

    The values of settings.py (like the size of the chunks) are part of the compiled code,
    but numba doesn't notice when they change. So the folder's name depends on the content
    of the files that are compiled: after a change in them, an empty folder is used.
    """
    content = sha1()
    for name in ["settings.py", *find_compiled_files()]:
        with open(name, "rb") as file:
            content.update(file.read())
    environ["NUMBA_CACHE_DIR"] = f".cache/{content.hexdigest()[:12]}"
