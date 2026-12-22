from glob import glob
from hashlib import sha1
from os import environ


def set_compile_cache() -> None:
    """
    Tells numba where to keep the compiled functions, to not compile them again at each
    launch. Must be called before importing anything that uses numba.

    The values of settings.py (like the seed) are part of the compiled code, but numba
    doesn't notice when they change. So the folder's name depends on the content of all
    the source files: after any change, an empty folder is used.
    """
    content = sha1()
    folders = ("srcs", "objects", "meshes")
    paths = [path for folder in folders for path in glob(f"{folder}/*.py")]
    for path in sorted(["settings.py", *paths]):
        with open(path, "rb") as file:
            content.update(file.read())
    environ["NUMBA_CACHE_DIR"] = f".cache/{content.hexdigest()[:12]}"
