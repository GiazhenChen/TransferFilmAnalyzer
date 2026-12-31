import sys

from PySide6.QtWidgets import QApplication

from .window import Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("TransferFilmAnalyzer")
    window = Window()
    bounds = app.primaryScreen().availableGeometry()
    window.resize(min(window.width(), bounds.width() - 40),
                  min(window.height(), bounds.height() - 60))
    window.show()
    if len(sys.argv) > 1:
        window.import_paths(sys.argv[1:])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
