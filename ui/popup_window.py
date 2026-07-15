"""AIA - Result popup window (preview mode): Enter = apply, Esc = cancel."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, QPushButton,
)


class PopupWindow(QDialog):
    """Shows original + AI result. Emits apply_requested(text) on Enter/Apply."""

    apply_requested = pyqtSignal(str)

    def __init__(self, title="AIA", show_original=True, allow_apply=True):
        super().__init__()
        self.setWindowTitle(title)
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Dialog
        )
        self.setMinimumSize(360, 200)
        self.resize(440, 280)
        self._show_original = show_original
        self._allow_apply = allow_apply
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        if self._show_original:
            layout.addWidget(QLabel("Original:"))
            self.original_edit = QTextEdit()
            self.original_edit.setReadOnly(True)
            self.original_edit.setMaximumHeight(70)
            layout.addWidget(self.original_edit)
        else:
            self.original_edit = None

        layout.addWidget(QLabel("Result:"))
        self.result_edit = QTextEdit()
        layout.addWidget(self.result_edit)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.copy_btn = QPushButton("Copy")
        self.copy_btn.clicked.connect(self._on_copy)
        btn_row.addWidget(self.copy_btn)

        if self._allow_apply:
            self.apply_btn = QPushButton("Apply (Enter)")
            self.apply_btn.setDefault(True)
            self.apply_btn.clicked.connect(self._on_apply)
            btn_row.addWidget(self.apply_btn)

        self.cancel_btn = QPushButton("Close (Esc)")
        self.cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_btn)

        layout.addLayout(btn_row)

        if self._allow_apply:
            QShortcut(QKeySequence(Qt.Key.Key_Return), self, self._on_apply)

    def show_result(self, original, result):
        if self.original_edit is not None:
            self.original_edit.setPlainText(original)
        self.result_edit.setPlainText(result)
        self._center_on_screen()
        self.show()
        self.raise_()
        self.activateWindow()

    def _center_on_screen(self):
        screen = QGuiApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )

    def _on_apply(self):
        self.apply_requested.emit(self.result_edit.toPlainText())
        self.accept()

    def _on_copy(self):
        QGuiApplication.clipboard().setText(self.result_edit.toPlainText())
