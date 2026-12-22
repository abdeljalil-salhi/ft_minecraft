from functools import cache
from gc import collect
from sys import exit
from typing import Callable

from pygame import (
    ACTIVEEVENT,
    DOUBLEBUF,
    FULLSCREEN,
    GL_CONTEXT_MAJOR_VERSION,
    GL_CONTEXT_MINOR_VERSION,
    GL_CONTEXT_PROFILE_CORE,
    GL_CONTEXT_PROFILE_MASK,
    GL_DEPTH_SIZE,
    K_ESCAPE,
    KMOD_SHIFT,
    KEYDOWN,
    MOUSEBUTTONDOWN,
    OPENGL,
    QUIT,
    K_F3,
    K_RETURN,
    K_TAB,
    K_c,
    K_f,
    K_g,
    K_h,
    K_o,
    K_p,
    K_t,
    K_1,
    K_2,
    K_3,
    K_4,
    K_5,
    K_6,
    K_7,
    K_8,
    K_9,
    K_0,
    init,
    quit,
    display,
    event,
    mouse,
    time,
)
from moderngl import BLEND, CULL_FACE, DEPTH_TEST, create_context

from objects.chat import Chat
from objects.cursor import Cursor
from objects.inventory import Inventory
from objects.inventory_screen import InventoryScreen
from objects.loading_screen import LoadingScreen
from objects.menu import Menu
from settings import WINDOW_RESOLUTION, WINDOW_TITLE
from srcs.mixer import Mixer
from srcs.network import ConnectionFailed, Network, start_local_server
from srcs.options import Options
from srcs.player import Player
from srcs.scene import Scene
from srcs.shader import Shader
from srcs.textures import Textures
from srcs.utils import hide_cursor, show_cursor
from srcs.worlds import WorldFile

SLOT_KEYS = (K_1, K_2, K_3, K_4, K_5, K_6, K_7, K_8, K_9, K_0)


class Engine:
    """
    The window, and what lives as long as it: images, shaders, sounds, menu.

    A game is created when the player chooses a world, and forgotten when they leave it.
    So there are 3 situations:
        - the main menu:    `scene` is None
        - loading a world:  `loading` is not None
        - playing:          `is_playing`, and the menu can be open over the game (pause)
    """

    def __init__(self) -> None:
        init()
        self.create_window()
        self.grab_mouse()
        self.context = create_context()
        # DEPTH_TEST:
        #     Ensures that fragments (pixels) that are closer to the camera are drawn in front of those that are farther away.
        # CULL_FACE:
        #     Discards faces of triangles that are not visible to the camera, improving performance.
        # BLEND:
        #     Allows for transparency effects by blending the color of a fragment with the color of the pixel already in the framebuffer.
        self.context.enable(
            flags=DEPTH_TEST | CULL_FACE | BLEND
        )  # correctly (depth), efficiently (culling), beautifully (blending)
        # What is not used anymore is deleted by `context.gc()`, called at each frame.
        # Not automatically: it could happen in another thread, and OpenGL forbids it.
        # So never call `release` on these objects: forgetting them is enough
        self.context.gc_mode = "context_gc"

        self.clock = time.Clock()
        self.delta_time = 0.0
        self.time = 0.0
        self.is_running = True

        self.shading_mode = 2
        self.textures_enabled = True

        self.options = Options.load()
        self.textures = Textures(self)
        self.shader = Shader(self)
        self.shader.chunk["shading_mode"].value = self.shading_mode
        self.shader.chunk["textures_enabled"].value = self.textures_enabled
        self.mixer = Mixer(self)
        self.cursor = Cursor(self)

        self.loading: LoadingScreen = None
        self.forget_game()
        self.menu = Menu(self)
        self.menu.open("main")

    def create_window(
        self, size: tuple = WINDOW_RESOLUTION, flags: int = FULLSCREEN
    ) -> None:
        # Use OpenGL 3.3 Core Profile (removes deprecated functionality from earlier versions)
        display.gl_set_attribute(GL_CONTEXT_MAJOR_VERSION, 3)
        display.gl_set_attribute(GL_CONTEXT_MINOR_VERSION, 3)
        display.gl_set_attribute(GL_CONTEXT_PROFILE_MASK, GL_CONTEXT_PROFILE_CORE)

        # Set the depth buffer size to 24 bits
        # This is important for 3D rendering to avoid z-fighting
        display.gl_set_attribute(GL_DEPTH_SIZE, 24)

        display.set_mode(
            size, flags=flags | OPENGL | DOUBLEBUF
        )  # double buffering for smoother rendering

    def grab_mouse(self) -> None:
        event.set_grab(True)  # locks the mouse to the window
        mouse.set_visible(False)
        mouse.set_pos(WINDOW_RESOLUTION.x // 2, WINDOW_RESOLUTION.y // 2)
        hide_cursor()

    def get_textures_enabled(self) -> bool:
        return self.textures_enabled

    @cache
    def get_window_resolution(self) -> tuple[int, int]:
        """
        The real size, in pixels. It can be different from WINDOW_RESOLUTION: in
        fullscreen, the system chooses the closest size that the screen supports.
        """
        return self.context.screen.size

    # ---------------------------------------------------------------- Games

    @property
    def is_playing(self) -> bool:
        return self.scene is not None and self.loading is None

    @property
    def is_paused(self) -> bool:
        """The time only stops if we are alone on our own server."""
        return self.menu.is_open and self.network.process is not None

    @property
    def has_cursor(self) -> bool:
        """The mouse moves the cursor instead of the camera."""
        return self.menu.is_open or (
            self.is_playing and (self.inventory_screen.is_open or self.chat.is_open)
        )

    def play_alone(self, world: WorldFile) -> None:
        """Opens one of our worlds, or creates it."""

        def connect() -> Network:
            process, port = start_local_server(world)
            try:
                return Network("127.0.0.1", port, self.options.name, process)
            except ConnectionFailed:
                process.terminate()
                raise

        self.load(connect)

    def join(self, host: str, port: int) -> None:
        """Opens the world of a server."""
        self.load(lambda: Network(host, port, self.options.name))

    def load(self, connect: Callable[[], Network]) -> None:
        self.menu.close()
        self.loading = LoadingScreen(self, connect)

    def create_game(self, network: Network) -> None:
        """The world is known, but its chunks still have to be loaded."""
        self.network = network
        self.player = Player(self)
        self.inventory = Inventory(self)
        self.shader.set_projection(self.player.matrix_projection)
        self.shader.set_render_distance(self.options.render_distance)
        self.scene = Scene(self)
        self.inventory_screen = InventoryScreen(self)
        self.chat = Chat(self)

    def start_game(self) -> None:
        """The chunks around the player are ready."""
        self.loading = None
        self.player.on_init()
        self.update_pause()
        mouse.get_rel()  # Forget the previous movement

    def leave_game(self, error: str = None) -> None:
        """Returns to the main menu, and shows the error if there is one."""
        if self.is_playing:
            if self.chat.is_open:
                self.chat.close()
            if self.inventory_screen.is_open:
                self.inventory_screen.close()  # Puts back what the cursor holds
            self.network.next_move = 0.0  # Now
            self.send_player()
        if self.scene:
            self.scene.world.stop()
        if self.network:
            self.network.close()
        self.loading = None
        self.forget_game()
        self.menu.close()
        self.menu.open("main")
        if error:
            self.menu.open("message", error)

    def forget_game(self) -> None:
        self.network: Network = None
        self.player: Player = None
        self.inventory: Inventory = None
        self.scene: Scene = None
        self.inventory_screen: InventoryScreen = None
        self.chat: Chat = None
        # These objects know each other, so Python doesn't delete them immediately. They
        # use a lot of memory: don't wait
        collect()

    def update_pause(self) -> None:
        """Must be called when the menu is opened or closed."""
        if self.is_playing and self.network.process:
            self.network.send({"type": "pause", "value": self.menu.is_open})

    def change_option(self, name: str, value) -> None:
        """Changes a setting, saves it, and applies it immediately."""
        setattr(self.options, name, value)
        self.options.save()
        if not self.is_playing:
            return
        if name == "render_distance":
            self.shader.set_render_distance(value)
            self.scene.world.set_render_distance(value)
        elif name == "fov":
            self.player.set_fov(value)
            self.shader.set_projection(self.player.matrix_projection)

    def stop(self) -> None:
        self.is_running = False

    # ---------------------------------------------------------------- Each frame

    def update(self) -> None:
        if self.has_cursor:
            self.cursor.update()
        if self.menu.is_open:
            self.menu.update()

        if self.loading:
            self.loading.update()
        # Not `elif`: when the loading ends, the world must be updated before its first image
        if self.is_playing:
            self.update_game()

        # The menu doesn't need more, and the computer can rest
        max_fps = 60 if self.menu.is_open else 0
        self.delta_time = self.clock.tick(max_fps)
        self.time = time.get_ticks() * 0.001
        self.context.gc()
        display.set_caption(f"{WINDOW_TITLE} - {self.clock.get_fps():.0f}fps")

    def update_game(self) -> None:
        self.handle_messages()
        if not self.network.is_connected:
            self.leave_game("The connection with the server was lost.")
            return
        if self.is_paused:
            self.scene.world.stream()  # The render distance can change
        else:
            self.player.update()
            self.shader.update()
            self.scene.update()
            self.send_player()
        self.network.flush()

    def send_player(self) -> None:
        self.network.send_move(self.player.position, self.player.yaw, self.player.pitch)
        self.inventory.send_changes()

    def handle_messages(self) -> None:
        """Applies what the server sent since the last frame."""
        for message in self.network.receive():
            match message["type"]:
                case "state":
                    self.scene.entities.set_state(message)
                    self.scene.sky.receive_time(message["time"])
                    self.scene.chest_lids.receive(message["chests"])
                    self.scene.rain.is_bad = message["bad_weather"]
                case "edits":
                    self.scene.world.set_voxels(message["voxels"])
                case "event":
                    self.scene.entities.play_event(message)
                case "chest":
                    self.inventory_screen.receive_chest(message["slots"], message["furnace"])
                case "held":
                    self.inventory_screen.receive_held(message["stack"])
                case "items":
                    self.mixer.play("pickup", volume=0.6)
                    for id, count in message["stacks"]:
                        self.inventory.receive(id, count)
                case "message":
                    self.scene.hud.add_message(message["text"])
                case "sleep":
                    self.player.is_sleeping = message["value"]
                case "teleport":
                    self.player.teleport(message["position"])
                case "respawn":
                    self.player.respawn(message["position"])
                    self.scene.hud.show_death()

    def render(self) -> None:
        if self.is_playing:
            self.scene.render()
        self.context.screen.use()
        self.context.disable(DEPTH_TEST)
        if self.loading:
            self.loading.render()
        elif self.menu.is_open:
            self.menu.render()
        self.context.enable(DEPTH_TEST)
        display.flip()

    def handle_events(self) -> None:
        for e in event.get():
            if e.type == QUIT:
                self.stop()
            elif e.type == ACTIVEEVENT:
                if e.gain:
                    mouse.set_visible(False)
                    hide_cursor()
                else:
                    mouse.set_visible(True)
                    show_cursor()
            elif self.loading:
                if e.type == KEYDOWN and e.key == K_ESCAPE:
                    self.loading.cancel()
            elif self.menu.is_open:
                self.menu.handle_event(e)
            else:
                self.handle_game_event(e)

    def handle_game_event(self, e: event.Event) -> None:
        if self.chat.is_open:
            self.chat.handle_event(e)
            return
        if e.type == KEYDOWN:
            if e.key == K_ESCAPE:
                if self.inventory_screen.is_open:
                    self.inventory_screen.toggle()
                else:
                    self.cursor.center()
                    self.menu.open("pause")
            elif e.key == K_h:
                self.shading_mode = (self.shading_mode - 1) % 3
                self.shader.chunk["shading_mode"].value = self.shading_mode
            elif e.key == K_t:
                self.textures_enabled = not self.textures_enabled
                self.shader.chunk["textures_enabled"].value = self.textures_enabled
            elif e.key == K_o:
                self.change_option("ssao", not self.options.ssao)
            elif e.key == K_p:
                self.change_option("shadows", not self.options.shadows)
            elif e.key == K_F3:
                self.change_option("show_stats", not self.options.show_stats)
            elif e.key == K_c:
                self.inventory_screen.toggle()
            elif e.key == K_g and not self.inventory_screen.is_open:
                self.inventory.throw_selected_item(bool(e.mod & KMOD_SHIFT))
            elif e.key == K_RETURN and not self.inventory_screen.is_open:
                self.chat.open()
            elif e.key == K_TAB:
                self.scene.hud.show_players ^= True
            elif e.key == K_f:
                self.player.toggle_flying()
            elif e.key in SLOT_KEYS:
                self.inventory.select_slot(SLOT_KEYS.index(e.key))
        elif not self.inventory_screen.is_open:
            self.player.handle_mouse_events(e)
        elif e.type == MOUSEBUTTONDOWN:
            self.inventory_screen.click(e.button)

    def run(self) -> None:
        while self.is_running:
            self.handle_events()
            self.update()
            self.render()
            self.mixer.update()
        if self.loading:
            self.loading.stop()
        self.leave_game()
        self.mixer.stop()
        show_cursor()
        quit()
        exit()
