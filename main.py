"""Just Dance Video Converter — entry point."""

import sys

from PyQt6.QtWidgets import QApplication

from ui.main_window import VideoConverterWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Just Dance Video Converter")
    app.setOrganizationName("JustDanceModding")

    window = VideoConverterWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
