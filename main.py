from argparse import ArgumentParser
from getpass import getuser
from sys import exit

from srcs.compile_cache import set_compile_cache

set_compile_cache()

from srcs.network import ConnectionFailed, Network, start_local_server  # noqa: E402
from srcs.protocol import DEFAULT_PORT  # noqa: E402


def main() -> None:
    parser = ArgumentParser(description="ft_minecraft")
    parser.add_argument("--join", metavar="ADDRESS", help="play on a server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--name", default=getuser(), help="shown to the other players")
    arguments = parser.parse_args()

    try:
        if arguments.join:
            network = Network(arguments.join, arguments.port, arguments.name)
        else:
            network = Network("127.0.0.1", start_local_server(), arguments.name)
    except ConnectionFailed as error:
        exit(str(error))

    from srcs.engine import Engine  # Opens the window: only when connected

    Engine(network).run()


if __name__ == "__main__":
    main()
