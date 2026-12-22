"""
The time of the day, used by the server (monsters) and by the clients (light, sky).

It's a number between 0 and 1: 0 is midnight, 0.25 the sunrise, 0.5 noon, 0.75 the sunset.
"""

from math import cos, pi, sin

from glm import normalize, vec3

START_TIME = 0.3  # When a new world begins: in the morning
MORNING = 0.27  # When the players wake up
TILT = 0.35  # The sun is never exactly above us: there is always a bit of shadow


def get_sun_direction(time: float) -> vec3:
    """From the ground to the sun. It rises on the side of +X, and sets on the side of -X."""
    angle = (time - 0.25) * 2 * pi
    return normalize(vec3(cos(angle), sin(angle), TILT))


def get_moon_direction(time: float) -> vec3:
    """The moon is on the other side: 12 hours later than the sun."""
    return get_sun_direction(time + 0.5)


def is_night(time: float) -> bool:
    """When it's dark enough for the monsters: a bit after the sunset."""
    return get_sun_direction(time).y < -0.1


def get_clock(time: float) -> str:
    """Hours and minutes, like 18:30."""
    minutes = int(time * 24 * 60)
    return f"{minutes // 60:02}:{minutes % 60:02}"
