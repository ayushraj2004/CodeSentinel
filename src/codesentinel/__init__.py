"""CodeSentinel: a local-first, multi-agent AI code reviewer."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("codesentinel")
except PackageNotFoundError:  # running from a raw checkout that was never pip-installed
    __version__ = "0.0.0+local"
