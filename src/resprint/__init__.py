from importlib.metadata import PackageNotFoundError, version

__all__ = ["__version__"]

try:
    __version__ = version("resprint")
except PackageNotFoundError:
    __version__ = "uninstalled"
