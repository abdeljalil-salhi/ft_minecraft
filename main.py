from argparse import ArgumentParser

from srcs.compile_cache import set_compile_cache

set_compile_cache()

from srcs.engine import Engine  # noqa: E402
from srcs.protocol import DEFAULT_PORT  # noqa: E402


def main() -> None:
    parser = ArgumentParser(description="ft_minecraft")
    parser.add_argument("--join", metavar="ADDRESS", help="play on a server directly")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--name", help="shown to the other players")
    arguments = parser.parse_args()

    game = Engine()
    if arguments.name:
        game.options.name = arguments.name
    if arguments.join:
        game.join(arguments.join, arguments.port)
    game.run()


if __name__ == "__main__":
    main()
