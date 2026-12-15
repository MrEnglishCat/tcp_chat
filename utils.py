import sys

RESET = "\033[0m"
COLORS = {
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
}

if not sys.stdout.isatty():
    COLORS = {k: "" for k in COLORS}
    RESET = ""


def generate_service_message(
    message: str, frame: str = "blue", text: str = "green"
) -> str:
    title = " Service Message "
    width = max(len(message), len(title)) + 4

    top = title.center(width, "*")
    middle_text = message.center(width - 2)
    bottom = "*" * width

    frame_color, text_color = COLORS[frame], COLORS[text]
    return "\n".join(
        [
            f"{frame_color}{top}{RESET}",
            f"{frame_color}*{RESET}{text_color}{middle_text}{RESET}{frame_color}*{RESET}",
            f"{frame_color}{bottom}{RESET}",
        ]
    )
