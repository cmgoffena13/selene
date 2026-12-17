MAIN_COLOR = "#0E76D3"
BACKGROUND_COLOR = "#020303"
SURFACE_COLOR = "#1B2126"
BORDER_COLOR = "#295A86"
PANEL_COLOR = "#2C4053"
FOOTER_TEXT_COLOR = "#B8C4CE"

TEXTUAL_ANSI = {
    "main": "ansi_white",
    "background": "ansi_black",
    "surface": "ansi_bright_black",
    "border": "ansi_white",
    "panel": "ansi_bright_black",
}


def _is_truecolor(color_system: object) -> bool:
    normalized = getattr(color_system, "value", None) or str(color_system or "")
    return "truecolor" in str(normalized).lower()


def textual_palette(color_system: object) -> dict[str, str]:
    palette = TEXTUAL_ANSI
    if _is_truecolor(color_system):
        palette = {
            "main": MAIN_COLOR,
            "background": BACKGROUND_COLOR,
            "surface": SURFACE_COLOR,
            "border": BORDER_COLOR,
            "panel": PANEL_COLOR,
        }
    return palette


def footer_theme_variables(palette: dict[str, str]) -> dict[str, str]:
    footer_text = FOOTER_TEXT_COLOR if palette["main"] == MAIN_COLOR else "ansi_white"
    return {
        "footer-key-foreground": footer_text,
        "footer-description-foreground": footer_text,
        "footer-background": palette["panel"],
    }
