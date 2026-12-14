from pathlib import Path

ASK_PROMPT = "what is the moon phase"
ASK_COMMAND = "ask"
SET_COMMAND = "set"
SET_ASSIGNMENT = "TAVILY_API_KEY=tvly-from-set"
SELENE_BINARY = "selene"
SELENE_WRAPPER = Path(__file__).resolve().parents[2] / SELENE_BINARY
HELP_FLAG = "--help"
VERSION_FLAG = "--version"
CONFIG_COMMAND = "config"
USAGE_PREFIX = "usage: selene"
VERSION_PREFIX = "selene version:"
BINARY_PATH_PREFIX = "BINARY_PATH:"
CONFIG_DIR_PREFIX = "CONFIG_DIRECTORY:"
CONFIG_VALUES_HEADER = "----CONFIG VALUES-----"
INDEXES_HEADER = "----INDEXES-----"
HELP_TAGLINE = "Death Dealer, Elder Slayer, Silent Watcher"
