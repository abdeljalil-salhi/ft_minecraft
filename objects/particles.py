from math import cos, pi, sin
from random import uniform

from glm import dvec3, rotate, scale, translate, vec3

FIRE, SMOKE = 25, 27  # See assets/entities.png
MAX_PARTICLES = 600


class Particle:
    """A small cube that flies for a moment, and gets smaller."""

    def __init__(self, position: dvec3, speed: float, texture: int, life: float) -> None:
        self.position = dvec3(position)
        # A random direction, more often to the top than to the bottom
        angle, height = uniform(-pi, pi), uniform(-0.4, 1)
        self.velocity = dvec3(cos(angle), height, sin(angle)) * speed
        self.texture = texture
        self.life = self.remaining = life
        self.size = uniform(0.25, 0.6)
        self.angle = uniform(0, pi)

    def update(self, delta_time: float) -> None:
        self.remaining -= delta_time
        self.velocity *= 0.05**delta_time  # The air slows it down
        if self.texture == SMOKE:
            self.velocity.y += 2 * delta_time
        self.position += self.velocity * delta_time

    def get_part(self, eye: dvec3) -> tuple:
        """Same format as `Entity.get_parts`."""
        matrix = translate(vec3(self.position - eye))
        matrix = rotate(matrix, self.angle + self.remaining, vec3(0.6, 0.8, 0))
        size = self.size * min(self.remaining / self.life * 2, 1)
        return scale(matrix, vec3(size)), self.texture, 0.0


class Particles:
    """The fire and the smoke of the explosions. Only the client knows them."""

    def __init__(self) -> None:
        self.particles: list[Particle] = []

    def add_explosion(self, position: dvec3) -> None:
        for _ in range(35):
            self.particles.append(Particle(position, uniform(4, 16), FIRE, uniform(0.3, 0.7)))
        for _ in range(45):
            self.particles.append(Particle(position, uniform(2, 11), SMOKE, uniform(0.8, 2.2)))
        self.particles = self.particles[-MAX_PARTICLES:]

    def update(self, delta_time: float) -> None:
        for particle in self.particles:
            particle.update(delta_time)
        self.particles = [p for p in self.particles if p.remaining > 0]

    def get_parts(self, eye: dvec3) -> list[tuple]:
        return [particle.get_part(eye) for particle in self.particles]
