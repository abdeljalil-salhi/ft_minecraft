import socket
import sys
from subprocess import DEVNULL, PIPE, Popen, TimeoutExpired
from time import monotonic

from settings import CONNECTION_TIMEOUT, WORLD_VERSION
from srcs.biomes import find_spawn
from srcs.protocol import UPDATES_PER_SECOND, decode, encode
from srcs.worlds import WorldFile


class ConnectionFailed(Exception):
    """With a message for the player."""


def start_local_server(world: WorldFile) -> tuple[Popen, int]:
    """
    Starts a private server on this computer, to play alone. It stops by itself when the
    player leaves.

    Returns:
        tuple: The process of the server, and the port to connect to.
    """
    # Port 0: the system chooses a free one, and the server prints it
    command = [sys.executable, "server.py", "--local", "--port", "0"]
    command += ["--world", world.file_name]
    # In its own session: Ctrl+C only stops the game, then the server saves and stops
    process = Popen(
        command, stdin=DEVNULL, stdout=PIPE, text=True, start_new_session=True
    )
    for line in process.stdout:
        if line.startswith("Server listening on port "):
            return process, int(line.split()[-1])
        print(line, end="")  # A warning about the save, for example
    raise ConnectionFailed("The local server could not start.")


class Network:
    """
    The connection to the server. The socket never blocks: at each frame, `receive` gets
    what has arrived, and `flush` sends what is waiting.
    """

    def __init__(self, host: str, port: int, name: str, process: Popen = None) -> None:
        self.process = process  # The server, if it's only for us
        self.received = b""  # Beginning of a message that is not complete yet
        self.waiting = b""  # Not sent yet
        self.is_connected = True
        self.next_move = 0.0

        try:
            self.socket = socket.create_connection((host, port), CONNECTION_TIMEOUT)
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.socket.sendall(
                encode(
                    {
                        "type": "hello",
                        "name": name,
                        "version": WORLD_VERSION,
                    }
                )
            )
            welcome = self.wait_for_welcome()
        except (OSError, ValueError) as error:
            reason = getattr(error, "strerror", None) or error
            raise ConnectionFailed(f"Can't join {host}:{port}: {reason}") from error

        if welcome["type"] == "refused":
            raise ConnectionFailed(str(welcome.get("reason")))
        self.id: int = welcome["id"]
        self.seed: int = welcome["seed"]
        # What we had the last time: position, inventory... Empty for a new player
        self.saved_player: dict = welcome["player"]

        # Voxels changed by the players: {chunk position: {voxel index: voxel id}}
        self.edits: dict[tuple, dict[int, int]] = {}
        for x, y, z, index, voxel_id in welcome["edits"]:
            self.edits.setdefault((x, y, z), {})[index] = voxel_id
        self.socket.setblocking(False)
        self.spawn = find_spawn(self.seed)

    def wait_for_welcome(self) -> dict:
        parts = []
        while True:
            data = self.socket.recv(1 << 16)
            if not data:
                raise ValueError("the server closed the connection")
            if b"\n" in data:
                end, self.received = data.split(b"\n", 1)
                return decode(b"".join(parts) + end)
            parts.append(data)

    def receive(self) -> list[dict]:
        """Returns the messages received since the last call."""
        try:
            while True:
                data = self.socket.recv(1 << 16)
                if not data:
                    self.is_connected = False
                    break
                self.received += data
        except BlockingIOError:
            pass  # Nothing more for now
        except OSError:
            self.is_connected = False

        *lines, self.received = self.received.split(b"\n")
        try:
            return [decode(line) for line in lines]
        except ValueError:
            self.is_connected = False
            return []

    def send(self, message: dict) -> None:
        self.waiting += encode(message)

    def send_move(self, position, yaw: float, pitch: float) -> None:
        """Tells where the player is, but not at each frame."""
        now = monotonic()
        if now < self.next_move:
            return
        self.next_move = now + 1 / UPDATES_PER_SECOND
        position = [round(axis, 3) for axis in position]
        self.send({"type": "move", "position": position, "yaw": yaw, "pitch": pitch})

    def flush(self) -> None:
        try:
            while self.waiting:
                sent = self.socket.send(self.waiting)
                self.waiting = self.waiting[sent:]
        except BlockingIOError:
            pass  # The rest will be sent at the next frame
        except OSError:
            self.is_connected = False

    def close(self) -> None:
        self.flush()
        self.socket.close()
        if self.process:
            # It saves the world: wait, in case it's loaded again immediately
            try:
                self.process.wait(timeout=5)
            except TimeoutExpired:
                pass
