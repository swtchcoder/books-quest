import os
import shutil
import sys
import typing
from pathlib import Path

MODE: typing.Literal["frozen", "unfrozen"] = "unfrozen"
IS_ANDROID = sys.platform == "android"
_DEFAULT_SOURCE_PATH = Path(__file__).resolve().parents[2]
# python-for-android's Qt bootstrap exposes the unpacked project root and the
# writable files directory through these variables.
SOURCE_PATH = (
    Path(os.environ["ANDROID_APP_PATH"])
    if IS_ANDROID and os.environ.get("ANDROID_APP_PATH")
    else _DEFAULT_SOURCE_PATH
)


def _get_android_base_path() -> str:
    """Return a writable, private application directory on Android."""
    android_private = os.environ.get("ANDROID_PRIVATE")
    if android_private:
        return android_private

    try:
        from PySide6 import QtCore

        QtCore.QCoreApplication.setOrganizationName("SoloEnder")
        QtCore.QCoreApplication.setApplicationName("BooksQuest")
        location = QtCore.QStandardPaths.writableLocation(
            QtCore.QStandardPaths.StandardLocation.AppDataLocation
        )
        if location:
            return location
    except (ImportError, RuntimeError):
        # QStandardPaths can be unavailable during very early startup. The
        # Python home directory is a writable fallback on python-for-android.
        pass

    return str(Path.home() / ".local" / "share" / "BooksQuest")


def get_base_path(mode: typing.Literal["frozen", "unfrozen"] = "unfrozen") -> str:
    """
    Return the directory used for the application data.

    Desktop builds keep their historical layout. Android builds use Qt's
    private app-data location because the installation directory is read-only.
    """
    if IS_ANDROID:
        return _get_android_base_path()

    if mode == "frozen":
        path = Path(sys.executable).parents[0]

    elif mode == "unfrozen":
        path = SOURCE_PATH

    else:
        raise ValueError(f"Invalid value given for argument <mode> : '{mode}'")

    return str(path)


def _copy_file(source: Path, destination: Path) -> None:
    if not source.is_file() or source.resolve() == destination.resolve():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def _copy_tree(source: Path, destination: Path) -> None:
    if not source.is_dir() or source.resolve() == destination.resolve():
        return
    shutil.copytree(source, destination, dirs_exist_ok=True)


def ensure_android_layout() -> None:
    """Copy read-only resources into Android's writable app-data directory.

    User data is deliberately not copied or overwritten. Static resources are
    refreshed on startup so application updates can add or change assets.
    """
    if not IS_ANDROID:
        return

    source_app = SOURCE_PATH / "app"
    target_app = Path(APP_PATH)
    target_app.mkdir(parents=True, exist_ok=True)

    for filename in ("indexes.json", "app_infos.json"):
        _copy_file(source_app / filename, target_app / filename)

    _copy_tree(source_app / "assets", target_app / "assets")
    _copy_tree(
        source_app / "data" / "app_data" / "static",
        target_app / "data" / "app_data" / "static",
    )

    # Installation metadata belongs to the user, not to the packaged assets.
    _copy_file(
        source_app / "data" / "app_data" / "installation_infos.json",
        target_app / "data" / "app_data" / "installation_infos.json",
    )

    for relative_path in (
        "logs",
        "tmp",
        "data/user_data",
        "data/user_data/books_data",
        "data/user_data/books_data/covers",
        "data/user_data/bookshelves_data",
        "data/user_data/bookshelves_data/covers",
    ):
        (target_app / relative_path).mkdir(parents=True, exist_ok=True)


BASE_PATH = get_base_path(MODE)
APP_PATH = os.path.join(BASE_PATH, "app")
RESS_INDEXES_FILEPATH = os.path.join(APP_PATH, "indexes.json")
