"""Session-local acceptance shared by both reference library entry points."""

from PyQt6.QtCore import QLineF, QRectF, Qt
from PyQt6.QtGui import (
    QColor, QFont, QPainter, QPalette, QPen, QPixmap, QTextBlockFormat,
    QTextCharFormat, QTextCursor,
)
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel,
    QPushButton, QTextBrowser, QVBoxLayout,
)


def _split_header(markdown):
    """Use the stored Markdown header when supplied, including the build2 format."""
    lines = markdown.splitlines()
    title = "Literature XAS Reference Library"
    subtitle = ""
    if lines and lines[0].startswith("#"):
        heading = lines.pop(0).lstrip("#").strip()
        title, _, subtitle = heading.partition(" — ")
        if lines and lines[0].startswith("*") and lines[0].endswith("*"):
            subtitle = lines.pop(0).strip("*").strip()
    return title, subtitle, "\n".join(lines).strip()


def _separator(color):
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background-color: {color};")
    return line


def _library_icon(accent, background, scale):
    pixmap = QPixmap(round(52 * scale), round(52 * scale))
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    with QPainter(pixmap) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(QRectF(0, 0, 52, 52), 13, 13)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(accent), 1.8))
        painter.translate(15, 15)
        painter.drawRoundedRect(QRectF(0, 1, 5, 20), 1, 1)
        painter.drawRoundedRect(QRectF(5, 1, 5, 20), 1, 1)
        painter.translate(10, 2)
        painter.rotate(-17)
        painter.drawRoundedRect(QRectF(0, 0, 5, 20), 1, 1)
        painter.drawLine(QLineF(1, 4, 4, 4))
    return pixmap


def _format_disclaimer(browser, markdown):
    browser.setMarkdown(markdown)
    document = browser.document()
    document.setDocumentMargin(0)
    background = browser.palette().color(QPalette.ColorRole.Base)
    heading_color = QColor("#264c70" if background.lightness() >= 128 else "#a4c7e9")
    block = document.begin()
    while block.isValid():
        cursor = QTextCursor(block)
        paragraph = QTextBlockFormat(block.blockFormat())
        paragraph.setLineHeight(116, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        fragment = block.begin()
        is_heading = (
            not fragment.atEnd()
            and fragment.fragment().text() == block.text()
            and fragment.fragment().charFormat().fontWeight() >= QFont.Weight.Bold
            and not block.text().endswith((".", "!", "?"))
        )
        paragraph.setTopMargin(9 if is_heading and block != document.begin() else 0)
        paragraph.setBottomMargin(4 if is_heading else 6)
        cursor.setBlockFormat(paragraph)
        if is_heading:
            cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
            color = QTextCharFormat()
            color.setForeground(heading_color)
            color.setFontPointSize(browser.font().pointSizeF() * 1.1)
            cursor.mergeCharFormat(color)
        block = block.next()


class LiteratureTermsDialog(QDialog):
    def __init__(self, terms, parent=None, *, read_only=False):
        super().__init__(parent)
        title, subtitle, body = _split_header(terms.disclaimer)
        self.setWindowTitle(title)
        dark = self.palette().color(QPalette.ColorRole.Window).lightness() < 128
        shell, paper, edge, accent, subtitle_color, tile = (
            ("#30353b", "#242a30", "#49545f", "#a4c7e9", "#bcc9d6", "#3b4b5a") if dark else
            ("#f2f4f6", "#ffffff", "#d4dde6", "#264c70", "#506780", "#e1eaf3")
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        panel = QFrame()
        panel.setObjectName("literatureTermsPanel")
        panel.setStyleSheet(
            f"QFrame#literatureTermsPanel {{background-color: {shell}; "
            f"border: 1px solid {edge}; border-radius: 14px;}}"
        )
        outer.addWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)
        icon = QLabel()
        icon.setPixmap(_library_icon(accent, tile, self.devicePixelRatioF()))
        header.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
        headings = QVBoxLayout()
        headings.setSpacing(2)
        heading = QLabel(title)
        heading.setTextFormat(Qt.TextFormat.PlainText)
        heading.setWordWrap(True)
        font = heading.font()
        font.setPointSizeF(font.pointSizeF() * 1.37)
        font.setBold(True)
        heading.setFont(font)
        heading.setStyleSheet(f"color: {accent};")
        headings.addWidget(heading)
        if subtitle:
            description = QLabel(subtitle)
            description.setTextFormat(Qt.TextFormat.PlainText)
            description.setWordWrap(True)
            description.setStyleSheet(f"color: {subtitle_color};")
            headings.addWidget(description)
        header.addLayout(headings, 1)
        layout.addLayout(header)
        layout.addWidget(_separator(edge))

        card = QFrame()
        card.setObjectName("literatureTermsCard")
        card.setStyleSheet(
            f"QFrame#literatureTermsCard {{background-color: {paper}; "
            f"border: 1px solid {edge}; border-radius: 10px;}}"
        )
        reading = QVBoxLayout(card)
        reading.setContentsMargins(18, 16, 18, 12)
        self.document = QTextBrowser()
        self.document.setFrameShape(QFrame.Shape.NoFrame)
        palette = self.document.palette()
        palette.setColor(QPalette.ColorRole.Base, QColor(paper))
        self.document.setPalette(palette)
        _format_disclaimer(self.document, body)
        reading.addWidget(self.document)
        layout.addWidget(card, 1)
        layout.addWidget(_separator(edge))

        buttons = QHBoxLayout()
        buttons.addStretch()
        if read_only:
            close = QPushButton("Close")
            close.setDefault(True)
            close.clicked.connect(self.reject)
            buttons.addWidget(close)
        else:
            self.checkbox = QCheckBox()
            row = QHBoxLayout()
            row.setSpacing(9)
            row.addWidget(self.checkbox, 0, Qt.AlignmentFlag.AlignTop)
            statement = QLabel(terms.acceptance)
            statement.setTextFormat(Qt.TextFormat.PlainText)
            statement.setWordWrap(True)
            self.checkbox.setAccessibleName(terms.acceptance)
            row.addWidget(statement, 1)
            layout.addLayout(row)
            self.cancel = QPushButton("Cancel")
            self.cancel.clicked.connect(self.reject)
            buttons.addWidget(self.cancel)
            self.agree = QPushButton("I agree — Open library")
            self.agree.setDefault(True)
            self.agree.setEnabled(False)
            self.checkbox.toggled.connect(self.agree.setEnabled)
            self.agree.clicked.connect(self.accept)
            buttons.addWidget(self.agree)
        layout.addLayout(buttons)

        available = self.screen().availableGeometry()
        width = min(960, available.width() - 32)
        horizontal_insets = sum(
            margins.left() + margins.right() for margins in (
                outer.contentsMargins(), layout.contentsMargins(), reading.contentsMargins()
            )
        )
        self.document.document().setTextWidth(max(1, width - horizontal_insets))
        body_height = self.document.document().size().height()
        chrome_height = outer.totalMinimumSize().height() - self.document.minimumSizeHint().height()
        # Leave room for the wrapped acceptance paragraph and the styled card borders.
        preferred_height = round(body_height) + chrome_height + 44
        self.resize(width, min(preferred_height, available.height() - 48))


def accept_literature_terms(parent, terms):
    app = QApplication.instance()
    accepted = getattr(app, "_accepted_literature_terms", None)
    if accepted is None:
        accepted = app._accepted_literature_terms = set()
    if terms.identity in accepted:
        return True
    if LiteratureTermsDialog(terms, parent).exec() != QDialog.DialogCode.Accepted:
        return False
    accepted.add(terms.identity)
    return True
