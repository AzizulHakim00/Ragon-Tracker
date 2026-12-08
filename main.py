"""Rajon Tracker desktop entry point. Run python main.py on Windows."""
import argparse
import os
from pathlib import Path
import sys
import tempfile


def run_app(self_test=False, screenshot=None):
    from PySide6.QtCore import QLockFile
    from PySide6.QtGui import QIcon, QFontDatabase
    from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
    import config
    import database
    from services.runtime import configure_logging, load_setup_profile, load_stylesheet
    from ui.dialogs import OnboardingDialog
    from ui.main_window import MainWindow

    app = QApplication([sys.argv[0]])
    if self_test:
        fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf", "consola.ttf", "consolab.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / name))
    app.setApplicationName(config.APP_NAME)
    app.setApplicationVersion(config.APP_VERSION)
    app.setOrganizationName('Rajon Tracker')
    app.setStyle('Fusion')
    app.setWindowIcon(QIcon(config.ICON_PATH))
    app.setStyleSheet(load_stylesheet())
    logger = configure_logging()
    lock = QLockFile(str(Path(config.APP_DATA_DIR) / 'instance.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        if not self_test:
            QMessageBox.information(None, config.APP_NAME, 'Rajon Tracker is already running. Open its existing window from the taskbar.')
        return 2
    try:
        if sys.platform == 'win32':
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(config.APP_ID)
        database.init_db()
        recovered = database.recover_interrupted_sessions()
        if self_test:
            database.save_settings({'university_name': 'Example University', 'display_name': 'Alex',
                                    'onboarding_complete': '1', 'record_activity': '0'})
            database.add_project('Research & writing', 'Independent research project', 'normal')
            database.add_project('Final assessment', 'Exam mode demonstration', 'exam')
        elif database.get_setting('onboarding_complete', '0') != '1':
            suggestions = load_setup_profile()
            dialog = OnboardingDialog()
            if suggestions.get('university_name'):
                dialog.university_input.setText(suggestions['university_name'])
            if suggestions.get('display_name'):
                dialog.name_input.setText(suggestions['display_name'])
            if dialog.exec() != QDialog.Accepted:
                return 0

        window = MainWindow()

        def report_unhandled(exc_type, exc, traceback):
            logger.error('Unhandled application error', exc_info=(exc_type, exc, traceback))
            QMessageBox.critical(window, config.APP_NAME, 'That action could not be completed. Your saved data is preserved. Please restart the app if the problem continues. Diagnostic details are in the app data folder under logs.')

        if not self_test:
            sys.excepthook = report_unhandled
        window.show()
        if self_test:
            from PySide6.QtMultimedia import QMediaFormat
            assert QMediaFormat.VideoCodec.MPEG4 in QMediaFormat().supportedVideoCodecs(
                QMediaFormat.ConversionMode.Encode), "MP4 video encoder is unavailable"
            app.processEvents()
            if screenshot:
                Path(screenshot).parent.mkdir(parents=True, exist_ok=True)
                if not window.grab().save(str(screenshot)):
                    raise RuntimeError('Screenshot could not be saved')
            assert len(database.get_projects()) == 2
            assert window.isVisible()
            window.hide()
            print(f'Rajon Tracker {config.APP_VERSION}: isolated startup self-test passed', flush=True)
            return 0
        if recovered:
            window.statusBar().showMessage(f'Recovered {recovered} interrupted session(s). Saved time is preserved; select a project to continue.', 15000)
        return app.exec()
    except Exception:
        logger.exception('Application startup failed')
        if self_test:
            raise
        QMessageBox.critical(None, config.APP_NAME, 'Rajon Tracker could not start. Your data has not been reset. Check the log in the app data folder for details.')
        return 1
    finally:
        lock.unlock()
        if self_test:
            import logging
            logging.shutdown()


def main():
    parser = argparse.ArgumentParser(description='Rajon Tracker for Windows')
    parser.add_argument('--self-test', action='store_true', help='Run an isolated, noninteractive startup check')
    parser.add_argument('--screenshot', type=Path, help='Save the self-test dashboard image')
    args = parser.parse_args()
    if args.self_test:
        with tempfile.TemporaryDirectory(prefix='rajon-self-test-') as folder:
            os.environ['RAJON_TRACKER_DATA_DIR'] = folder
            os.environ['QT_QPA_PLATFORM'] = 'offscreen'
            return run_app(True, args.screenshot)
    return run_app()


if __name__ == '__main__':
    raise SystemExit(main())
