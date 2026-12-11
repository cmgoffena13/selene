from pathlib import Path

ASK_PROMPT = "what is the moon phase"
ASK_COMMAND = "ask"
SELENE_BINARY = "selene"
SELENE_WRAPPER = Path(__file__).resolve().parents[2] / SELENE_BINARY
HELP_FLAG = "--help"
VERSION_FLAG = "--version"
INFO_FLAG = "--info"
USAGE_PREFIX = "usage: selene"
VERSION_PREFIX = "selene version:"
BINARY_PATH_PREFIX = "Binary path:"
CONFIG_DIR_PREFIX = "Config directory:"
HELP_TAGLINE = "Death Dealer, Elder Slayer, Silent Watcher"
