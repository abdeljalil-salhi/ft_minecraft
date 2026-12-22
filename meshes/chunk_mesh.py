from typing import TYPE_CHECKING
from moderngl import Program, VertexArray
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
        self.face_starts: list[int] = None  # See `group_by_face`

    def upload(self, vertex_data: ndarray, face_starts: ndarray = None) -> None:
        """Replaces the mesh by the given vertices."""
        self.release()
        self.triangles = len(vertex_data) // 3
        self.face_starts = None if face_starts is None else face_starts.tolist()
        if len(vertex_data) == 0:
            return  # Nothing visible, and OpenGL doesn't accept empty buffers
        self.vbo = self.context.buffer(vertex_data)
        self.vao = self.context.vertex_array(
            self.shader, [(self.vbo, self.vbo_format, *self.attrs)], skip_errors=True
        )

    def render_faces(self, visible: tuple, vao: VertexArray = None) -> int:
        """
        Renders only some directions of faces.

        Args:
            visible (tuple): 7 booleans, one for each face_id

        Returns:
            int: The number of triangles rendered
        """
        vao = vao or self.vao
        vertices = 0
        face_id = 0
        while face_id < 7:
            if not visible[face_id]:
                face_id += 1
                continue
            # Directions that follow each other are rendered with a single call
            start = self.face_starts[face_id]
            while face_id < 7 and visible[face_id]:
                face_id += 1
            count = self.face_starts[face_id] - start
            if count:
                vao.render(vertices=count, first=start)
                vertices += count
        return vertices // 3

    def render_with(self, shader: Program, visible: tuple) -> None:
        """Same as `render_faces` with another shader than its own (for the shadows)."""
        if self.other_vao is None:
            self.other_vao = self.context.vertex_array(
                shader, [(self.vbo, self.vbo_format, *self.attrs)]
            )
        self.render_faces(visible, self.other_vao)

    def release(self) -> None:
        """Frees the GPU memory."""
        if self.vao is not None:
            self.vao.release()
            self.vbo.release()
            self.vao = self.vbo = None
        if self.other_vao is not None:
            self.other_vao.release()
            self.other_vao = None
