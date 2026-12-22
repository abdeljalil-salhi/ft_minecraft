"""
Creates the ambient music of the biomes and the sound effects, from simple waves.

Run it from the root of the project: python3 tools/make_sounds.py
It needs soundfile (pip install soundfile). The game itself doesn't.
"""

from os import makedirs

import numpy as np
import soundfile

RATE = 44100
rng = np.random.default_rng(3)


def times(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def noise(seconds: float, low: float, high: float) -> np.ndarray:
    """Random noise, keeping only the frequencies between low and high (in Hz)."""
    size = int(seconds * RATE)
    spectrum = np.fft.rfft(rng.standard_normal(size))
    frequencies = np.fft.rfftfreq(size, 1 / RATE)
    spectrum *= np.exp(-((low / np.maximum(frequencies, 1)) ** 4))
    spectrum *= np.exp(-((frequencies / high) ** 4))
    sound = np.fft.irfft(spectrum, size)
    return sound / np.abs(sound).max()


def fade_out(seconds: float, speed: float) -> np.ndarray:
    """Volume going down from 1 to 0, without a click at the start and at the end."""
    t = times(seconds)
    return np.exp(-t * speed) * np.minimum(t / 0.004, 1) * np.minimum((seconds - t) / 0.02, 1)


def slide(seconds: float, start: float, end: float) -> np.ndarray:
    """A note whose frequency goes from start to end, with some harmonics."""
    frequency = start * (end / start) ** (times(seconds) / seconds)
    phase = 2 * np.pi * np.cumsum(frequency) / RATE
    return np.sin(phase) + 0.5 * np.sin(2 * phase) + 0.3 * np.sin(3 * phase)


def save(name: str, sound: np.ndarray, volume: float) -> None:
    sound = sound / np.abs(sound).max() * volume
    with soundfile.SoundFile(
        f"assets/sounds/{name}.ogg", "w", RATE, sound.ndim, format="OGG", subtype="VORBIS"
    ) as file:
        # By small blocks: libsndfile crashes with a big one
        for start in range(0, len(sound), 8192):
            file.write(sound[start : start + 8192])


def make_music(name: str, chords: list, bells: list, wind: tuple, bell_volume: float):
    """
    A calm loop: long chords, a few random notes, and some wind or water behind.
    Everything that goes over the end continues at the start, so the loop is invisible.

    Notes are in semitones from A (220 Hz).
    """
    chord_time = 8.0
    size = int(chord_time * len(chords) * RATE)
    music = np.zeros((size, 2))

    def add(sound: np.ndarray, start: float, balance: float) -> None:
        index = (int(start * RATE) + np.arange(len(sound))) % size
        music[index, 0] += sound * (1 - balance)
        music[index, 1] += sound * balance

    t = times(chord_time + 4)
    volume = np.sin(np.pi * t / t[-1]) ** 2
    for i, chord in enumerate(chords):
        for note in chord:
            frequency = 220 * 2 ** (note / 12)
            for detune in (-0.4, 0.4):  # 2 close notes sound warmer than 1
                wave = np.sin(2 * np.pi * (frequency + detune) * t)
                wave += 0.25 * np.sin(4 * np.pi * (frequency + detune) * t)
                add(wave * volume * 0.16, i * chord_time, 0.5 + detune * 0.6)

    for _ in range(len(chords) * 3):
        t = times(4)
        frequency = 440 * 2 ** (rng.choice(bells) / 12)
        bell = np.sin(2 * np.pi * frequency * t) + 0.3 * np.sin(6 * np.pi * frequency * t)
        start = rng.integers(0, len(chords) * 16) * 0.5  # On the rhythm
        add(bell * fade_out(4, 1.6) * bell_volume, start, rng.uniform(0.2, 0.8))

    low, high, wind_volume = wind
    seconds = size / RATE
    # A whole number of periods: it loops too
    waves = 0.6 + 0.4 * np.sin(2 * np.pi * 5 * times(seconds) / seconds)
    for side in range(2):
        music[:, side] += noise(seconds, low, high)[:size] * waves * wind_volume
    save(f"music/{name}", music, 0.7)


# How each ground sounds under the feet:
#   count, length: number of crunches in each part of the step, and their duration
#   low, ratio: they contain the frequencies from low to low * ratio
#   spread: how long the heel and the toes take, 1 is normal
#   weight: volume of the low sound made by the body
#   notes: frequencies that resonate, for what is hollow
GROUNDS = {
    "ground": dict(count=70, length=(0.006, 0.02), low=(300, 1200), ratio=4, spread=1.0, weight=0.25),
    "stone": dict(count=30, length=(0.004, 0.012), low=(900, 2200), ratio=3, spread=0.5, weight=0.35),
    "sand": dict(count=160, length=(0.015, 0.04), low=(1200, 2600), ratio=3, spread=1.5, weight=0.10),
    "wood": dict(count=25, length=(0.006, 0.018), low=(300, 900), ratio=3, spread=0.7, weight=0.30,
                 notes=(105, 170, 265)),
    "snow": dict(count=45, length=(0.008, 0.025), low=(500, 1000), ratio=2, spread=1.7, weight=0.20),
}


def make_step(count, length, low, ratio, spread, weight, notes=()) -> np.ndarray:
    """
    A step: the heel, then the toes. Each one is made of many tiny crunches at random
    times, because a single burst of noise sounds like a knock.
    """
    seconds = 0.32
    t = times(seconds)
    step = np.zeros(len(t))
    hollow = np.zeros(len(t))
    toes = rng.uniform(0.11, 0.14)
    for center, width, volume in ((0.05, 0.018, 1.0), (toes, 0.028, 0.7)):
        for _ in range(count):
            duration = rng.uniform(*length)
            start_frequency = rng.uniform(*low)
            grain = noise(duration, start_frequency, start_frequency * ratio)
            grain *= np.sin(np.pi * times(duration) / duration) ** 2  # Soft start and end
            start = min(max(rng.normal(center, width * spread), 0), seconds - 0.05)
            index = int(start * RATE)
            step[index : index + len(grain)] += grain * volume * rng.uniform(0.2, 1)
        # A slow start here too: a sudden one would be a knock on a door
        since = np.maximum(t - center + 0.02, 0)
        shape = (1 - np.exp(-since / 0.012)) * np.exp(-since * 38)
        for note in notes:
            note *= rng.uniform(0.94, 1.06)
            hollow += np.sin(2 * np.pi * note * since) * shape * volume / len(notes)

    step /= np.abs(step).max()
    if notes:
        step = 0.6 * step + hollow / np.abs(hollow).max()
    # The weight of the body, quiet and without a sudden start
    step += weight * noise(seconds, 50, 180) * np.exp(-(((t - 0.055) / 0.022) ** 2))
    step *= np.minimum((seconds - t) / 0.02, 1)
    # The same average volume for all of them
    step *= 0.065 / np.sqrt(np.mean(step**2))
    return step


makedirs("assets/sounds/music", exist_ok=True)

make_music("swamp", [(-12, -5, 0, 3), (-14, -5, 1, 2), (-12, -4, 0, 3), (-13, -6, -1, 2)],
           [0, 3, 6, 7], (200, 700, 0.35), 0.10)
make_music("savanna", [(-12, 0, 4, 7), (-7, 0, 5, 9), (-12, 0, 4, 9), (-5, 2, 7, 11)],
           [0, 2, 4, 7, 9, 12], (900, 3000, 0.10), 0.22)
make_music("desert", [(-12, 0, 1, 7), (-12, 0, 4, 7), (-11, 1, 5, 8), (-12, 0, 1, 7)],
           [0, 1, 4, 5, 7, 8, 12], (300, 1200, 0.30), 0.18)
make_music("canyon", [(-17, -5, 0, 7), (-19, -7, 0, 5), (-17, -5, 2, 7), (-14, -2, 3, 5)],
           [0, 3, 5, 7, 10], (150, 600, 0.40), 0.20)
make_music("mountain", [(-12, 0, 7, 14), (-16, -4, 3, 11), (-9, 3, 7, 10), (-14, -2, 5, 9)],
           [7, 10, 12, 14, 19, 22], (400, 2000, 0.40), 0.14)

for ground, sound in GROUNDS.items():
    for i in range(5):
        step = make_step(**sound)
        save(f"step_{ground}_{i}", step, np.abs(step).max())
t = times(0.55)
save("swim", noise(0.55, 250, 1400) * np.sin(np.pi * t / t[-1]) ** 2, 0.5)
save("splash", noise(0.8, 300, 3500) * fade_out(0.8, 6), 0.8)
t = times(0.18)
save("swing", noise(0.18, 700, 2600) * np.sin(np.pi * t / t[-1]) ** 2, 0.4)
save("hurt", slide(0.22, 300, 130) * fade_out(0.22, 9) + 0.6 * noise(0.22, 100, 900) * fade_out(0.22, 20), 0.7)
save("death", slide(0.7, 240, 60) * fade_out(0.7, 4), 0.7)
t = times(1.3)
growl = slide(1.3, 95, 68) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t))
save("zombie", (growl + 0.4 * noise(1.3, 100, 700)) * np.sin(np.pi * t / t[-1]), 0.6)
t = times(1.5)
save("fuse", noise(1.5, 2500, 9000) * (0.2 + 0.8 * t / t[-1]) * np.minimum((1.5 - t) / 0.02, 1), 0.5)
boom = noise(1.8, 20, 300) * fade_out(1.8, 3) + 0.4 * noise(1.8, 200, 3000) * fade_out(1.8, 9)
save("explosion", np.tanh(3 * boom), 0.95)

make_music("forest", [(-12, -5, 4, 11), (-7, 0, 4, 9), (-3, 0, 7, 12), (-5, 2, 7, 11), (-10, 2, 5, 9), (-5, -1, 2, 7)],
           [0, 2, 4, 7, 11, 12, 14], (1500, 5000, 0.07), 0.20)
make_music("sakura", [(-12, -5, 0, 7), (-8, -1, 4, 11), (-7, 0, 5, 12), (-5, 2, 7, 9)],
           [0, 2, 7, 9, 12, 14, 19, 21], (1200, 4000, 0.05), 0.26)

t = times(0.3)
save("bow", slide(0.3, 190, 120) * fade_out(0.3, 14) + 0.5 * noise(0.3, 800, 4000) * fade_out(0.3, 18), 0.5)
save("arrow", noise(0.15, 200, 1500) * fade_out(0.15, 35) + slide(0.15, 160, 110) * fade_out(0.15, 30), 0.6)

make_music("nether", [(-24, -17, -12, -9), (-23, -17, -11, -8), (-26, -19, -14, -11), (-24, -18, -12, -6)],
           [-12, -9, -6, -5, 0], (60, 350, 0.55), 0.16)
t = times(1.4)
wobble = 1 + 0.03 * np.sin(2 * np.pi * 7 * t)
save("portal", np.sin(2 * np.pi * np.cumsum(180 * 2 ** t * wobble) / RATE) * np.sin(np.pi * t / t[-1]) ** 2, 0.5)
# A creak, then the lid touches the box
t = times(0.45)
creak = np.sin(2 * np.pi * np.cumsum(95 + 60 * t + 12 * np.sin(2 * np.pi * 23 * t)) / RATE)
creak = np.tanh(4 * creak) * np.sin(np.pi * t / t[-1]) ** 2
save("chest_open", 0.5 * creak + 0.5 * noise(0.45, 300, 1800) * creak ** 2, 0.35)
knock = slide(0.25, 170, 90) * fade_out(0.25, 22) + 0.7 * noise(0.25, 150, 1200) * fade_out(0.25, 35)
save("chest_close", knock, 0.45)
door = 0.35 * creak[: len(knock)] + 0.8 * knock
save("door", door, 0.45)
# Some small bites
bites = noise(0.6, 900, 5000) * np.abs(np.sin(2 * np.pi * 5 * times(0.6))) ** 6
save("eat", bites * np.minimum((0.6 - times(0.6)) / 0.1, 1), 0.4)


def voice(seconds: float, start: float, end: float, tremble: float, speed: float):
    """The cry of an animal: a note that trembles, louder in the middle."""
    t = times(seconds)
    note = start + (end - start) * t / seconds + tremble * np.sin(2 * np.pi * speed * t)
    phase = 2 * np.pi * np.cumsum(note) / RATE
    sound = sum(np.sin(i * phase) / i for i in range(1, 9))
    return sound * np.sin(np.pi * t / seconds) ** 0.6


save("cow", voice(1.2, 125, 98, 2, 6), 0.5)
save("sheep", voice(0.8, 330, 290, 22, 11), 0.35)
oink = voice(0.18, 170, 240, 20, 40) + 0.8 * noise(0.18, 200, 1500)
save("pig", np.concatenate((oink, np.zeros(2500), oink * 0.8)), 0.35)
# A loop: this noise is made of whole waves, so its end continues with its start
drops = np.abs(noise(5, 0.5, 9)) * 0.3 + 0.7
save("rain", noise(5, 700, 7000) * drops + 0.35 * noise(5, 150, 900), 0.5)
save("pickup", slide(0.09, 420, 980) * fade_out(0.09, 35), 0.4)
save("click", slide(0.06, 900, 520) * fade_out(0.06, 70), 0.5)
