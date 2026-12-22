from json import dumps, loads
from os import makedirs, replace
from sqlite3 import Connection, DatabaseError, Error, OperationalError, connect

from settings import SAVES_DIRECTORY
from srcs.worlds import WorldFile


class Save:
    """
    Keeps the voxels changed by the players on the disk, in a SQLite database, and what
    each player had when leaving.

    Only the changes are saved: the rest of the world is always generated the same way
    from the seed. Each world has its own file (see srcs/worlds.py).

    A problem with the file must never stop the game: in the worst case, a warning is
    printed and the changes are not saved.
    """

    def __init__(self, world: WorldFile) -> None:
        self.path = world.path
        self.database: Connection = None
        try:
            makedirs(SAVES_DIRECTORY, exist_ok=True)
            try:
                self.open()
            except OperationalError:
                raise  # The file can't be opened or is busy, but it's not broken
            except DatabaseError:
                # The file is broken: keep it aside, and start a new one
                self.close()
                replace(self.path, f"{self.path}.broken")
                print(f"Broken save moved to {self.path}.broken")
                self.open()
        except (OSError, Error) as error:
            self.close()
            print(f"The world will not be saved: {error}")

    def open(self) -> None:
        # isolation_level=None: each change is written immediately, without `commit()`
        self.database = connect(self.path, isolation_level=None, timeout=1)
        # WAL makes the writes much faster, and safe if the game is killed
        self.database.execute("PRAGMA journal_mode = WAL")
        self.database.execute("PRAGMA synchronous = NORMAL")
        self.database.execute(
            """
            CREATE TABLE IF NOT EXISTS edits (
                x INTEGER, y INTEGER, z INTEGER,  -- Chunk position
                voxel_index INTEGER,              -- Index in the chunk
                voxel_id INTEGER,
                PRIMARY KEY (x, y, z, voxel_index)
            ) WITHOUT ROWID
            """
        )
        self.database.execute(
            "CREATE TABLE IF NOT EXISTS players (name TEXT PRIMARY KEY, data TEXT)"
        )

        self.database.execute(
            "CREATE TABLE IF NOT EXISTS info (name TEXT PRIMARY KEY, value REAL)"
        )
        for table in ("chests", "furnaces"):
            self.database.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {table} (
                    x INTEGER, y INTEGER, z INTEGER,  -- Position of the voxel
                    slots TEXT,
                    PRIMARY KEY (x, y, z)
                ) WITHOUT ROWID
                """
            )

        self.database.execute(
            "CREATE TABLE IF NOT EXISTS drops (id INTEGER PRIMARY KEY, data TEXT)"
        )

    def load_number(self, name: str, default: float) -> float:
        """Returns what was given to `save_number`, about the world itself."""
        if self.database is None:
            return default
        try:
            row = self.database.execute(
                "SELECT value FROM info WHERE name = ?", (name,)
            ).fetchone()
            return float(row[0]) if row else default
        except (Error, TypeError, ValueError) as error:
            print(f"{name} could not be loaded: {error}")
            return default

    def save_number(self, name: str, value: float) -> None:
        if self.database is None:
            return
        try:
            self.database.execute(
                "INSERT OR REPLACE INTO info VALUES (?, ?)", (name, value)
            )
        except Error as error:
            print(f"{name} could not be saved: {error}")

    def load_edits(self) -> dict[tuple, dict[int, int]]:
        """Returns all the changes: {chunk position: {voxel index: voxel id}}"""
        edits = {}
        if self.database is None:
            return edits
        try:
            for x, y, z, index, voxel_id in self.database.execute("SELECT * FROM edits"):
                edits.setdefault((x, y, z), {})[index] = voxel_id
        except Error as error:
            print(f"The save could not be read entirely: {error}")
        return edits

    def save_edit(self, position: tuple, index: int, voxel_id: int) -> None:
        """Saves a voxel, replacing its previous change if there was one."""
        if self.database is None:
            return
        try:
            self.database.execute(
                "INSERT OR REPLACE INTO edits VALUES (?, ?, ?, ?, ?)",
                (*position, index, voxel_id),
            )
        except Error as error:
            print(f"A change could not be saved: {error}")

    def load_contents(self, table: str) -> dict[tuple, list]:
        """
        Returns what is in the voxels that contain something: {position: data}. The table is
        "chests" or "furnaces".
        """
        contents = {}
        if self.database is None:
            return contents
        try:
            for x, y, z, data in self.database.execute(f"SELECT * FROM {table}"):
                contents[x, y, z] = loads(data)
        except (Error, ValueError) as error:
            print(f"The {table} could not be read entirely: {error}")
        return contents

    def save_content(self, table: str, position: tuple, data: str) -> None:
        if self.database is None:
            return
        try:
            self.database.execute(
                f"INSERT OR REPLACE INTO {table} VALUES (?, ?, ?, ?)", (*position, data)
            )
        except Error as error:
            print(f"The {table} could not be saved: {error}")

    def delete_content(self, table: str, position: tuple) -> None:
        if self.database is None:
            return
        try:
            self.database.execute(
                f"DELETE FROM {table} WHERE x = ? AND y = ? AND z = ?", position
            )
        except Error as error:
            print(f"The {table} could not be changed: {error}")

    def load_drops(self) -> list:
        """Returns what was given to `save_drops`."""
        if self.database is None:
            return []
        try:
            row = self.database.execute("SELECT data FROM drops").fetchone()
            return loads(row[0]) if row else []
        except (Error, ValueError) as error:
            print(f"The items on the ground could not be loaded: {error}")
            return []

    def save_drops(self, drops: list) -> None:
        """Saves the items on the ground, all together: there are not many of them."""
        if self.database is None:
            return
        try:
            self.database.execute(
                "INSERT OR REPLACE INTO drops VALUES (0, ?)", (dumps(drops),)
            )
        except Error as error:
            print(f"The items on the ground could not be saved: {error}")

    def load_player(self, name: str) -> dict:
        """Returns what was given to `save_player`, or {} for a new player."""
        if self.database is None:
            return {}
        try:
            row = self.database.execute(
                "SELECT data FROM players WHERE name = ?", (name,)
            ).fetchone()
            return loads(row[0]) if row else {}
        except (Error, ValueError) as error:
            print(f"The player {name} could not be loaded: {error}")
            return {}

    def save_player(self, name: str, data: dict) -> None:
        if self.database is None:
            return
        try:
            self.database.execute(
                "INSERT OR REPLACE INTO players VALUES (?, ?)", (name, dumps(data))
            )
        except Error as error:
            print(f"The player {name} could not be saved: {error}")

    def close(self) -> None:
        if self.database is not None:
            self.database.close()
            self.database = None
