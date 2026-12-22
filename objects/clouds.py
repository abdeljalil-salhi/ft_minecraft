from typing import TYPE_CHECKING

from glm import vec3

from meshes.cloud_mesh import CloudMesh
from objects.texturing import CLOUD_COLOR, CLOUD_SPEED

if TYPE_CHECKING:
    from srcs.engine import Engine


class Clouds:
    """
    Manages the cloud system in the game world.
    Handles cloud updates and rendering.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game

        # Create the cloud mesh object, responsible for generating and rendering cloud geometry
        self.mesh = CloudMesh(game)

    def update(self) -> None:
        """
        Moves the clouds with the wind, and keeps them around the player.
        """
        drift = self.game.time * CLOUD_SPEED
        self.mesh.follow(self.game.player.position, drift)
        self.mesh.shader["drift"] = drift
        self.mesh.shader["camera"].write(vec3(self.game.player.eye))
        self.mesh.shader["cloud_color"] = CLOUD_COLOR

    def render(self) -> None:
        """
        Render the clouds by calling the mesh's render function.
        """
        self.mesh.render()
