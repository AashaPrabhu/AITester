"""Phase 2 handshake: python -m tools.check_llm"""
import sys

from tools import config, generate_plan
from tools.net import ToolError

try:
    print(generate_plan.check_connection(config.load()))
except ToolError as err:
    sys.exit(f"Error: {err}")
