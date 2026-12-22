from math import exp, floor, hypot, pi, sin
from random import random
from typing import TYPE_CHECKING

from glm import dvec3, mat4, rotate, scale, translate, vec2, vec3

from meshes.entity_mesh import EntityMesh
from meshes.model_mesh import BOW
from objects.items import Item, is_flat
from objects.particles import Particles
from objects.texturing import Texture, is_water
from settings import ENTITY_SHADOW_DISTANCE, MAX_RAY_DISTANCE, PLAYER_WIDTH
from srcs.physics import get_ground

if TYPE_CHECKING:
    from srcs.engine import Engine
    from srcs.world import World

PLAYER, ZOMBIE, CREEPER, ARROW = 0, 1, 2, 3  # See `Kind` in srcs/monsters.py
COW, PIG, SHEEP = 6, 7, 8
# In pixels: (length of the legs, size of the body, size of the head, height of its center)
ANIMALS = {
    COW: (12, (18, 10, 12), (6, 8, 8), 20),
    PIG: (6, (16, 8, 10), (8, 8, 8), 12),
    SHEEP: (10, (16, 11, 11), (7, 6, 6), 20),
}
# What we hear sometimes
VOICES = {ZOMBIE: "zombie", COW: "cow", PIG: "pig", SHEEP: "sheep"}
TNT = 100  # Lit, before its explosion
ITEM = 101  # On the ground

# Parts of the textures of each kind, in the order of assets/entities.png
FACE, HEAD, BODY, ARM, LEG = range(5)

ARROW_TEXTURE = 15

PIXEL = 1.8 / 32  # The models are 32 pixels high, for 1.8 voxels
SWING_TIME = 0.3  # In seconds
HURT_TIME = 0.35
FUSE_SOUND_TIME = 1.4  # The sound is played again until the explosion
ITEM_DISTANCE = 60.0  # What the players hold is not visible further than that

EVENT_SOUNDS = (
    *("swing", "hurt", "death", "eat", "explosion", "bow", "arrow"),
    *("chest_open", "chest_close", "door"),
)


class Entity:
    """Another player, or a monster. The server gives its position, we animate it."""

    def __init__(self, id: int, kind: int, position: dvec3, yaw: float) -> None:
        self.id = id
        self.kind = kind
        self.name = ""
        self.position = dvec3(position)  # Displayed: follows the target smoothly
        self.target = dvec3(position)  # Last position received
        self.yaw = self.target_yaw = yaw
        self.pitch = 0.0
        self.light = vec2(1, 0)  # See `World.get_light`
        self.item = 0  # Voxel or item in the hand of a player, or on the ground
        self.count = 1  # Only on the ground
        self.hand = mat4()  # Its position, updated by `get_parts`
        self.is_exploding = False
        self.is_burning = False
        self.was_exploding = False  # At the previous frame

        self.walk = 0.0  # Progress of the steps
        self.walk_strength = 0.0  # 0 = not moving, 1 = walking
        self.swing = 0.0  # Remaining time of the animations
        self.hurt = 0.0
        self.fuse = 0.0  # Only for the TNT, in seconds
        self.next_fuse_sound = 0.0

    @property
    def steps(self) -> int:
        """Number of steps since the beginning."""
        return int(self.walk / pi)

    def update_light(self, world: "World", progress: float = 1.0) -> None:
        # In the middle of the body: the feet can be a bit inside of the ground
        light = world.get_light(self.position + dvec3(0, 0.7, 0))
        self.light += (light - self.light) * progress

    def update(self, delta_time: float) -> None:
        # The server only sends 20 positions per second: get closer to the last one
        progress = 1 - exp(-14 * delta_time)
        movement = (self.target - self.position) * progress
        if hypot(*movement) > 8:  # Respawn: don't cross the whole world
            movement = dvec3(0)
            self.position = dvec3(self.target)
        self.position += movement
        # The shortest way between 2 angles
        turn = (self.target_yaw - self.yaw + pi) % (2 * pi) - pi
        self.yaw += turn * progress

        # The legs move according to the distance, so they never slide on the ground
        distance = hypot(movement.x, movement.z)
        self.walk += distance * 2.6
        speed = distance / max(delta_time, 0.001)
        self.walk_strength += (min(speed / 2, 1) - self.walk_strength) * progress
        self.swing = max(self.swing - delta_time, 0)
        self.hurt = max(self.hurt - delta_time, 0)

    def get_parts(self, eye: dvec3, time: float) -> list[tuple]:
        """Returns the boxes of the model: [(matrix, texture, redness, light), ...]"""
        if self.kind in (TNT, ITEM):
            return []  # Drawn by `render_tnt` and `render_drops`
        model = translate(vec3(self.position - eye))
        model = rotate(model, -self.yaw, vec3(0, 1, 0))
        if self.is_exploding:
            # The creeper inflates before the explosion
            model = scale(model, vec3(1.08 + 0.08 * sin(time * 25)))
        model = scale(model, vec3(PIXEL))
        red = 1.0 if self.hurt > 0 or (self.is_exploding and sin(time * 25) > 0) else 0.0

        if self.kind == ARROW:
            matrix = translate(vec3(self.position - eye))
            matrix = rotate(matrix, -self.yaw, vec3(0, 1, 0))
            matrix = rotate(matrix, self.pitch, vec3(0, 0, 1))
            return [(scale(matrix, vec3(0.75, 0.05, 0.05)), ARROW_TEXTURE, 0.0, self.light)]

        step = sin(self.walk) * 0.8 * self.walk_strength
        parts = []

        # The models look at +X. Each part turns around its joint (a height)
        def add(texture, size, joint, center, angle=0.0):
            matrix = translate(model, vec3(*joint))
            matrix = rotate(matrix, angle, vec3(0, 0, 1))
            matrix = scale(translate(matrix, vec3(*center)), vec3(*size))
            parts.append((matrix, self.kind * 5 + texture, red, self.light))

        if self.kind in ANIMALS:
            legs, body, head, head_height = ANIMALS[self.kind]
            # The legs go a bit inside of the body
            front, side = body[0] / 2 - 2.5, body[2] / 2 - 2.2
            add(BODY, body, (0, legs, 0), (0, body[1] / 2 - 0.5, 0))
            add(HEAD, head, (body[0] / 2 + head[0] / 2 - 2, head_height, 0), (0, 0, 0))
            for x, z, way in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)):
                add(LEG, (4, legs, 4), (x * front, legs, z * side), (0, -legs / 2, 0), step * way)
            return parts

        if self.kind == CREEPER:
            add(HEAD, (8, 8, 8), (0, 18, 0), (0, 4, 0))
            add(BODY, (4, 12, 8), (0, 6, 0), (0, 6, 0))
            for x, z, side in ((4, 2, 1), (4, -2, -1), (-4, 2, -1), (-4, -2, 1)):
                add(LEG, (4, 6, 4), (x, 6, z), (0, -3, 0), step * side)
            return parts

        add(HEAD, (8, 8, 8), (0, 24, 0), (0, 4, 0), self.pitch)
        add(BODY, (4, 12, 8), (0, 12, 0), (0, 6, 0))
        add(LEG, (4, 12, 4), (0, 12, 2), (0, -6, 0), step)
        add(LEG, (4, 12, 4), (0, 12, -2), (0, -6, 0), -step)

        # The arms go in the opposite direction of the legs. The zombies hold theirs up
        left, right = -step, step
        if self.kind == ZOMBIE:
            left = right = 1.45 + 0.06 * sin(time * 2 + self.id)
        if self.item:
            right = right * 0.5 + 0.4  # Holds it in front of the body
        right += sin(self.swing / SWING_TIME * pi) * (1.7 if self.kind == PLAYER else 0.6)
        add(ARM, (4, 12, 4), (0, 22, -6), (0, -4, 0), left)
        add(ARM, (4, 12, 4), (0, 22, 6), (0, -4, 0), right)
        self.hand = rotate(translate(model, vec3(0, 22, 6)), right, vec3(0, 0, 1))
        self.hand = translate(self.hand, vec3(0, -9, 0))
        return parts


class Entities:
    """All the other players and the monsters, as described by the server."""

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.entities: dict[int, Entity] = {}
        self.players: list[tuple[str, int]] = []  # Names and health, with ourselves
        self.mesh = EntityMesh(game)
        self.swing = 0.0  # Animation of our own arm
        self.particles = Particles()
        # Our own body is not visible, but its shadow is
        self.body = Entity(0, PLAYER, game.player.position, game.player.yaw)

    def set_state(self, message: dict) -> None:
        """Applies the state sent by the server (see `GameServer.get_state`)."""
        present = set()
        previous_names = {name for name, _ in self.players}
        self.players = []
        for id, name, health, x, y, z, yaw, pitch, item, food in message["players"]:
            self.players.append((name, health))
            if id == self.game.network.id:
                self.game.player.health, self.game.player.food = health, food
                continue
            present.add(id)
            entity = self.set_entity(id, PLAYER, dvec3(x, y, z), yaw)
            entity.name = name
            entity.pitch = pitch
            entity.item = item
        names = {name for name, _ in self.players}
        if previous_names:  # Not for the first state
            hud = self.game.scene.hud
            for name in names - previous_names:
                hud.add_message(f"{name} joined the game")
            for name in previous_names - names:
                hud.add_message(f"{name} left the game")
        for id, kind, x, y, z, yaw, is_exploding, is_burning in message["monsters"]:
            present.add(id)
            entity = self.set_entity(id, kind, dvec3(x, y, z), yaw)
            entity.is_exploding = is_exploding
            entity.is_burning = is_burning
        for id, x, y, z, yaw, pitch in message["arrows"]:
            present.add(id)
            entity = self.set_entity(id, ARROW, dvec3(x, y, z), yaw)
            entity.pitch = pitch
        for id, x, y, z, fuse in message["tnt"]:
            present.add(id)
            self.set_entity(id, TNT, dvec3(x, y, z), 0.0).fuse = fuse
        for id, item, count, x, y, z in message["drops"]:
            present.add(id)
            entity = self.set_entity(id, ITEM, dvec3(x, y, z), 0.0)
            entity.item, entity.count = item, count
        self.entities = {id: e for id, e in self.entities.items() if id in present}

    def set_entity(self, id: int, kind: int, position: dvec3, yaw: float) -> Entity:
        if id not in self.entities:
            self.entities[id] = Entity(id, kind, position, yaw)
            self.entities[id].update_light(self.game.scene.world)
        entity = self.entities[id]
        entity.target = position
        entity.target_yaw = yaw
        return entity

    def play_event(self, message: dict) -> None:
        """Starts the animation and the sound of an event."""
        name, id = message["name"], message["id"]
        is_own = id == self.game.network.id
        position = None if is_own else dvec3(*message["position"])
        if name in EVENT_SOUNDS:
            self.game.mixer.play(name, position)

        if name == "explosion":
            light = self.game.scene.world.get_light(position)
            self.particles.add_explosion(position, light)
        if is_own:
            if name == "hurt":
                self.game.player.hurt_time = HURT_TIME
            return
        entity = self.entities.get(id)
        if entity and name == "swing":
            entity.swing = SWING_TIME
        elif entity and name == "hurt":
            entity.hurt = HURT_TIME

    def update(self) -> None:
        delta_time = min(self.game.delta_time * 0.001, 0.1)
        self.swing = max(self.swing - delta_time, 0)

        player = self.game.player
        self.body.target = dvec3(player.position)
        self.body.target_yaw, self.body.pitch = player.yaw, player.pitch
        self.body.update(delta_time)
        self.body.position = dvec3(player.position)  # No delay for ourselves
        self.body.swing = self.swing
        # The light changes smoothly, and not at each voxel
        world, progress = self.game.scene.world, 1 - exp(-8 * delta_time)
        self.body.update_light(world, progress)

        self.particles.update(delta_time)
        for entity in self.entities.values():
            steps, was_exploding = entity.steps, entity.was_exploding
            entity.update(delta_time)
            entity.update_light(world, progress)
            if entity.is_burning:
                self.particles.add_flames(entity.position, entity.light, delta_time)
            self.play_sounds(entity, steps, was_exploding, delta_time)

    def play_sounds(
        self, entity: Entity, steps: int, was_exploding: bool, delta_time: float
    ) -> None:
        """Steps, growls... These are not sent by the server: we guess them."""
        if entity.kind == TNT:
            entity.fuse -= delta_time
            if self.game.time >= entity.next_fuse_sound:
                entity.next_fuse_sound = self.game.time + FUSE_SOUND_TIME
                self.game.mixer.play("fuse", entity.position)
            return
        if entity.kind == ITEM:
            return
        if entity.steps != steps and entity.kind != ARROW:
            x, y, z = (floor(axis) for axis in entity.position)
            world = self.game.scene.world
            is_in_water = is_water(world.get_voxel(x, y, z))
            ground = get_ground(world, entity.position, PLAYER_WIDTH)
            # No step when flying
            if is_in_water or ground:
                self.game.mixer.play_step(ground, entity.position, is_in_water)
        if entity.is_exploding and not was_exploding:
            self.game.mixer.play("fuse", entity.position)
        entity.was_exploding = entity.is_exploding
        # A growl every 7 seconds on average, and less for the animals
        if entity.kind in VOICES:
            is_animal = entity.kind in ANIMALS
            if random() < delta_time / (18 if is_animal else 7):
                volume = 0.5 if is_animal else 1.0
                self.game.mixer.play(VOICES[entity.kind], entity.position, volume)

    def get_target(self) -> Entity | None:
        """Returns the closest monster in front of the player, if no voxel hides it."""
        player = self.game.player
        origin, direction = player.eye, dvec3(player.forward)
        handler = self.game.scene.world.voxel_handler
        closest = handler.voxel_distance if handler.voxel_id else MAX_RAY_DISTANCE
        target = None
        for entity in self.entities.values():
            if entity.kind in (PLAYER, ARROW, TNT, ITEM):
                continue
            # Go through the box: enter it on the 3 axes before leaving it on one
            enter, leave = 0.0, closest
            width, height = (0.55, 1.4) if entity.kind in ANIMALS else (0.3, 1.8)
            for axis, size in ((0, width), (1, 0.0), (2, width)):
                low = entity.position[axis] - size
                high = entity.position[axis] + (height if axis == 1 else size)
                speed = direction[axis] if abs(direction[axis]) > 1e-9 else 1e-9
                near, far = (low - origin[axis]) / speed, (high - origin[axis]) / speed
                enter, leave = max(enter, min(near, far)), min(leave, max(near, far))
            if enter < leave:
                closest, target = enter, entity
        return target

    def render(self) -> None:
        eye, time = self.game.player.eye, self.game.time
        parts = []
        for entity in self.entities.values():
            if hypot(*(entity.position - eye)) < 200:
                parts += entity.get_parts(eye, time)
        parts += self.particles.get_parts(eye)
        self.mesh.draw(parts)
        self.render_items(eye)
        self.render_tnt(eye)
        self.render_drops(eye)

    def render_items(self, eye: dvec3) -> None:
        """Draws what the other players hold."""
        self.game.shader.model["light_distance"] = 1.0
        for entity in self.entities.values():
            if entity.kind != PLAYER or not entity.item:
                continue
            if hypot(*(entity.position - eye)) > ITEM_DISTANCE:
                continue
            red = 1.0 if entity.hurt > 0 else 0.0
            if entity.item == Item.BOW.value:
                matrix = translate(entity.hand, vec3(-2, 0, 0))
                self.game.scene.hand.mesh.draw(BOW, matrix, entity.light, red)
                continue
            matrix = translate(entity.hand, vec3(3, 1, 0))
            matrix = scale(matrix, vec3(0.75 if is_flat(entity.item) else 0.4))
            self.game.scene.hand.mesh.draw(entity.item, matrix, entity.light, red)

    def render_drops(self, eye: dvec3) -> None:
        """The items on the ground: they turn, and go up and down."""
        for entity in self.entities.values():
            distance = hypot(*(entity.position - eye))
            if entity.kind != ITEM or distance > ITEM_DISTANCE:
                continue
            time = self.game.time + entity.id * 0.7  # Not all together
            is_image = is_flat(entity.item)
            height = 0.26 + 0.06 * sin(time * 2.5)
            matrix = translate(vec3(entity.position - eye) + vec3(0, height, 0))
            matrix = rotate(matrix, time * 1.2, vec3(0, 1, 0))
            matrix = scale(matrix, vec3((0.4 if is_image else 0.26) / 16))
            # A big stack looks like a small pile
            copies = 1 + (entity.count > 1) + (entity.count > 16)
            for i in range(copies):
                offset = vec3(i * 2, i * 3, i * 3) if is_image else vec3(i * 5, i * 6, i * 5)
                self.game.scene.hand.mesh.draw(
                    entity.item, translate(matrix, offset), entity.light
                )

    def render_tnt(self, eye: dvec3) -> None:
        """The TNT that is lit: it flashes, faster and faster, and grows at the end."""
        for entity in self.entities.values():
            if entity.kind != TNT:
                continue
            fuse = max(entity.fuse, 0)
            is_white = sin(28 / (fuse + 0.5)) > 0
            size = 1 + 0.25 * max(1 - fuse / 0.3, 0)
            matrix = translate(vec3(entity.position - eye) + vec3(0, 0.5, 0))
            matrix = scale(matrix, vec3(size / 16))
            # A negative redness is white (see entity.frag)
            self.game.scene.hand.mesh.draw(
                Texture.TNT.value, matrix, entity.light, -float(is_white)
            )

    def render_shadows(self) -> None:
        """Draws what is close enough to have a shadow, with our own body."""
        eye, time = self.game.player.eye, self.game.time
        parts = self.body.get_parts(eye, time)
        for entity in self.entities.values():
            if hypot(*(entity.position - eye)) < ENTITY_SHADOW_DISTANCE:
                parts += entity.get_parts(eye, time)
        self.mesh.draw(parts, is_shadow=True)
