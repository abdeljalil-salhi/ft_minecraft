import asyncio
import sys
from collections import OrderedDict
from math import ceil, cos, floor, sin
from random import choice, randint, random, uniform
from time import monotonic
from traceback import print_exc

from glm import dvec3, length, normalize
from numpy import ndarray

from objects.items import FOODS, Item, get_drops
from objects.texturing import (
    DOOR,
    FURNACE,
    LAST_VOXEL,
    LEAVES,
    Texture,
    is_bed,
    is_chest,
    is_door,
    is_furnace,
    is_plant,
    is_solid,
    is_water,
)
from objects.tools import can_harvest, get_damage
from settings import (
    CHUNK_SIZE,
    DAY_LENGTH,
    EYE_HEIGHT,
    SEA_LEVEL,
    WORLD_HEIGHT,
    WORLD_VERSION,
)
from srcs.arrows import Arrow
from srcs.beds import Beds
from srcs.biomes import get_column
from srcs.chests import Chests
from srcs.daytime import START_TIME, get_sun_direction, is_night
from srcs.drops import Drops
from srcs.furnaces import Furnaces
from srcs.furniture import get_other_half, toggle_door
from srcs.garden import Garden
from srcs.monsters import ANIMALS, Kind, Monster
from srcs.nether import get_other_side, is_nether
from srcs.protocol import (
    MAX_CHAT,
    UPDATES_PER_SECOND,
    decode,
    encode,
    read_number,
    read_position,
    read_slots,
)
from srcs.save import Save
from srcs.tnt import TNT_FUSE, Tnt
from srcs.torches import get_fallen, is_lit
from srcs.villages import is_village_position
from srcs.water import WaterFlow
from srcs.weather import NOTHING, Weather, get_precipitation
from srcs.web_map import WebMap
from srcs.worlds import WorldFile

MAX_PLAYERS = 16
MAX_HEALTH = 20
REACH = 12.0  # A bit more than MAX_RAY_DISTANCE: the player moves in the meantime
MAX_EDITS = 64  # In a single message
CHAT_PERIOD = 0.4  # Seconds between 2 messages of the same player
MAX_WAITING_BYTES = 50_000_000  # A client that doesn't read is disconnected

MONSTERS_PER_PLAYER = 5
ANIMALS_PER_PLAYER = 7
# Where the animals live
PASTURES = (
    Texture.GRASS.value,
    Texture.SWAMP_GRASS.value,
    Texture.DRY_GRASS.value,
    Texture.SNOWY_GRASS.value,
)
SPAWN_PERIOD = 3.0  # In seconds
SPAWN_DISTANCES = (22.0, 42.0)
DESPAWN_DISTANCE = 80.0
SAFE_LIGHT = 8  # No monster appears where the torches give this level (from 0 to 15)
CAVE_DEPTH = 8  # Under the ground, from this depth, it's always the night
HIDDEN_DISTANCE = 28.0  # Further, those who should not be out at this hour disappear
BURNING_SUN_HEIGHT = 0.12  # The zombies burn when the sun is above this height
BURNING_DAMAGE = 3  # Every second

MAX_LOADED_CHUNKS = 400
MAX_ARROWS = 100

TNT_RADIUS = 4.2  # In voxels
TNT_DAMAGE = 32  # In the center. Less when further
CREEPER_RADIUS = 2.6
CREEPER_DAMAGE = 17
MAX_TNT = 300  # Lit at the same time. The others stay simple voxels
MAX_EXPLOSIONS = 3  # At each update, for the TNT

# Food, in points
MAX_FOOD = 20
HUNGER = 1 / 120  # Lost each second
WALK_HUNGER = 1 / 300  # Lost for each voxel
HEALING_HUNGER = 0.4  # Lost for each health point
HEALING_FOOD = 12  # The player only heals with more than that
STARVING_PERIOD = 4.0  # Seconds between the health points lost without any food
STARVING_HEALTH = 2  # The hunger never kills
MAX_TIRING_SPEED = 13.0  # In voxels per second

PORTAL_TIME = 1.5  # Seconds in a portal before the teleportation

FLOW_PERIOD = 0.25  # The water moves by 1 voxel each time
GROWTH_PERIOD = 1.0
GROWTH_DISTANCE = 120.0  # The plants only grow around the players

SAVE_PERIOD = 10.0  # In seconds, for the players. The voxels are saved immediately


EXPLOSION_DROPS = 0.25  # Part of the voxels that are not lost in an explosion
# What the monsters leave: (id, minimum, maximum, chance)
MONSTER_LOOT = {
    Kind.ZOMBIE: ((Item.ROTTEN_FLESH.value, 1, 2, 0.75), (Item.IRON.value, 1, 1, 0.08)),
    Kind.CREEPER: ((Item.GUNPOWDER.value, 1, 2, 0.8),),
    Kind.COW: ((Item.RAW_BEEF.value, 1, 3, 1.0),),
    Kind.PIG: ((Item.RAW_PORK.value, 1, 3, 1.0),),
    Kind.SHEEP: ((Item.RAW_MUTTON.value, 1, 2, 1.0), (Texture.WOOL.value, 1, 2, 1.0)),
}


def is_explodable(voxel_id: int) -> bool:
    return voxel_id not in (0, Texture.OBSIDIAN.value) and not is_water(voxel_id)


def is_first_half(voxel_id: int) -> bool:
    """The second half of a door or a bed must not give another one."""
    return not DOOR <= voxel_id < FURNACE or (voxel_id - DOOR) % 2 == 0


class ServerWorld:
    """
    The voxels, as seen by the server. It only needs them around the monsters, so the
    chunks are generated when a voxel is read, and the oldest ones are forgotten.
    """

    def __init__(self, file: WorldFile) -> None:
        self.seed = file.seed
        self.save = Save(file)
        self.edits = self.save.load_edits()
        self.chunks: OrderedDict[tuple, ndarray] = OrderedDict()

    def get_chunk(self, position: tuple) -> ndarray:
        from objects.voxels import build_voxels  # Slow to import (numba)

        if position in self.chunks:
            self.chunks.move_to_end(position)
            return self.chunks[position]

        voxels = build_voxels(position, self.seed)
        for index, voxel_id in self.edits.get(position, {}).items():
            voxels[index] = voxel_id
        self.chunks[position] = voxels
        if len(self.chunks) > MAX_LOADED_CHUNKS:
            self.chunks.popitem(last=False)
        return voxels

    def get_voxel(self, x: int, y: int, z: int) -> int:
        position, index = self.locate(x, y, z)
        if not 0 <= position[1] < WORLD_HEIGHT:
            return 0
        return int(self.get_chunk(position)[index])

    def set_voxel(self, x: int, y: int, z: int, voxel_id: int) -> None:
        position, index = self.locate(x, y, z)
        self.edits.setdefault(position, {})[index] = voxel_id
        self.save.save_edit(position, index, voxel_id)
        if position in self.chunks:
            self.chunks[position][index] = voxel_id

    def is_edited(self, x: int, y: int, z: int) -> bool:
        """Checks if a voxel was changed since the generation of the world."""
        position, index = self.locate(x, y, z)
        return index in self.edits.get(position, {})

    @staticmethod
    def locate(x: int, y: int, z: int) -> tuple[tuple, int]:
        """Returns the position of the chunk, and the index of the voxel in it."""
        lx, ly, lz = x % CHUNK_SIZE, y % CHUNK_SIZE, z % CHUNK_SIZE
        index = lx + CHUNK_SIZE * lz + CHUNK_SIZE * CHUNK_SIZE * ly
        return (x // CHUNK_SIZE, y // CHUNK_SIZE, z // CHUNK_SIZE), index


class ServerPlayer:
    def __init__(self, id: int, name: str, writer: asyncio.StreamWriter) -> None:
        self.id = id
        self.name = name
        self.writer = writer
        self.position = dvec3(0, WORLD_HEIGHT * CHUNK_SIZE, 0)
        self.has_moved = False  # The position is unknown until the first "move"
        self.yaw = 0.0
        self.pitch = 0.0
        self.health = MAX_HEALTH
        self.last_hurt = 0.0
        self.food = float(MAX_FOOD)
        self.next_starving = 0.0  # Time when it will hurt again
        self.last_position = None  # To know the distance since the last update
        self.portal_time = 0.0  # Seconds spent in a portal
        self.chest: tuple | None = None  # Position of the one that is open
        self.bed: tuple | None = None  # Where it comes back after dying
        self.is_sleeping = False
        self.next_chat = 0.0  # Time when it can write again
        self.next_shot = 0.0  # Time when the bow can be used again
        self.slots: list | None = None  # Unknown until the first "inventory"
        self.selected = 0

    def get_item(self) -> int:
        """Returns the voxel or the item in its hand, or 0."""
        if not self.slots or not 0 <= self.selected < len(self.slots):
            return 0
        slot = self.slots[self.selected]
        return slot[0] if slot else 0

    def to_dict(self) -> dict:
        """What is saved, to continue from the same point the next time."""
        return {
            # None after dying: it will start from the beginning of the world
            "position": list(self.position) if self.has_moved else None,
            "yaw": self.yaw,
            "pitch": self.pitch,
            "health": self.health,
            "food": round(self.food, 2),
            "slots": self.slots,
            "selected": self.selected,
            "bed": self.bed,
        }

    def restore(self, data: dict) -> None:
        """Does the opposite of `to_dict`."""
        if data.get("position"):
            self.position = dvec3(*data["position"])
            self.has_moved = True
        self.yaw = data.get("yaw", 0.0)
        self.pitch = data.get("pitch", 0.0)
        self.health = data.get("health", MAX_HEALTH)
        self.food = data.get("food", MAX_FOOD)
        self.slots = data.get("slots")
        self.selected = data.get("selected", 0)
        self.bed = tuple(data["bed"]) if data.get("bed") else None


class GameServer:
    """
    Keeps everything that must be the same for all the players: the edits, the players
    and the monsters. The terrain is not sent: the clients generate it from the seed.

    Everything runs in a single thread, with asyncio: no function is interrupted in the
    middle, except where there is an `await`.
    """

    def __init__(self, is_local: bool = False, file: WorldFile = None) -> None:
        self.is_local = is_local  # Stops when the last player leaves
        self.world = ServerWorld(file or WorldFile("world"))
        self.is_paused = False  # Only for a local server
        self.time = self.world.save.load_number("time", START_TIME) % 1
        self.weather = Weather(self.world.save)
        self.players: dict[int, ServerPlayer] = {}
        self.monsters: dict[int, Monster] = {}
        self.arrows: dict[int, Arrow] = {}
        self.tnt: dict[int, Tnt] = {}  # Only what is lit
        self.water = WaterFlow(self.world)
        self.garden = Garden(self.world)
        self.chests = Chests(self)
        self.beds = Beds(self)
        self.furnaces = Furnaces(self)
        for (cx, cy, cz), chunk in self.world.edits.items():
            for index, voxel_id in chunk.items():
                y, rest = divmod(index, CHUNK_SIZE * CHUNK_SIZE)
                z, x = divmod(rest, CHUNK_SIZE)
                origin = cx * CHUNK_SIZE, cy * CHUNK_SIZE, cz * CHUNK_SIZE
                self.garden.set_voxel(
                    origin[0] + x, origin[1] + y, origin[2] + z, voxel_id
                )
        self.next_id = 1
        self.drops = Drops(self)
        self.next_flow = 0.0
        self.next_growth = 0.0
        self.next_spawn = 0.0
        self.next_save = 0.0
        self.is_ready = False  # True when the generation is compiled
        self.stopped = asyncio.Event()
        self.web_map: WebMap = None  # Optional

    async def run(self, host: str, port: int, map_port: int = 0) -> None:
        listener = await asyncio.start_server(self.handle_client, host, port)
        port = listener.sockets[0].getsockname()[1]
        print(f"Server listening on port {port}", flush=True)
        if self.is_local:
            # The game only reads the line above, and can be closed before the server:
            # writing to it would then fail. The errors still go to the terminal
            sys.stdout = sys.stderr

        tasks = [asyncio.create_task(self.prepare()), asyncio.create_task(self.loop())]
        if map_port:
            self.web_map = WebMap(self)
            tasks.append(asyncio.create_task(self.web_map.run(host, map_port)))
        if self.is_local:
            tasks.append(asyncio.create_task(self.stop_if_unused()))
        try:
            await self.stopped.wait()
        finally:
            for task in tasks:
                task.cancel()
            listener.close()
            self.save_players()
            self.world.save.close()

    async def prepare(self) -> None:
        """Compiles the generation in another thread, to answer the clients meanwhile."""
        await asyncio.to_thread(self.world.get_chunk, (0, 0, 0))
        # These ones are used later: compiling them then would freeze the world
        await asyncio.to_thread(is_village_position, self.world.seed, 0, 0)
        await asyncio.to_thread(get_column, self.world.seed, 0, 0)
        await asyncio.to_thread(get_precipitation, self.world.seed, 0, 0)
        self.is_ready = True

    async def stop_if_unused(self) -> None:
        """If the game crashed before joining, a local server must not stay forever."""
        await asyncio.sleep(120)
        if not self.players:
            self.stopped.set()

    # ---------------------------------------------------------------- Clients

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Runs during the whole connection of a client."""
        player = None
        try:
            line = await asyncio.wait_for(reader.readline(), timeout=10)
            player = self.accept(decode(line), writer)
            while player:
                line = await reader.readline()
                if not line:
                    break
                self.handle_message(player, decode(line))
        except (OSError, ValueError, asyncio.TimeoutError):
            pass  # Disconnected, or doesn't respect the protocol: same consequence
        finally:
            if player:
                self.world.save.save_player(player.name, player.to_dict())
                self.players.pop(player.id, None)
                if self.is_local and not self.players:
                    self.stopped.set()
            writer.close()
            if player:
                self.log(f"{player.name} left")

    def log(self, text: str) -> None:
        if not self.is_local:
            print(text, flush=True)

    def accept(
        self, message: dict, writer: asyncio.StreamWriter
    ) -> ServerPlayer | None:
        if message["type"] != "hello":
            raise ValueError("hello expected")

        reason = None
        if message.get("version") != WORLD_VERSION:
            reason = (
                "The server has another version of the game "
                f"(world version {WORLD_VERSION})."
            )
        elif len(self.players) >= MAX_PLAYERS:
            reason = "The server is full."
        if reason:
            writer.write(encode({"type": "refused", "reason": reason}))
            return None

        name = "".join(c for c in str(message.get("name")) if c.isprintable())
        name = name.strip()[:16] or "Player"
        # The name is used to save the player: it must be unique
        names = {player.name for player in self.players.values()}
        base, number = name, 2
        while name in names:
            name = f"{base} {number}"
            number += 1
        player = ServerPlayer(self.next_id, name, writer)
        saved = self.world.save.load_player(name)
        player.restore(saved)
        self.next_id += 1

        edits = [
            [*position, index, voxel_id]
            for position, chunk in self.world.edits.items()
            for index, voxel_id in chunk.items()
        ]
        welcome = {
            "type": "welcome",
            "id": player.id,
            "seed": self.world.seed,
            "edits": edits,
            "player": saved,
        }
        writer.write(encode(welcome))
        self.players[player.id] = player
        self.log(f"{name} joined ({len(self.players)} players)")
        return player

    def handle_message(self, player: ServerPlayer, message: dict) -> None:
        """Raises a ValueError if the message is invalid."""
        match message["type"]:
            case "move":
                player.position = dvec3(*read_position(message.get("position")))
                player.yaw = read_number(message.get("yaw"))
                player.pitch = read_number(message.get("pitch"))
                player.has_moved = True
            case "edits":
                self.edit_voxels(message.get("voxels"), player)
            case "swing":
                self.send_event("swing", player.id, player.position, player)
            case "attack":
                self.attack(player, message.get("id"))
            case "shoot":
                self.shoot(player, message)
            case "light":
                position = dvec3(*read_position(message.get("position")))
                if self.is_ready and length(position - player.position) <= REACH:
                    self.light_tnt(*(floor(axis) for axis in position))
            case "use":
                position = dvec3(*read_position(message.get("position")))
                if self.is_ready and length(position - player.position) <= REACH:
                    self.use(player, tuple(floor(axis) for axis in position))
            case "wake":
                self.beds.set_sleeping(player, False)
            case "dig":
                position = read_position(message.get("position"))
                self.dig(player, tuple(floor(axis) for axis in position))
            case "drop":
                (stack,) = read_slots([message.get("stack")])
                if stack:
                    self.drops.throw(player, *stack)
            case "chest_click":
                self.chests.click(player, message)
            case "chest_close":
                self.chests.close(player)
            case "eat":
                self.eat(player, message.get("item"))
            case "chat":
                self.chat(player, message.get("text"))
            case "pause":
                self.is_paused = self.is_local and message.get("value") is True
            case "inventory":
                player.slots = read_slots(message.get("slots"))
                player.selected = int(read_number(message.get("selected")))

    def save_players(self) -> None:
        """With the time of the day, the weather, and the items on the ground."""
        self.weather.save(self.world.save)
        self.drops.save()
        self.world.save.save_number("time", self.time)
        for player in self.players.values():
            self.world.save.save_player(player.name, player.to_dict())

    def send(self, player: ServerPlayer, message: bytes) -> None:
        if player.writer.is_closing():
            return
        if player.writer.transport.get_write_buffer_size() > MAX_WAITING_BYTES:
            player.writer.transport.abort()
            return
        player.writer.write(message)

    def broadcast(self, message: dict, ignored: ServerPlayer = None) -> None:
        data = encode(message)
        for player in self.players.values():
            if player is not ignored:
                self.send(player, data)

    def send_event(
        self, name: str, id: int, position: dvec3, ignored: ServerPlayer = None
    ) -> None:
        position = [round(axis, 2) for axis in position]
        self.broadcast(
            {"type": "event", "name": name, "id": id, "position": position}, ignored
        )

    def chat(self, player: ServerPlayer, text: str) -> None:
        if not isinstance(text, str):
            raise ValueError("not a text")
        text = "".join(letter for letter in text if letter.isprintable()).strip()
        now = monotonic()
        if not text or now < player.next_chat:
            return
        player.next_chat = now + CHAT_PERIOD
        text = f"<{player.name}> {text[:MAX_CHAT]}"
        self.log(text)
        self.broadcast({"type": "message", "text": text})

    # ---------------------------------------------------------------- Voxels

    def edit_voxels(self, voxels: list, player: ServerPlayer = None) -> None:
        """
        Changes voxels, and tells everyone. The player who did it is told too: if 2 players
        change the same voxel together, all of them end with the same result.
        """
        if not isinstance(voxels, list) or (player and len(voxels) > MAX_EDITS):
            raise ValueError("invalid edits")

        accepted, refused = [], []
        halves, has_chest = [], False
        for voxel in voxels:
            if not isinstance(voxel, list) or len(voxel) != 4:
                raise ValueError("invalid voxel")
            x, y, z, voxel_id = (int(read_number(value)) for value in voxel)
            if voxel_id not in range(LAST_VOXEL + 1):
                raise ValueError("unknown voxel")
            if not 0 <= y < WORLD_HEIGHT * CHUNK_SIZE:
                continue
            if player and length(dvec3(x, y, z) - player.position) > REACH:
                # Refused, but the client already shows it: send the real voxel back
                if self.is_ready:
                    refused.append([x, y, z, self.world.get_voxel(x, y, z)])
                continue
            if self.is_ready:
                old_id = self.world.get_voxel(x, y, z)
                if player and (
                    (is_chest(old_id) and not is_chest(voxel_id)) or is_furnace(old_id)
                ):
                    refused.append([x, y, z, old_id])  # Only with "dig"
                    continue
                if is_chest(old_id) or is_chest(voxel_id):
                    has_chest = True
                    halves += self.chests.before_edit((x, y, z), voxel_id)
                if is_furnace(old_id):
                    has_chest = True
                    self.furnaces.before_edit((x, y, z), voxel_id)
            self.world.set_voxel(x, y, z, voxel_id)
            if self.web_map:
                self.web_map.forget(self.world.locate(x, y, z)[0])
            self.water.wake(x, y, z)
            self.garden.set_voxel(x, y, z, voxel_id)
            accepted.append([x, y, z, voxel_id])
        if accepted:
            self.broadcast({"type": "edits", "voxels": accepted})
        if refused:
            self.send(player, encode({"type": "edits", "voxels": refused}))
        if has_chest:
            # The other half of a large chest can also be in the voxels removed above
            halves = [h for h in halves if is_chest(self.world.get_voxel(*h[:3]))]
            self.edit_voxels(halves)
            self.chests.update_viewers()

    def use(self, player: ServerPlayer, position: tuple) -> None:
        """A right click on something that is not only decorative."""
        voxel_id = self.world.get_voxel(*position)
        if is_chest(voxel_id) or is_furnace(voxel_id):
            self.chests.open(player, position)
        elif is_door(voxel_id):
            self.edit_voxels(toggle_door(self.world, position))
            self.send_event("door", 0, dvec3(*position) + dvec3(0.5))
        elif is_bed(voxel_id):
            self.beds.use(player, position)

    def dig(self, player: ServerPlayer, position: tuple) -> None:
        """Removes a voxel. What it gives falls on the ground."""
        if not self.is_ready:
            self.edit_voxels([[*position, 0]], player)
            return
        voxel_id = self.world.get_voxel(*position)
        is_too_far = length(dvec3(*position) - player.position) > REACH
        if voxel_id == 0 or is_water(voxel_id) or is_too_far:
            # Someone was faster: the game must see the real voxel again
            edit = [*position, voxel_id]
            self.send(player, encode({"type": "edits", "voxels": [edit]}))
            return
        self.edit_voxels([[*position, 0]])
        if can_harvest(voxel_id, player.get_item()):
            self.drops.add_in_voxel(get_drops(voxel_id), position)
        self.remove_fallen([position])

    def remove_fallen(self, positions: list[tuple]) -> None:
        """Must be called after removing voxels: the torches and plants they held fall."""
        fallen = {f for position in positions for f in get_fallen(self.world, *position)}
        stacks = [(position, self.world.get_voxel(*position)) for position in fallen]
        # When only a half of a door is there, the other one was already dropped
        stacks = [
            (position, voxel_id)
            for position, voxel_id in stacks
            if not DOOR <= voxel_id < FURNACE
            or (is_first_half(voxel_id) and get_other_half(position, voxel_id)[0] in fallen)
        ]
        self.edit_voxels([[*position, 0] for position in fallen])
        for position, voxel_id in stacks:
            self.drops.add_in_voxel(get_drops(voxel_id), position)

    # ---------------------------------------------------------------- Fights

    def attack(self, player: ServerPlayer, id: int) -> None:
        monster = self.monsters.get(id) if isinstance(id, int) else None
        if monster is None or length(monster.position - player.position) > REACH:
            return
        damage = get_damage(player.get_item())
        self.hurt_monster(monster, damage, monster.position - player.position)

    def hurt_monster(self, monster: Monster, damage: int, direction: dvec3) -> None:
        """`direction` is where the hit pushes the monster."""
        monster.health -= damage
        direction = dvec3(direction.x + 0.001, 0, direction.z)
        monster.push = normalize(direction) * 9
        monster.fall_speed = -5.0
        monster.fuse = 0.0
        monster.run_away(direction)

        if monster.health <= 0:
            self.kill(monster)
        else:
            self.send_event("hurt", monster.id, monster.position)

    def kill(self, monster: Monster) -> None:
        """What it had falls on the ground."""
        if self.monsters.pop(monster.id, None) is None:
            return
        self.send_event("death", monster.id, monster.position)
        for id, low, high, chance in MONSTER_LOOT.get(monster.kind, ()):
            if random() < chance:
                position = monster.position + dvec3(0, 0.6, 0)
                self.drops.add(id, randint(low, high), position)

    def shoot(self, player: ServerPlayer, message: dict) -> None:
        now = monotonic()
        if now < player.next_shot or len(self.arrows) >= MAX_ARROWS:
            return
        player.next_shot = now + 0.2
        yaw, pitch = (read_number(message.get(name)) for name in ("yaw", "pitch"))
        power = min(max(read_number(message.get("power")), 0.0), 1.0)
        eye = player.position + dvec3(0, EYE_HEIGHT - 0.1, 0)
        self.arrows[self.next_id] = Arrow(self, self.next_id, eye, yaw, pitch, power)
        self.next_id += 1
        self.send_event("bow", player.id, player.position, player)

    def hurt_player(self, player: ServerPlayer, damage: int) -> None:
        player.health -= damage
        player.last_hurt = monotonic()
        self.beds.set_sleeping(player, False)
        if player.health > 0:
            self.send_event("hurt", player.id, player.position)
            return
        self.send_event("death", player.id, player.position)
        player.health, player.food = MAX_HEALTH, MAX_FOOD
        player.last_position = None
        player.chest = None
        # It respawns far from here: the monsters must forget it immediately
        position = self.beds.get_respawn(player)
        player.position = position or dvec3(0, WORLD_HEIGHT * CHUNK_SIZE, 0)
        player.has_moved = position is not None
        self.send(
            player, encode({"type": "respawn", "position": position and list(position)})
        )

    # ---------------------------------------------------------------- Explosions

    def light_tnt(self, x: int, y: int, z: int, fuse: float = TNT_FUSE) -> bool:
        """Replaces the voxel by a `Tnt`, that explodes later. False if it's not TNT."""
        if (
            len(self.tnt) >= MAX_TNT
            or self.world.get_voxel(x, y, z) != Texture.TNT.value
        ):
            return False
        self.edit_voxels([[x, y, z, 0]])
        self.tnt[self.next_id] = Tnt(self, dvec3(x + 0.5, y, z + 0.5), fuse)
        self.next_id += 1
        return True

    def update_tnt(self, delta_time: float) -> None:
        explosions = 0
        for id, tnt in list(self.tnt.items()):
            tnt.update(delta_time)
            # Not all at the same time, else the game would freeze
            if tnt.fuse <= 0 and explosions < MAX_EXPLOSIONS:
                explosions += 1
                del self.tnt[id]
                self.explode(
                    id, tnt.position + dvec3(0, 0.5, 0), TNT_RADIUS, TNT_DAMAGE
                )

    def explode_creeper(self, monster: Monster) -> None:
        self.monsters.pop(monster.id, None)
        position = monster.position + dvec3(0, 0.5, 0)
        self.explode(monster.id, position, CREEPER_RADIUS, CREEPER_DAMAGE)

    def explode(self, id: int, center: dvec3, radius: float, damage: int) -> None:
        """Destroys the voxels in a sphere, and hurts everyone up to twice as far."""
        self.send_event("explosion", id, center)

        x, y, z = (floor(axis) for axis in center)
        size = range(-ceil(radius), ceil(radius) + 1)
        voxels = []
        for dx in size:
            for dy in size:
                for dz in size:
                    # Keep a floor, and the water
                    if length(dvec3(dx, dy, dz)) >= radius or y + dy <= 1:
                        continue
                    position = x + dx, y + dy, z + dz
                    # A chain reaction: the other TNT explodes just after
                    if self.light_tnt(*position, uniform(0.2, 0.7)):
                        continue
                    if is_explodable(self.world.get_voxel(*position)):
                        voxels.append([*position, 0])
        if voxels:
            # Some of the voxels fall on the ground, the others are lost
            fallen = [
                (voxel[:3], get_drops(voxel_id))
                for voxel in voxels
                if is_chest(voxel_id := self.world.get_voxel(*voxel[:3]))
                or is_furnace(voxel_id)
                or (random() < EXPLOSION_DROPS and is_first_half(voxel_id))
            ]
            self.edit_voxels(voxels)
            for position, stacks in fallen:
                self.drops.add_in_voxel(stacks, position)
            self.remove_fallen([tuple(voxel[:3]) for voxel in voxels])

        def get_damage(position: dvec3) -> int:
            distance = length(position + dvec3(0, 0.9, 0) - center)
            return ceil(damage * (1 - distance / (2 * radius)))

        for player in list(self.players.values()):
            if player.has_moved and get_damage(player.position) > 0:
                self.hurt_player(player, get_damage(player.position))
        for monster in list(self.monsters.values()):
            if get_damage(monster.position) > 0:
                direction = monster.position - center
                self.hurt_monster(monster, get_damage(monster.position), direction)

    # ---------------------------------------------------------------- Loop

    async def loop(self) -> None:
        """Updates the monsters and sends the state of the world, 20 times per second."""
        period = 1 / UPDATES_PER_SECOND
        last = monotonic()
        while True:
            await asyncio.sleep(max(last + period - monotonic(), 0.001))
            now = monotonic()
            delta_time, last = min(now - last, 0.1), now
            if not self.players:
                self.monsters.clear()
                continue
            if self.is_paused:
                continue
            try:
                self.update(delta_time, now)
            except Exception:  # An error must never stop the world for everyone
                print_exc()

    def update(self, delta_time: float, now: float) -> None:
        self.time = (self.time + delta_time / DAY_LENGTH) % 1
        self.weather.update(delta_time)
        if self.is_ready:
            self.update_monsters(delta_time, now)
            for arrow in list(self.arrows.values()):
                arrow.update(delta_time)
                if arrow.life <= 0:
                    del self.arrows[arrow.id]
            self.update_tnt(delta_time)
            self.drops.update(delta_time)
            self.beds.update(delta_time)
            self.furnaces.update(delta_time, now)
            self.update_nature(now)
            for player in self.players.values():
                self.update_portal(player, delta_time)
        for player in list(self.players.values()):
            self.update_food(player, delta_time, now)
        if now >= self.next_save:  # In case the server is killed
            self.next_save = now + SAVE_PERIOD
            self.save_players()
        self.broadcast(self.get_state())

    def update_nature(self, now: float) -> None:
        """Makes the water flow and the plants grow."""
        if now >= self.next_flow:
            self.next_flow = now + FLOW_PERIOD
            self.edit_voxels(self.water.update())
        if now >= self.next_growth:
            self.next_growth = now + GROWTH_PERIOD
            self.edit_voxels(self.garden.update(self.is_near_player))

    # ---------------------------------------------------------------- Portals

    def update_portal(self, player: ServerPlayer, delta_time: float) -> None:
        if not player.has_moved:
            return
        x, y, z = (floor(axis) for axis in player.position)
        if self.world.get_voxel(x, y, z) != Texture.PORTAL.value:
            player.portal_time = 0.0
            return
        player.portal_time += delta_time
        if player.portal_time < PORTAL_TIME:
            return

        player.portal_time = 0.0
        x = floor(get_other_side(x))
        portal = self.find_portal(x, z) or self.build_portal(x, y, z)
        # Arrive next to it, else it would work again immediately
        player.position = dvec3(portal[0] + 1.5, portal[1], portal[2] + 0.5)
        self.send(
            player, encode({"type": "teleport", "position": list(player.position)})
        )

    def find_portal(self, x: int, z: int) -> tuple | None:
        """Finds a portal placed or built close to this position."""
        cx, cz = x // CHUNK_SIZE, z // CHUNK_SIZE
        for position, chunk in self.world.edits.items():
            if abs(position[0] - cx) > 1 or abs(position[2] - cz) > 1:
                continue
            for index, voxel_id in chunk.items():
                if voxel_id != Texture.PORTAL.value:
                    continue
                py, rest = divmod(index, CHUNK_SIZE * CHUNK_SIZE)
                pz, px = divmod(rest, CHUNK_SIZE)
                portal = tuple(
                    corner * CHUNK_SIZE + axis
                    for corner, axis in zip(position, (px, py, pz))
                )
                self.clear_portal(*portal)
                return portal
        return None

    def build_portal(self, x: int, y: int, z: int) -> tuple:
        """Chooses the height of a new portal, and builds it."""
        if is_nether(x):
            # The first cave with enough space, going up
            y = 14
            while y < 100 and any(
                is_solid(self.world.get_voxel(x, y + i, z)) for i in range(4)
            ):
                y += 1
        else:
            y = max(get_column(self.world.seed, x, z)[0], SEA_LEVEL + 1)
        self.edit_voxels([[x, y, z, Texture.PORTAL.value]])
        self.clear_portal(x, y, z)
        return x, y, z

    def clear_portal(self, x: int, y: int, z: int) -> None:
        """Makes sure that there is a floor, and space for a player."""
        voxels = []
        for dx in range(-1, 3):
            for dz in range(-1, 2):
                if not is_solid(self.world.get_voxel(x + dx, y - 1, z + dz)):
                    voxels.append([x + dx, y - 1, z + dz, Texture.OBSIDIAN.value])
                for dy in range(3):
                    voxel_id = self.world.get_voxel(x + dx, y + dy, z + dz)
                    if voxel_id not in (0, Texture.PORTAL.value):
                        voxels.append([x + dx, y + dy, z + dz, 0])
        self.edit_voxels(voxels)

    def is_near_player(self, x: int, y: int, z: int) -> bool:
        position = dvec3(x, y, z)
        return any(
            length(player.position - position) < GROWTH_DISTANCE
            for player in self.players.values()
        )

    def update_monsters(self, delta_time: float, now: float) -> None:
        for monster in list(self.monsters.values()):
            distance = min(
                (length(p.position - monster.position) for p in self.players.values()),
                default=DESPAWN_DISTANCE + 1,
            )
            if distance > DESPAWN_DISTANCE or (
                distance > HIDDEN_DISTANCE and not self.is_kind_out(monster)
            ):
                self.monsters.pop(monster.id, None)
            elif monster.id in self.monsters:
                monster.update(delta_time)

        if now >= self.next_spawn:
            self.next_spawn = now + SPAWN_PERIOD
            for player in self.players.values():
                around = [
                    monster.kind in ANIMALS
                    for monster in self.monsters.values()
                    if length(monster.position - player.position) < DESPAWN_DISTANCE
                ]
                if not player.has_moved:
                    continue
                if around.count(False) < MONSTERS_PER_PLAYER:
                    self.spawn_monster(player)
                if around.count(True) < ANIMALS_PER_PLAYER:
                    self.spawn_animals(player)

    def find_ground(self, player: ServerPlayer) -> tuple[dvec3, int] | None:
        """Chooses a random place around a player. Returns it with the voxel under it."""
        angle, distance = uniform(0, 6.28), uniform(*SPAWN_DISTANCES)
        x = floor(player.position.x + cos(angle) * distance)
        z = floor(player.position.z + sin(angle) * distance)

        # On the highest voxel, but not in the water or on a tree
        y = WORLD_HEIGHT * CHUNK_SIZE - 1
        is_in_cave = self.is_underground(player.position)
        if is_in_cave or is_nether(x):  # Around the player, not above the ceiling
            y = floor(min(max(player.position.y + 6, 12), 100))
            while y > 0 and self.world.get_voxel(x, y, z) != 0:
                y -= 1
        while y > 0 and self.world.get_voxel(x, y, z) == 0:
            y -= 1
        ground = self.world.get_voxel(x, y, z)
        if is_plant(ground):
            y -= 1
            ground = self.world.get_voxel(x, y, z)
        if not is_solid(ground) or ground in LEAVES:
            return None
        position = dvec3(x + 0.5, y + 1, z + 0.5)
        if is_in_cave and not self.is_underground(position):
            return None
        return position, ground

    def spawn_animals(self, player: ServerPlayer) -> None:
        """A small group of the same kind, on some grass."""
        found = self.find_ground(player)
        if found is None or found[1] not in PASTURES or self.is_underground(found[0]):
            return
        kind = choice(ANIMALS)
        for _ in range(randint(2, 4)):
            # The ground is not flat: they start a bit above it, and never inside of it
            position = found[0] + dvec3(uniform(-2, 2), 0.1, uniform(-2, 2))
            self.add_monster(kind, position)

    def add_monster(self, kind: Kind, position: dvec3) -> None:
        self.monsters[self.next_id] = Monster(self, self.next_id, kind, position)
        self.next_id += 1

    def spawn_monster(self, player: ServerPlayer) -> None:
        found = self.find_ground(player)
        if found is None:
            return
        position = found[0]
        x, y, z = (floor(axis) for axis in position)
        is_in_cave = self.is_underground(player.position)
        is_dark = is_in_cave or is_night(self.time) or is_nether(x)
        if is_village_position(self.world.seed, x, z) and not is_dark:
            kind = Kind.VILLAGER
        elif is_dark:
            kind = choice((Kind.ZOMBIE, Kind.ZOMBIE, Kind.CREEPER))
        else:
            return  # Nothing dangerous appears during the day
        if kind != Kind.VILLAGER and is_lit(self.world, x, y, z, SAFE_LIGHT):
            return
        self.add_monster(kind, position)

    def is_kind_out(self, monster: Monster) -> bool:
        """The villagers live during the day, and the monsters at night or where it's dark."""
        if monster.kind in ANIMALS:
            return True
        if is_nether(monster.position.x) or self.is_underground(monster.position):
            return True
        return is_night(self.time) != (monster.kind == Kind.VILLAGER)

    def is_underground(self, position: dvec3) -> bool:
        """Is it a cave, deep enough to be dark? Only looks at the generated terrain."""
        x, y, z = (floor(axis) for axis in position)
        return (
            not is_nether(x)
            and y < get_column(self.world.seed, x, z)[0] - CAVE_DEPTH
            and any(is_solid(self.world.get_voxel(x, y + i, z)) for i in range(2, 60))
        )

    def is_in_sun(self, position: dvec3) -> bool:
        """Is there nothing between this position and the sky, during the day?"""
        x, y, z = (floor(axis) for axis in position)
        if get_sun_direction(self.time).y < BURNING_SUN_HEIGHT or is_nether(x):
            return False
        if self.weather.is_bad and get_precipitation(self.world.seed, x, z) != NOTHING:
            return False
        return all(
            self.world.get_voxel(x, height, z) == 0
            or is_plant(self.world.get_voxel(x, height, z))
            for height in range(max(y + 1, 0), WORLD_HEIGHT * CHUNK_SIZE)
        )

    def burn(self, monster: Monster) -> None:
        monster.health -= BURNING_DAMAGE
        if monster.health <= 0:
            self.kill(monster)
        else:
            self.send_event("hurt", monster.id, monster.position)

    # ---------------------------------------------------------------- Food

    def eat(self, player: ServerPlayer, item: int) -> None:
        if type(item) is not int or item not in FOODS:
            raise ValueError("not some food")
        player.food = min(player.food + FOODS[item], MAX_FOOD)
        self.send_event("eat", player.id, player.position)
        if item == Item.ROTTEN_FLESH.value and random() < 0.5:
            self.hurt_player(player, 2)

    def update_food(self, player: ServerPlayer, delta_time: float, now: float) -> None:
        """
        A player is hungry with the time, and more when it moves. It then doesn't heal, and
        finally loses some health.
        """
        distance = 0.0
        if player.has_moved:
            if player.last_position is not None:
                distance = length(player.position - player.last_position)
            player.last_position = dvec3(player.position)
        # Flying or going through a portal is not tiring
        if distance > MAX_TIRING_SPEED * delta_time:
            distance = 0.0
        player.food -= delta_time * HUNGER + distance * WALK_HUNGER
        player.food = max(player.food, 0.0)

        if player.food <= 0 and now >= player.next_starving:
            player.next_starving = now + STARVING_PERIOD
            if player.health > STARVING_HEALTH:
                self.hurt_player(player, 1)
        if (
            player.health < MAX_HEALTH
            and player.food >= HEALING_FOOD
            and now - player.last_hurt > 4
        ):
            player.health += 1
            player.food -= HEALING_HUNGER
            player.last_hurt = now - 3  # 1 point per second

    def get_state(self) -> dict:
        """
        Players: [id, name, health, x, y, z, yaw, pitch, item in the hand, food]
        Monsters: [id, kind, x, y, z, yaw, is about to explode, is burning]
        Arrows: [id, x, y, z, yaw, pitch]
        TNT: [id, x, y, z, seconds before the explosion]
        Drops: [id, item, count, x, y, z]
        """
        return {
            "type": "state",
            "time": round(self.time, 6),
            "bad_weather": self.weather.is_bad,
            "chests": self.chests.get_open_positions(),
            "players": [
                [p.id, p.name, p.health]
                + [round(axis, 3) for axis in p.position]
                + [round(p.yaw, 3), round(p.pitch, 3), p.get_item(), ceil(p.food)]
                for p in self.players.values()
            ],
            "monsters": [
                [m.id, m.kind.value]
                + [round(axis, 3) for axis in m.position]
                + [round(m.yaw, 3), m.fuse > 0, m.is_burning]
                for m in self.monsters.values()
            ],
            "arrows": [
                [a.id]
                + [round(axis, 3) for axis in a.position]
                + [round(a.yaw, 3), round(a.pitch, 3)]
                for a in self.arrows.values()
            ],
            "tnt": [
                [id] + [round(axis, 3) for axis in t.position] + [round(t.fuse, 2)]
                for id, t in self.tnt.items()
            ],
            "drops": self.drops.get_state(),
        }
