"""4.0 «Diseños»: how TeleGraph looks, chosen by each person on each device. No I/O at import.

The catalogue is shared by every TeleGraph 4 product (iPhone and iPad, Android, the watches, the TV,
desktop and Linux), so a design means the same thing everywhere and the designs people make later
can travel between products. This module has no dependency beyond the standard library: the 4.0 of
another product copies it (or imports it from the core once the core takes it) as it is.

Three lines of code draw the designs that come with the app:

- ``web``: TeleGraph's web interface (``web/``), the line of 3.x;
- ``classic``: the native interface with TeleGraph's own terminal look (the «4 alfa» line);
- ``modern``: the native interface with the system's controls and movements (the «4 beta» line).

A product joins «Diseños» by listing in ``PRODUCTS`` the designs it can draw; the choice, the
marker file and the API (``designs``, ``design``) stay the same everywhere.

Later, people will make, name, save and share their own designs. They will live as JSON files in
``CUSTOM_FOLDER`` inside the app's private data folder, one per design::

    {"format": 1, "id": "<uuid>", "name": "<given by the person>", "base": "classic",
     "look": {<Personalization values: palette, accent, corners, font, background…>}}

``base`` names the built-in design (one of the three lines) that draws it, so a custom design works
on every product that draws its base."""

from dataclasses import dataclass

# The file in the app's private data folder holding the chosen design's id. Without it, DEFAULT.
# (The name comes from the hidden test switch of the first 4.0 builds, which left it empty.)
MARKER = 'interfaz-nativa'
# Written once the welcome screen (the first time the app opens) has been answered.
WELCOME = 'bienvenida'
CUSTOM_FOLDER = 'disenos'
DEFAULT = 'web'


@dataclass(frozen=True)
class Design:
    id: str
    name: str      # a key of the interface's texts (Spanish, as strings.MOBILE)
    note: str      # one line describing it, also a text key
    native: bool   # drawn by the product's native interface, so it needs the native shell


BUILTIN = (
    Design('web', 'Web', 'La interfaz de todas las versiones de TeleGraph, dibujada como una página web.', False),
    Design('classic', 'Clásico', 'El aspecto de terminal de TeleGraph, con los controles del propio sistema.', True),
    Design('modern', 'Moderno', 'Una interfaz redondeada con los movimientos del sistema.', True),
)
BY_ID = {design.id: design for design in BUILTIN}

# The designs each TeleGraph 4 product draws, by the system name the core knows it by (Core.system).
# An empty tuple: the product keeps its own interface for now and does not offer «Diseños».
PRODUCTS = {
    'iOS': ('web', 'classic', 'modern'),       # iPhone and iPad (SwiftUI)
    'Android': ('web', 'classic', 'modern'),   # phones and tablets (Jetpack Compose)
    'macOS': ('web',),                         # the mobile app run on a computer, for development
    'Windows': ('web',),
    'Linux': ('web',),
    'watchOS': (),
    'Wear OS': (),
    'tvOS': (),
}


def chosen(text):
    """The design an existing marker holds; an empty or unknown one is the classic design."""
    text = (text or '').strip()
    return text if text in BY_ID else 'classic'


def available(design_id, system, shell):
    """Whether ``system`` can show the design now; native ones need the native shell running."""
    design = BY_ID.get(design_id)
    return bool(design) and design_id in PRODUCTS.get(system, (DEFAULT,)) and (shell or not design.native)


def listing(system, shell):
    """Every built-in design with whether this device can show it, as the API returns them."""
    return [{'id': design.id, 'name': design.name, 'note': design.note, 'builtin': True,
             'native': design.native, 'available': available(design.id, system, shell)}
            for design in BUILTIN]
