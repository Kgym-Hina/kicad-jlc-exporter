"""NeXTJLC KiCad 10 external Action Plugin."""

from pathlib import Path
import sys


# KiCad can load a plugin directory's __init__.py as a standalone file. Make
# sibling modules importable in that loader as well as normal package imports.
_PLUGIN_DIRECTORY = str(Path(__file__).resolve().parent)
if _PLUGIN_DIRECTORY not in sys.path:
    sys.path.insert(0, _PLUGIN_DIRECTORY)

try:
    import pcbnew  # noqa: F401
except ImportError:
    # Allow conversion modules and their tests to be imported outside KiCad.
    pass
else:
    try:
        from .action import NextJlcAction
    except ImportError:  # pragma: no cover - supports KiCad's direct plugin loader
        from action import NextJlcAction

    NextJlcAction().register()
