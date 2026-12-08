"""Run expensive report creation outside the GUI thread."""
from PySide6.QtCore import QObject, Signal, Slot


class ExportWorker(QObject):
    completed = Signal(str, str)

    def __init__(self, writer, project_id, filepath):
        super().__init__()
        self.writer = writer
        self.project_id = project_id
        self.filepath = filepath

    @Slot()
    def run(self):
        try:
            result = self.writer(self.project_id, self.filepath)
        except Exception as exc:
            self.completed.emit("", str(exc))
        else:
            self.completed.emit(str(result), "")
