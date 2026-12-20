from pathlib import Path

ASK_PROMPT = "what is the moon phase"
ASK_COMMAND = "ask"
SET_COMMAND = "set"
UNSET_COMMAND = "unset"
SET_ASSIGNMENT = "TAVILY_API_KEY=tvly-from-set"
UNSET_KEY = "TAVILY_API_KEY"
SELENE_BINARY = "selene"
SELENE_WRAPPER = Path(__file__).resolve().parents[2] / SELENE_BINARY
HELP_FLAG = "--help"
VERSION_FLAG = "--version"
CONFIG_COMMAND = "config"
USAGE_PREFIX = "usage: selene"
VERSION_PREFIX = "selene version:"
BINARY_PATH_PREFIX = "BINARY_PATH:"
CONFIG_DIR_PREFIX = "CONFIG_DIRECTORY:"
PATHS_HEADER = "----PATHS-----------------"
CONFIG_VALUES_HEADER = "----CONFIG VALUES---------"
AVAILABLE_TOOLS_HEADER = "----AVAILABLE TOOLS-------"
INDEXES_HEADER = "----KNOWLEDGE INDEXES-----"
CONFIG_SECTION_HEADERS = (
    PATHS_HEADER,
    CONFIG_VALUES_HEADER,
    AVAILABLE_TOOLS_HEADER,
    INDEXES_HEADER,
)
NO_TOOLS_MESSAGE = "No tools available."
HELP_TAGLINE = "Death Dealer, Elder Slayer, Silent Watcher"
