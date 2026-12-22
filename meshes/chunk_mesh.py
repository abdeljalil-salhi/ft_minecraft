from typing import TYPE_CHECKING
from moderngl import Program
from numpy import ndarray

from meshes.base_mesh import BaseMesh

if TYPE_CHECKING:
    from srcs.engine import Engine


class ChunkMesh(BaseMesh):
    """
    The GPU side of a chunk. The vertices are built by `build_chunk_mesh`, usually in
    a worker thread, then sent to the GPU with `upload` by the main thread: OpenGL can
    only be used from the thread that created its context.
    """

    def __init__(self, game: "Engine", shader: Program) -> None:
        super().__init__()
        self.context = game.context
        self.shader = shader

        self.vbo_format = "1u4"
        self.attrs = ("packed_data",)
        self.vbo = None
        self.other_vao = None  # See `render_with`
        self.triangles = 0

    def upload(self, vertex_data: ndarray) -> None:
        """Replaces the mesh by the given vertices."""
        self.release()
        self.triangles = len(vertex_data) // 3
        if len(vertex_data) == 0:
            return  # Nothing visible, and OpenGL doesn't accept empty buffers
        self.vbo = self.context.buffer(vertex_data)
        self.vao = self.context.vertex_array(
            self.shader, [(self.vbo, self.vbo_format, *self.attrs)], skip_errors=True
        )

    def render_with(self, shader: Program) -> None:
        """Renders the mesh with another shader than its own (for the shadows)."""
        if self.other_vao is None:
            self.other_vao = self.context.vertex_array(
                shader, [(self.vbo, self.vbo_format, *self.attrs)]
            )
        self.other_vao.render()

    def release(self) -> None:
        """Frees the GPU memory."""
        if self.vao is not None:
            self.vao.release()
            self.vbo.release()
            self.vao = self.vbo = None
        if self.other_vao is not None:
            self.other_vao.release()
            self.other_vao = None
