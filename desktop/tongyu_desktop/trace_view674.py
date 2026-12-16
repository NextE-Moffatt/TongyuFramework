"""Live trace viewer: no MathJax, raster cache, or per-block styling."""
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QTextBrowser


class TraceView674(QTextBrowser):
    def __init__(self):
        super().__init__()
        self._source=None
        self._follow=False
        self.setOpenLinks(False);self.setOpenExternalLinks(False)
        self.document().setDocumentMargin(8)

    def loadResource(self, resource_type, name):
        return None

    def render(self,source,follow=False):
        scroll=self.verticalScrollBar()
        if source==self._source:
            if follow and not self._follow:scroll.setValue(scroll.maximum())
            self._follow=follow
            return
        self._source=source;self._follow=follow
        old=scroll.value()
        self.setUpdatesEnabled(False)
        try:
            features=QTextDocument.MarkdownFeature.MarkdownNoHTML | QTextDocument.MarkdownFeature.MarkdownDialectGitHub
            try:self.document().setMarkdown(source,features)
            except (AttributeError,TypeError,ValueError,RuntimeError):self.setPlainText(source)
            scroll.setValue(scroll.maximum() if follow else min(old,scroll.maximum()))
        finally:self.setUpdatesEnabled(True)

    def clear(self):
        self._source=None;self._follow=False
        super().clear()
