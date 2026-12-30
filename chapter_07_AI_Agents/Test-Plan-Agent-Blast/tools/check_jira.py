"""Phase 2 handshake: python -m tools.check_jira"""
import sys

from tools import config, fetch_jira
from tools.net import ToolError

try:
    print(fetch_jira.check_connection(config.load()))
except ToolError as err:
    sys.exit(f"Error: {err}")
