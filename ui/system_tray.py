"""AIA - System tray icon and menu."""
import os

from PyQt6.QtGui import QIcon, QAction, QPixmap, QPainter, QColor, QFont
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from PyQt6.QtWidgets import QSystemTrayIcon, QMenu


def _default_icon(enabled=True):
    """Generate a simple 'A' icon programmatically (no asset file needed)."""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QColor(0, 120, 215) if enabled else QColor(128, 128, 128)
    painter.setBrush(color)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(2, 2, 60, 60)
    painter.setPen(QColor(255, 255, 255))
    font = QFont("Segoe UI", 30, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "A")
    painter.end()
    return QIcon(pix)


class SystemTray(QObject):
    settings_requested = pyqtSignal()
    toggle_requested = pyqtSignal()
    exit_requested = pyqtSignal()

    def __init__(self, app_dir):
        super().__init__()
        icon_path = os.path.join(app_dir, "assets", "icon.ico")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else _default_icon(True)

        self.tray = QSystemTrayIcon(icon)
        self.tray.setToolTip("AIA — AI Assistant")

        menu = QMenu()
        self.toggle_action = QAction("Disable")
        self.toggle_action.triggered.connect(self.toggle_requested.emit)
        menu.addAction(self.toggle_action)

        settings_action = QAction("Settings…")
        settings_action.triggered.connect(self.settings_requested.emit)
        menu.addAction(settings_action)

        menu.addSeparator()
        exit_action = QAction("Exit")
        exit_action.triggered.connect(self.exit_requested.emit)
        menu.addAction(exit_action)

        # Keep references alive
        self._menu = menu
        self._actions = [self.toggle_action, settings_action, exit_action]

        self.tray.setContextMenu(menu)
        self.tray.show()

    def set_enabled_state(self, enabled):
        self.toggle_action.setText("Disable" if enabled else "Enable")
        self.tray.setIcon(_default_icon(enabled))
        self.tray.setToolTip(
            "AIA — AI Assistant" + ("" if enabled else " (disabled)")
        )

    def notify(self, title, message, ms=2500):
        self.tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, ms)

    def hide(self):
        self.tray.hide()
