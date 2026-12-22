from srcs.compile_cache import set_compile_cache

set_compile_cache()

from srcs.engine import Engine  # noqa: E402 (needs the cache to be set before)


if __name__ == "__main__":
    engine = Engine()
    engine.run()
