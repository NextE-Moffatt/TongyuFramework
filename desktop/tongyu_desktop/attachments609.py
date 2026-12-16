"""Qt attachment input. The selected file paths stay local; content is read only
through the existing user-authorized workspace tool lease."""
from PySide6.QtWidgets import QPlainTextEdit
from PySide6.QtCore import QTimer

class AttachmentInput(QPlainTextEdit):
    def __init__(self,handler,parent=None):
        super().__init__(parent);self.handler=handler;self.setAcceptDrops(True)
    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls():
            if all(u.isLocalFile() for u in event.mimeData().urls()):event.acceptProposedAction()
            else:event.ignore()
            return
        super().dragEnterEvent(event)
    def dragMoveEvent(self,event):
        if event.mimeData().hasUrls():
            if all(u.isLocalFile() for u in event.mimeData().urls()):event.acceptProposedAction()
            else:event.ignore()
            return
        super().dragMoveEvent(event)
    def dropEvent(self,event):
        if event.mimeData().hasUrls():
            if all(u.isLocalFile() for u in event.mimeData().urls()):
                paths=[u.toLocalFile() for u in event.mimeData().urls()];event.acceptProposedAction();QTimer.singleShot(0,lambda:self.handler(paths))
            else:event.ignore()
            return
        super().dropEvent(event)
