"""
UI 自定义控件模块 - PySide6 实现
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QPlainTextEdit, QApplication, QStyledItemDelegate, QComboBox, QStyleOptionButton,
    QStyle, QStyleOptionComboBox,
)
from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QFont, QTextCursor


class CodePreviewWindow(QDialog):
    """代码预览窗口"""

    def __init__(self, parent=None, title="代码预览", content=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(800, 600)

        layout = QVBoxLayout(self)

        # 工具栏
        toolbar = QHBoxLayout()
        btn_select_all = QPushButton("全选")
        btn_select_all.clicked.connect(self._select_all)
        toolbar.addWidget(btn_select_all)

        btn_copy = QPushButton("复制")
        btn_copy.clicked.connect(self._copy)
        toolbar.addWidget(btn_copy)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        # 文本区域
        self.text_edit = QPlainTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setFont(QFont("Consolas", 14))
        self.text_edit.setPlainText(content)
        layout.addWidget(self.text_edit)

    def _select_all(self):
        self.text_edit.selectAll()
        self.text_edit.setFocus()

    def _copy(self):
        cursor = self.text_edit.textCursor()
        if cursor.hasSelection():
            text = cursor.selectedText()
        else:
            text = self.text_edit.toPlainText()
        QApplication.clipboard().setText(text)


class ComboDelegate(QStyledItemDelegate):
    """下拉框委托，用于编辑时显示下拉列表"""
    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.items = items

    def createEditor(self, parent, option, index):
        combo = QComboBox(parent)
        combo.addItems(self.items)
        return combo

    def setEditorData(self, editor, index):
        value = index.data(Qt.EditRole)
        idx = editor.findText(value)
        if idx >= 0:
            editor.setCurrentIndex(idx)

    def setModelData(self, editor, model, index):
        value = editor.currentText()
        model.setData(index, value, Qt.EditRole)

    def paint(self, painter, option, index):
        """自定义绘制，带下拉箭头图标，与QComboBox外观一致"""
        opt = QStyleOptionComboBox()
        opt.rect = option.rect
        opt.state = option.state
        opt.currentText = index.data(Qt.DisplayRole) or ""
        opt.editable = False
        # 绘制焦点高亮
        if option.state & QStyle.State_Selected:
            opt.state |= QStyle.State_Selected
        QApplication.style().drawComplexControl(QStyle.CC_ComboBox, opt, painter)
        # 绘制文本
        text_rect = QApplication.style().subControlRect(
            QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, None)
        painter.drawText(text_rect, Qt.AlignCenter | Qt.AlignVCenter, opt.currentText)


class CheckDelegate(QStyledItemDelegate):
    """复选框委托，用于回调列，点击切换 '是'/'否'"""
    def __init__(self, parent=None):
        super().__init__(parent)

    def createEditor(self, parent, option, index):
        # 不创建编辑器，我们通过点击事件处理
        return None

    def editorEvent(self, event, model, option, index):
        if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            # 切换值
            current = index.data(Qt.EditRole)
            new_val = "否" if current == "是" else "是"
            model.setData(index, new_val, Qt.EditRole)
            return True
        return False

    def paint(self, painter, option, index):
        value = index.data(Qt.EditRole)
        checked = value == "是"
        opt = QStyleOptionButton()
        opt.rect = option.rect
        opt.state = QStyle.State_Enabled | (QStyle.State_On if checked else QStyle.State_Off)
        QApplication.style().drawControl(QStyle.CE_CheckBox, opt, painter)