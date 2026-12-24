import sys
import webbrowser

from PySide6 import QtCore, QtGui


def open_url(url: str) -> bool:
    """Open a URL with the native mechanism available on the current platform."""
    if sys.platform == "android":
        return QtGui.QDesktopServices.openUrl(QtCore.QUrl(url))

    return webbrowser.open_new_tab(url)
