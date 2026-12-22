"""
Multiplayer server: python3 server.py [--world NAME] [--port 4242] [--map-port 8080]
The players join it with: python3 main.py --join <address of this computer>
"""

from argparse import ArgumentParser
from asyncio import run

from srcs.compile_cache import set_compile_cache

set_compile_cache()

from srcs.game_server import GameServer  # noqa: E402
from srcs.protocol import DEFAULT_PORT  # noqa: E402
from srcs.worlds import get_world  # noqa: E402


async def main() -> None:
    parser = ArgumentParser(description="ft_minecraft server")
    parser.add_argument("--world", default="world", help="created if it doesn't exist")
    parser.add_argument("--seed", default="", help="only for a new world")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument(
        "--map-port", type=int, default=8080, help="online map, 0 to disable it"
    )
    parser.add_argument(
        "--local", action="store_true", help="only for this computer (used by main.py)"
    )
    arguments = parser.parse_args()
    world = get_world(arguments.world, arguments.seed)
    if not world.is_playable:
        raise SystemExit("This world was created by another version of the game.")
    host = "127.0.0.1" if arguments.local else "0.0.0.0"
    map_port = 0 if arguments.local else arguments.map_port
    await GameServer(arguments.local, world).run(host, arguments.port, map_port)


if __name__ == "__main__":
    try:
        run(main())
    except KeyboardInterrupt:
        print("Server stopped")
    except OSError as error:
        print(f"The server can't start: {error}")
