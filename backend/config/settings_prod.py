"""Production uses the same validated environment configuration."""
import os

os.environ["DEBUG"] = "False"
from .settings import *  # noqa: F403,E402
