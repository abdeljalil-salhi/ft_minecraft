from dataclasses import asdict, dataclass, fields
from getpass import getuser
from json import dump, load

from settings import FOV_DEGREES, KEYBOARD_QWERTY, RENDER_DISTANCE

PATH = "options.json"

# Name: (minimum, maximum)
LIMITS = {
    "render_distance": (3, 16),
    "fov": (40, 90),
    "music": (0, 100),
    "effects": (0, 100),
    "sensitivity": (10, 300),
}


@dataclass
class Options:
    """What the player can change in the menu. The default values are in settings.py."""

    name: str = ""
    render_distance: int = RENDER_DISTANCE  # In chunks
    fov: int = int(FOV_DEGREES)  # Vertical, in degrees
    shadows: bool = True
    ssao: bool = True
    soft_image: bool = True
    antialiasing: bool = True
    show_stats: bool = True
    music: int = 100  # In percents, like the ones below
    effects: int = 100
    sensitivity: int = 100
    qwerty: bool = KEYBOARD_QWERTY
    address: str = ""  # Of the last server

    @classmethod
    def load(cls) -> "Options":
        """Reads the file. What is missing or wrong keeps its default value."""
        options = cls(name=getuser())
        try:
            with open(PATH) as file:
                saved = load(file)
        except (OSError, ValueError):
            return options
        for field in fields(cls):
            value = saved.get(field.name) if isinstance(saved, dict) else None
            if type(value) is not field.type:
                continue
            if field.name in LIMITS:
                low, high = LIMITS[field.name]
                value = min(max(value, low), high)
            setattr(options, field.name, value)
        return options

    def save(self) -> None:
        try:
            with open(PATH, "w") as file:
                dump(asdict(self), file, indent=4)
        except OSError as error:
            print(f"The settings could not be saved: {error}")
