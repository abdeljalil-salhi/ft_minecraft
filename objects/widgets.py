"""What the screens of the menu are made of. The positions are the bottom-left corners."""

from typing import TYPE_CHECKING, Callable

from pygame import K_BACKSPACE, KEYDOWN, TEXTINPUT
from pygame.event import Event

if TYPE_CHECKING:
    from objects.menu import Menu

NORMAL, HOVERED, DISABLED = range(3)  # See `Menu.get_button_image`


class Widget:
    def __init__(self, x: int, y: int, width: int, height: int) -> None:
        self.x, self.y = x, y
        self.width, self.height = width, height
        self.is_enabled = True

    def contains(self, x: int, y: int) -> bool:
        return 0 <= x - self.x < self.width and 0 <= y - self.y < self.height

    # What can happen to a widget. By default, nothing
    def press(self, x: int) -> None: ...

    def drag(self, x: int) -> None: ...

    def release(self) -> None: ...

    def handle_key(self, event: Event) -> None: ...

    def render(self, menu: "Menu", is_hovered: bool, is_focused: bool) -> None: ...


class Label(Widget):
    """A text, centered on x (or starting from it)."""

    def __init__(
        self,
        x: int,
        y: int,
        text: str,
        size: float = 1,
        opacity: float = 1.0,
        is_centered: bool = True,
    ) -> None:
        super().__init__(x, y, 0, 0)
        self.text, self.size, self.opacity = text, size, opacity
        self.is_centered = is_centered

    def render(self, menu: "Menu", is_hovered: bool, is_focused: bool) -> None:
        menu.render_text(
            self.x, self.y, self.text, self.size, self.opacity, self.is_centered
        )


class Button(Widget):
    def __init__(self, *rectangle: int, text: str, action: Callable) -> None:
        super().__init__(*rectangle)
        self.text, self.action = text, action

    def press(self, x: int) -> None:
        self.action()

    def render(self, menu: "Menu", is_hovered: bool, is_focused: bool) -> None:
        state = HOVERED if is_hovered else NORMAL
        image = menu.get_button_image(
            self.width, self.height, state if self.is_enabled else DISABLED
        )
        menu.render_image(self.x, self.y, self.width, self.height, image)
        menu.render_text(
            self.x + self.width / 2,
            self.y + self.height / 2 - 5 * menu.unit,
            self.text,
            opacity=1.0 if self.is_enabled else 0.45,
        )


class Slider(Widget):
    """A number chosen with the mouse. `change` is called when the button is released."""

    def __init__(
        self,
        *rectangle: int,
        text: Callable[[int], str],
        value: int,
        limits: tuple[int, int],
        change: Callable[[int], None],
    ) -> None:
        super().__init__(*rectangle)
        self.text, self.value, self.limits, self.change = text, value, limits, change

    def press(self, x: int) -> None:
        self.drag(x)

    def drag(self, x: int) -> None:
        low, high = self.limits
        handle = self.height * 0.4
        progress = (x - self.x - handle / 2) / (self.width - handle)
        self.value = round(low + min(max(progress, 0), 1) * (high - low))

    def release(self) -> None:
        self.change(self.value)

    def render(self, menu: "Menu", is_hovered: bool, is_focused: bool) -> None:
        low, high = self.limits
        image = menu.get_button_image(self.width, self.height, DISABLED)
        menu.render_image(self.x, self.y, self.width, self.height, image)
        handle = int(self.height * 0.4)
        x = self.x + (self.width - handle) * (self.value - low) / (high - low)
        state = HOVERED if is_hovered or is_focused else NORMAL
        image = menu.get_button_image(handle, self.height, state)
        menu.render_image(int(x), self.y, handle, self.height, image)
        menu.render_text(
            self.x + self.width / 2,
            self.y + self.height / 2 - 5 * menu.unit,
            self.text(self.value),
        )


class TextField(Widget):
    """A text written with the keyboard. `change` is called after each letter."""

    def __init__(
        self,
        *rectangle: int,
        text: str,
        max_length: int,
        hint: str = "",
        change: Callable[[str], None] = lambda text: None,
    ) -> None:
        super().__init__(*rectangle)
        self.text, self.max_length = text, max_length
        self.hint, self.change = hint, change

    def handle_key(self, event: Event) -> None:
        if event.type == TEXTINPUT:
            text = "".join(c for c in event.text if c.isprintable())
            self.text = (self.text + text)[: self.max_length]
        elif event.type == KEYDOWN and event.key == K_BACKSPACE:
            self.text = self.text[:-1]
        else:
            return
        self.change(self.text)

    def render(self, menu: "Menu", is_hovered: bool, is_focused: bool) -> None:
        unit = menu.unit
        shader = menu.game.shader
        border = menu.white if is_focused else menu.gray
        shader.render_2d_quad(self.x, self.y, self.width, self.height, border)
        shader.render_2d_quad(
            self.x + unit,
            self.y + unit,
            self.width - 2 * unit,
            self.height - 2 * unit,
            menu.black,
        )
        x, y = self.x + 5 * unit, self.y + self.height / 2 - 5 * unit
        # The cursor blinks at the end
        cursor = "_" if is_focused and menu.game.time % 1 < 0.5 else ""
        if self.text or is_focused:
            menu.render_text(x, y, self.text + cursor, is_centered=False)
        else:
            menu.render_text(x, y, self.hint, 1, 0.4, is_centered=False)


class WorldRow(Widget):
    """A world of the list."""

    def __init__(
        self, *rectangle: int, title: str, details: str, select: Callable
    ) -> None:
        super().__init__(*rectangle)
        self.title, self.details, self.select = title, details, select
        self.is_selected = False

    def press(self, x: int) -> None:
        self.select()

    def render(self, menu: "Menu", is_hovered: bool, is_focused: bool) -> None:
        unit = menu.unit
        shader = menu.game.shader
        if self.is_selected or is_hovered:
            border = menu.white if self.is_selected else menu.gray
            shader.render_2d_quad(self.x, self.y, self.width, self.height, border)
        shader.render_2d_quad(
            self.x + unit,
            self.y + unit,
            self.width - 2 * unit,
            self.height - 2 * unit,
            menu.black,
        )
        x = self.x + 6 * unit
        menu.render_text(x, self.y + 17 * unit, self.title, is_centered=False)
        menu.render_text(x, self.y + 5 * unit, self.details, 1, 0.5, is_centered=False)
