"""Shared visual roles for MagMate's native Windows views."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    background: str
    paper: str
    ink: str
    muted: str
    line: str
    accent: str
    on_accent: str
    selected: str
    hover: str
    stripe: str
    amber: str
    warning: str
    error: str
    success: str
    scrollbar: str


LIGHT = Palette("#f3f6f4", "#ffffff", "#182723", "#526760", "#dce5df", "#146250", "#ffffff",
                "#e2f2e9", "#edf5f0", "#f7faf8", "#fff0d7", "#80510c", "#a13036", "#e3f3eb", "#adbbb4")
DARK = Palette("#101c19", "#182723", "#e4f0e9", "#adc0b7", "#354640", "#a2e3ca", "#101c19",
               "#25473b", "#20362e", "#1a2c26", "#382d1a", "#ffcf78", "#ff9f9e", "#244334", "#526961")
RAIL = "#102e2a"
RAIL_TEXT = "#e4f0e9"
RAIL_ACTIVE = "#25554a"


class Appearance:
    def __init__(self):
        self.dark = True

    def __getattr__(self, role):
        return getattr(DARK if self.dark else LIGHT, role)


theme = Appearance()
