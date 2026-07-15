"""AIA - Fullscreen translucent overlay for selecting a screen region (F5 OCR)."""
from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QGuiApplication
from PyQt6.QtWidgets import QWidget


class RegionSelector(QWidget):
    """Click-drag to select a region. Emits region_selected(x, y, w, h)."""

    region_selected = pyqtSignal(int, int, int, int)
    cancelled = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)

        # Cover all monitors (virtual desktop)
        virtual = QRect()
        for screen in QGuiApplication.screens():
            virtual = virtual.united(screen.geometry())
        self.setGeometry(virtual)

        self._origin = QPoint()
        self._current = QPoint()
        self._selecting = False

    def start(self):
        self._selecting = False
        self.showFullScreen()
        self.raise_()
        self.activateWindow()

    # --- Mouse events -----------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._current = self._origin
            self._selecting = True
            self.update()

    def mouseMoveEvent(self, event):
        if self._selecting:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._selecting:
            self._selecting = False
            rect = QRect(self._origin, self._current).normalized()
            self.hide()
            if rect.width() > 5 and rect.height() > 5:
                # Convert widget-local to global screen coords
                top_left = self.mapToGlobal(rect.topLeft())
                self.region_selected.emit(
                    top_left.x(), top_left.y(), rect.width(), rect.height()
                )
            else:
                self.cancelled.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()

    # --- Painting -----------------------------------------------------------
    def paintEvent(self, event):
        painter = QPainter(self)
        overlay = QColor(0, 0, 0, 100)
        painter.fillRect(self.rect(), overlay)

        if self._selecting:
            rect = QRect(self._origin, self._current).normalized()
            # Clear the selected region
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(rect, Qt.GlobalColor.transparent)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            # Border
            pen = QPen(QColor(0, 150, 255), 2)
            painter.setPen(pen)
            painter.drawRect(rect)
            # Size label
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(
                rect.bottomRight() + QPoint(6, 16),
                f"{rect.width()} x {rect.height()}",
            )
