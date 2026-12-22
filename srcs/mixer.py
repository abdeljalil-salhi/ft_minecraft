from math import hypot
from random import choice
from threading import Thread
from typing import TYPE_CHECKING

from glm import dot, dvec3
from pygame import error, mixer

from objects.texturing import STEP_SOUNDS, VOXEL_STEP_SOUNDS
from srcs.biomes import Biome, get_column

if TYPE_CHECKING:
    from srcs.engine import Engine

MUSIC = {
    Biome.FOREST: "music/forest",
    Biome.SAKURA: "music/sakura",
    Biome.SWAMP: "music/swamp",
    Biome.SAVANNA: "music/savanna",
    Biome.DESERT: "music/desert",
    Biome.CANYON: "music/canyon",
    Biome.MOUNTAIN: "music/mountain",
    Biome.NETHER: "music/nether",
}
STEPS = {  # 5 different ones for each ground, to be less repetitive
    ground: [f"step_{ground}_{i}" for i in range(5)] for ground in ("ground", *STEP_SOUNDS)
}
EFFECTS = (
    *(name for names in STEPS.values() for name in names),
    *("swim", "splash", "swing", "hurt", "death"),
    *("zombie", "fuse", "explosion", "bow", "arrow", "portal", "click"),
    *("chest_open", "chest_close", "door", "pickup", "eat"),
    *("cow", "pig", "sheep", "rain"),
)

MUSIC_VOLUME = 0.45
MENU_BIOME = Biome.FOREST  # Its music is also the one of the menu
FADE_TIME = 5.0  # Seconds to go from a music to another
BIOME_DELAY = 2.0  # Seconds in a biome before changing the music
STEP_VOLUME = 0.2
OTHERS_STEP_VOLUME = 0.5  # Before the effect of the distance
RAIN_VOLUME = 0.4
SWIM_VOLUME = 1.75  # Swimming is louder than walking
HEARING_DISTANCE = 32.0  # The sounds further than that are silent


class Mixer:
    """
    Handles sound playback in the game: a music for each biome, and the sound effects.

    Without any audio device, the game must still work: everything is just silent.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.is_enabled = False
        try:
            # Initialize the pygame mixer for sound playback
            mixer.init()
            mixer.set_num_channels(32)
            # The first channels are only for the music, 1 per biome
            mixer.set_reserved(len(Biome) + 1)  # And 1 for the rain

            self.effects = {
                name: mixer.Sound(f"assets/sounds/{name}.ogg") for name in EFFECTS
            }
            # Load and configure the sounds for harvesting and placing a block
            self.effects["harvest"] = mixer.Sound("assets/sounds/harvest.wav")
            self.effects["put"] = mixer.Sound("assets/sounds/put.wav")
            self.is_enabled = True
        except (error, OSError) as problem:
            print(f"No sound: {problem}")

        self.music: dict[Biome, mixer.Sound] = {}
        self.volumes = {biome: 0.0 for biome in Biome}
        self.loading: set[Biome] = set()
        self.biome: Biome = None  # Its music is playing
        self.next_biome: Biome = None  # Where the player is
        self.next_biome_time = 0.0  # Time spent in it

    # ---------------------------------------------------------------- Music

    def update(self) -> None:
        """Chooses the music from the biome, and moves the volumes. Called every frame."""
        if not self.is_enabled:
            return
        delta_time = min(self.game.delta_time * 0.001, 0.1)
        biome = MENU_BIOME
        is_underwater = False
        if self.game.is_playing:
            position = self.game.player.position
            x, z = int(position.x // 1), int(position.z // 1)
            biome = Biome(get_column(self.game.network.seed, x, z)[1])
            is_underwater = self.game.player.is_underwater
        self.update_rain()
        music_volume = MUSIC_VOLUME * self.game.options.music / 100

        # Don't change when only crossing a small part of a biome
        self.next_biome_time += delta_time
        if biome != self.next_biome:
            self.next_biome, self.next_biome_time = biome, 0.0
        if self.biome is None or self.next_biome_time > BIOME_DELAY:
            self.biome = self.next_biome

        if self.biome not in self.music:
            self.load_music(self.biome)

        # Both musics are heard during the transition: one goes up, the other goes down
        for biome, sound in list(self.music.items()):
            target = 0.0
            if biome == self.biome:
                target = 0.4 if is_underwater else 1.0
            step = delta_time / FADE_TIME
            change = min(max(target - self.volumes[biome], -step), step)
            self.volumes[biome] += change

            channel = mixer.Channel(biome.value)
            channel.set_volume(self.volumes[biome] * music_volume)
            if self.volumes[biome] > 0 and not channel.get_busy():
                channel.play(sound, loops=-1)
                channel.set_volume(self.volumes[biome] * music_volume)
            elif self.volumes[biome] <= 0 and channel.get_busy():
                channel.stop()

    def update_rain(self) -> None:
        volume = 0.0
        if self.game.is_playing and not self.game.is_paused:
            volume = self.game.scene.rain.volume * RAIN_VOLUME * self.game.options.effects / 100
            if self.game.player.is_underwater:
                volume *= 0.3
        channel = mixer.Channel(len(Biome))
        if volume > 0 and not channel.get_busy():
            channel.play(self.effects["rain"], loops=-1)
        elif volume <= 0 and channel.get_busy():
            channel.stop()
        channel.set_volume(volume)

    def load_music(self, biome: Biome) -> None:
        """Reading a long file takes time: done in another thread, to not freeze."""
        if biome in self.loading:
            return
        self.loading.add(biome)

        def load() -> None:
            try:
                self.music[biome] = mixer.Sound(f"assets/sounds/{MUSIC[biome]}.ogg")
            except (error, OSError) as problem:
                print(f"Can't play the music of {biome.name}: {problem}")

        Thread(target=load, daemon=True).start()

    # ---------------------------------------------------------------- Effects

    def play(self, name: str, position: dvec3 = None, volume: float = 1.0) -> None:
        """
        Plays a sound effect.

        Args:
            name (str): One of EFFECTS, "harvest" or "put".
            position (dvec3): Where it comes from. None for our own sounds.
            volume (float): Between 0 and 1.
        """
        if not self.is_enabled:
            return
        left = right = volume
        if position is not None:
            offset = position - self.game.player.eye
            distance = hypot(*offset)
            if distance >= HEARING_DISTANCE:
                return
            volume *= (1 - distance / HEARING_DISTANCE) ** 2
            # Louder in the ear that is on its side
            side = dot(offset, dvec3(self.game.player.right)) / max(distance, 1.0)
            left = volume * min(1 - 0.7 * side, 1.0)
            right = volume * min(1 + 0.7 * side, 1.0)

        left *= self.game.options.effects / 100
        right *= self.game.options.effects / 100
        channel = mixer.find_channel()
        if channel:  # None if too many sounds are already playing
            channel.play(self.effects[name])
            channel.set_volume(left, right)

    def play_step(
        self, voxel_id: int, position: dvec3 = None, is_in_water: bool = False
    ) -> None:
        """Plays a step on the given voxel. Without a position, it's our own step."""
        ground = VOXEL_STEP_SOUNDS.get(voxel_id, "ground")
        name = "swim" if is_in_water else choice(STEPS[ground])
        volume = STEP_VOLUME if position is None else OTHERS_STEP_VOLUME
        if is_in_water:
            volume *= SWIM_VOLUME
        self.play(name, position, volume)

    def stop(self) -> None:
        if self.is_enabled:
            mixer.stop()
