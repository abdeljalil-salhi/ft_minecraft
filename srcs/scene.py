from typing import TYPE_CHECKING

from objects.hand import Hand
from objects.hud import HUD
from objects.chest_lids import ChestLids
from objects.clouds import Clouds
from objects.cracks import Cracks
from objects.entities import Entities
from objects.rain import Rain
from objects.sky import Sky
from objects.voxel_marker import VoxelMarker
from srcs.renderer import Renderer
from srcs.world import World

if TYPE_CHECKING:
    from srcs.engine import Engine


class Scene:
    """
    Represents everything visible and interactive in the game world.
    Manages and updates world chunks, clouds, water, and markers.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game

        # Create the world which contains all terrain and chunk data
        self.world = World(self.game)

        # Create the HUD (heads-up display) for player stats, inventory, etc.
        self.hud = HUD(self.game, self.game.player)

        # Create the voxel marker (e.g., for block highlighting/placement)
        self.voxel_marker = VoxelMarker(self.world.voxel_handler)

        # On the voxel that is being dug
        self.cracks = Cracks(self.game)

        # The chests that are open
        self.chest_lids = ChestLids(self.game)

        # The time of the day, and the colors of everything
        self.sky = Sky(self.game)

        # Create cloud system (procedural sky clouds)
        self.clouds = Clouds(self.game)

        # The rain and the snow, that also make the sky darker
        self.rain = Rain(self.game)

        # The other players and the monsters
        self.entities = Entities(self.game)

        # Our own arm, and what it holds
        self.hand = Hand(self.game)

        # Draws everything above, with the shadows and the effects
        self.renderer = Renderer(self.game)

    def update(self) -> None:
        """
        Update the game world and all its dynamic components.
        Called once every frame before rendering.
        """
        self.rain.update()
        self.sky.update()  # The time passes
        self.world.update()  # Update world state (e.g., chunk loading, animations)
        self.voxel_marker.update()  # Update voxel marker position/visibility
        self.entities.update()  # Update the animations
        self.hand.update()
        self.chest_lids.update()
        self.clouds.update()  # Update clouds (e.g., animated movement)

    def render(self) -> None:
        """
        Render all components of the scene (see `Renderer` for the order).
        """
        self.renderer.render(self)
