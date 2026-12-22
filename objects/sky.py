from typing import TYPE_CHECKING

from glm import clamp, dot, mix, normalize, smoothstep, vec3

from objects.texturing import (
    CLOUD_COLOR,
    NETHER_COLOR,
    SKY_LIGHT,
    SKYBOX_COLOR,
    SUN_DIRECTION,
    SUN_LIGHT,
    UNDERWATER_COLOR,
)
from settings import DAY_LENGTH
from srcs.daytime import START_TIME, get_moon_direction, get_sun_direction
from srcs.nether import is_nether

if TYPE_CHECKING:
    from srcs.engine import Engine

ZENITH_COLOR = vec3(0.22, 0.47, 0.86)  # Above us, during the day
NIGHT_ZENITH_COLOR = vec3(0.010, 0.014, 0.045)
NIGHT_HORIZON_COLOR = vec3(0.045, 0.065, 0.135)
SUNSET_COLOR = vec3(1.0, 0.52, 0.24)
SUNSET_ZENITH_COLOR = vec3(0.24, 0.27, 0.52)

# Light on the voxels, in the other parts of the day (see objects/texturing.py)
SUNSET_LIGHT = vec3(1.0, 0.50, 0.22)
MOON_LIGHT = vec3(0.055, 0.080, 0.145)
SUNSET_SKY_LIGHT = vec3(0.27, 0.23, 0.30)
NIGHT_SKY_LIGHT = vec3(0.030, 0.042, 0.080)


def get_tint(light: vec3, day_light: vec3) -> vec3:
    """How much a color is changed by a light, compared to the day. For sRGB colors."""
    return (light / day_light) ** vec3(1 / 2.2)


class Sky:
    """
    The time of the day, and all the colors that depend on it.

    The server decides the time. Between its messages, it continues here at the same speed.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.bad_weather = 0.0  # From 0 to 1, see objects/rain.py
        self.is_synchronized = False  # True after the first message of the server
        self.set_time(START_TIME)

    def receive_time(self, time: float) -> None:
        """Called when the server gives its time."""
        # The shortest way: from 0.99 to 0.01, only 0.02 has passed
        late = (time - self.time + 0.5) % 1 - 0.5
        if not self.is_synchronized or abs(late) > 0.01:
            self.is_synchronized = True
            self.time = time
        else:
            self.time = (self.time + late * 0.1) % 1  # Not visible

    def update(self) -> None:
        seconds = self.game.delta_time * 0.001
        self.set_time((self.time + seconds / DAY_LENGTH) % 1)

    def set_time(self, time: float) -> None:
        self.time = time  # See srcs/daytime.py
        self.sun = get_sun_direction(time)
        self.moon = get_moon_direction(time)
        self.sunset_side = normalize(vec3(self.sun.x, 0, self.sun.z))
        self.is_nether = is_nether(self.game.player.position.x)
        if self.is_nether:
            self.set_nether_colors()
            return

        height = self.sun.y
        day = smoothstep(-0.18, 0.28, height)
        # 1 when the sun is on the horizon, and longer after the sunset than before it
        distance = height / 0.38 if height > 0 else -height / 0.26
        self.sunset = (1 - clamp(distance, 0.0, 1.0)) ** 1.5

        self.horizon = mix(NIGHT_HORIZON_COLOR, SKYBOX_COLOR, day)
        self.zenith = mix(NIGHT_ZENITH_COLOR, ZENITH_COLOR, day)
        self.zenith = mix(self.zenith, SUNSET_ZENITH_COLOR, self.sunset * 0.7)
        self.stars = 1 - smoothstep(-0.22, 0.0, height)

        # The sun and the moon exchange their roles when both are too low to give light: the
        # shadows can change their direction without being noticed
        if height > 0:
            self.light_direction = self.sun
            color = mix(SUNSET_LIGHT, SUN_LIGHT, smoothstep(0.05, 0.45, height))
            self.sun_light = color * smoothstep(0.0, 0.16, height)
        else:
            self.light_direction = self.moon
            self.sun_light = MOON_LIGHT * smoothstep(0.0, 0.2, -height)
        self.sky_light = mix(NIGHT_SKY_LIGHT, SKY_LIGHT, day)
        self.sky_light = mix(self.sky_light, SUNSET_SKY_LIGHT, self.sunset * 0.7)

        self.add_clouds()

        self.sky_tint = get_tint(self.sky_light, SKY_LIGHT)
        self.sun_tint = get_tint(self.sun_light, SUN_LIGHT)
        self.water_tint = self.sky_tint * 0.6 + self.sun_tint * 0.4
        self.cloud_color = CLOUD_COLOR * self.sky_tint * mix(0.55, 1.0, day)
        self.cloud_color = mix(self.cloud_color, vec3(1, 0.72, 0.6), self.sunset * 0.6)
        self.cloud_color *= 1 - 0.35 * self.bad_weather
        self.underwater_color = UNDERWATER_COLOR * self.sky_tint

    def add_clouds(self) -> None:
        """With a bad weather, the sky is gray and the sun gives less light."""
        amount = 0.88 * self.bad_weather
        brightness = dot(self.horizon, vec3(0.3, 0.6, 0.1))
        gray = vec3(0.66, 0.71, 0.78) * brightness
        self.horizon = mix(self.horizon, gray, amount)
        self.zenith = mix(self.zenith, gray * 0.72, amount)
        self.sunset *= 1 - amount
        self.stars *= 1 - self.bad_weather
        self.sun_light *= 1 - amount
        self.sky_light *= 1 - 0.2 * self.bad_weather

    def set_nether_colors(self) -> None:
        """There is no sky there: nothing depends on the time."""
        self.sunset = self.stars = 0.0
        self.horizon = self.zenith = NETHER_COLOR
        self.light_direction = SUN_DIRECTION
        self.sun_light, self.sky_light = SUN_LIGHT, SKY_LIGHT
        self.sky_tint = self.sun_tint = self.water_tint = vec3(1)
        self.cloud_color = CLOUD_COLOR
        self.underwater_color = UNDERWATER_COLOR

    def write_uniforms(self) -> None:
        """Gives the colors to the shaders. Must be called before rendering a frame."""
        shader = self.game.shader
        for program in (
            *(shader.chunk, shader.water, shader.clouds),
            *(shader.entity, shader.model, shader.sky),
        ):
            program["skybox_color"].write(self.horizon)
            program["sunset_color"].write(SUNSET_COLOR)
            program["sunset"] = self.sunset
            program["sunset_side"].write(self.sunset_side)
        for program in (shader.chunk, shader.water, shader.entity, shader.model):
            program["underwater_color"].write(self.underwater_color)

        shader.set_light(self.light_direction, self.sun_light, self.sky_light)
        for program in (shader.entity, shader.model):
            program["sun_direction"].write(self.light_direction)
            program["sun_tint"].write(self.sun_tint)
            program["sky_tint"].write(self.sky_tint)
        shader.set_light_levels(float(self.is_nether), self.game.scene.hand.get_light())
        shader.water["water_tint"].write(self.water_tint)
        shader.clouds["cloud_color"].write(self.cloud_color)

        shader.sky["zenith_color"].write(self.zenith)
        shader.sky["sun_position"].write(self.sun)
        shader.sky["moon_position"].write(self.moon)
        shader.sky["stars"] = self.stars
        shader.sky["clearness"] = max(1 - 1.2 * self.bad_weather, 0.0)
