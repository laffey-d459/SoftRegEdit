"""
UI 主界面模块 - PySide6 实现，QTableWidget 双击单元格直接编辑
"""
import os
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QStatusBar, QMenuBar, QMenu, QMessageBox,
    QFileDialog, QGroupBox, QHeaderView, QAbstractItemView, QComboBox, QCheckBox, QLineEdit,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QAction, QKeySequence, QIcon

from config_manager import ConfigManager
from code_generator import CodeGenerator
from ui_widgets import CodePreviewWindow


class MainWindow(QMainWindow):
    CONFIG_EXT = ".sreg.json"
    CONFIG_FILETYPES = "SoftReg Config (*.sreg.json);;JSON Files (*.json);;All Files (*.*)"

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SoftRegEdit - 软件寄存器管理工具")
        self.resize(1200, 650)
        self.setMinimumSize(900, 550)

        self.config_mgr = ConfigManager()
        self.code_gen = CodeGenerator()
        self.is_modified = False
        self._updating = False  # 防止递归更新

        self._setup_fonts()
        self._build_menu()
        self._build_main_area()
        self._build_statusbar()

        self._refresh_all()

    @staticmethod
    def _sort_entries(entries):
        def addr_key(e):
            try:
                return int(e.get("obj_addr", "0"), 0)
            except ValueError:
                return 0
        return sorted(entries, key=addr_key)

    def _setup_fonts(self):
        font = QFont("Microsoft YaHei", 11)
        self.setFont(font)

    # ===================== 菜单栏 =====================
    def _build_menu(self):
        menu_font = QFont("Microsoft YaHei", 12)

        menubar = self.menuBar()
        menubar.setFont(menu_font)

        # 文件菜单
        file_menu = menubar.addMenu("文件(&F)")
        file_menu.setFont(menu_font)

        new_action = QAction("新建(&N)", self)
        new_action.setShortcut(QKeySequence("Ctrl+N"))
        new_action.triggered.connect(self.cmd_new)
        file_menu.addAction(new_action)

        open_action = QAction("打开(&O)...", self)
        open_action.setShortcut(QKeySequence("Ctrl+O"))
        open_action.triggered.connect(self.cmd_open)
        file_menu.addAction(open_action)

        save_action = QAction("保存(&S)", self)
        save_action.setShortcut(QKeySequence("Ctrl+S"))
        save_action.triggered.connect(self.cmd_save)
        file_menu.addAction(save_action)

        save_as_action = QAction("另存为(&A)...", self)
        save_as_action.triggered.connect(self.cmd_save_as)
        file_menu.addAction(save_as_action)

        file_menu.addSeparator()

        exit_action = QAction("退出(&Q)", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 生成菜单
        gen_menu = menubar.addMenu("生成(&G)")
        gen_menu.setFont(menu_font)

        gen_action = QAction("生成代码(&G)...", self)
        gen_action.triggered.connect(self.cmd_generate)
        gen_menu.addAction(gen_action)

        preview_c_action = QAction("预览 .c(&C)", self)
        preview_c_action.triggered.connect(self.cmd_preview_c)
        gen_menu.addAction(preview_c_action)

        preview_h_action = QAction("预览 .h(&H)", self)
        preview_h_action.triggered.connect(self.cmd_preview_h)
        gen_menu.addAction(preview_h_action)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助(&H)")
        help_menu.setFont(menu_font)

        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self.cmd_about)
        help_menu.addAction(about_action)

    # ===================== 主内容区域 =====================
    def _build_main_area(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(6, 4, 6, 4)

        # 按钮栏
        btn_layout = QHBoxLayout()
        self.btn_add = QPushButton("添加")
        self.btn_add.setFixedWidth(80)
        self.btn_add.setFont(QFont("Microsoft YaHei", 11))
        self.btn_add.clicked.connect(self.cmd_entry_add)
        btn_layout.addWidget(self.btn_add)

        self.btn_delete = QPushButton("删除")
        self.btn_delete.setFixedWidth(80)
        self.btn_delete.setFont(QFont("Microsoft YaHei", 11))
        self.btn_delete.clicked.connect(self.cmd_entry_delete)
        btn_layout.addWidget(self.btn_delete)

        self.btn_refresh = QPushButton("刷新排序")
        self.btn_refresh.setFixedWidth(100)
        self.btn_refresh.setFont(QFont("Microsoft YaHei", 11))
        self.btn_refresh.clicked.connect(self.cmd_refresh_sort)
        btn_layout.addWidget(self.btn_refresh)

        btn_layout.addStretch()

        tip_label = QLabel("双击单元格编辑")
        tip_label.setStyleSheet("color: gray; font-size: 12px;")
        btn_layout.addWidget(tip_label)

        layout.addLayout(btn_layout)

        # 头文件输入（单独一行）
        hdr_input_layout = QHBoxLayout()
        hdr_input_layout.addWidget(QLabel("包含头文件:"))
        self.header_edit = QLineEdit()
        self.header_edit.setFont(QFont("Microsoft YaHei", 11))
        self.header_edit.setPlaceholderText("\"xx.h\"\"xx.xh\"\"xxx.h\"")
        self.header_edit.editingFinished.connect(self._on_header_edit_finished)
        hdr_input_layout.addWidget(self.header_edit)
        layout.addLayout(hdr_input_layout)

        # QTableWidget - 寄存器条目表
        # 列: 对象地址, 变量地址, 对象组描述, 变量类型, 读写权限, 回调
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "对象地址", "映射变量", "对象组描述", "变量类型", "读写权限", "回调"
        ])

        # 隐藏行号
        self.table.verticalHeader().setVisible(False)

        # 设置列宽
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.resizeSection(0, 120)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.resizeSection(3, 160)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        header.resizeSection(4, 90)
        header.setSectionResizeMode(5, QHeaderView.Stretch)

        # 表头字体
        header_font = QFont("Microsoft YaHei", 11, QFont.Bold)
        header.setFont(header_font)

        # 表格样式
        self.table.setFont(QFont("Microsoft YaHei", 11))
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked)

        # 淡蓝色选中高亮，hover也是淡蓝
        self.table.setStyleSheet("""
            QTableWidget {
                gridline-color: #d0d0d0;
            }
            QTableWidget::item:selected {
                background-color: #cce5ff;
                color: #000000;
            }
            QTableWidget::item:hover {
                background-color: #e0efff;
                color: #000000;
            }
            QHeaderView::section {
                background-color: #e8e8e8;
                border: 1px solid #d0d0d0;
                padding: 4px;
                font-weight: bold;
            }
        """)

        # 单元格变更信号
        self.table.itemChanged.connect(self._on_item_changed)

        layout.addWidget(self.table)

    # ===================== 状态栏 =====================
    def _build_statusbar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪")

    # ===================== 头文件变更 =====================
    def _on_header_edit_finished(self):
        """头文件输入完成（失去焦点或按回车）"""
        text = self.header_edit.text().strip()
        if not text:
            self.config_mgr.config["include_headers"] = []
            return
        # 只接受引号包裹格式："xxx.h""yyy.h"
        import re
        # 匹配双引号或单引号包裹的 .h 文件名
        quoted = re.findall(r'"([^"]+\.h)"', text)
        if not quoted:
            quoted = re.findall(r"'([^']+\.h)'", text)
        if not quoted:
            # 没有找到引号包裹的 .h 文件，警告
            QMessageBox.warning(self, "格式错误", "头文件格式不正确\n正确格式: \"xxx.h\"\"yyy.h\"")
            self.config_mgr.config["include_headers"] = []
            return
        # 去重并保存
        valid_headers = list(dict.fromkeys(h.strip() for h in quoted if h.strip()))
        self.config_mgr.config["include_headers"] = valid_headers
        self.is_modified = True
        self._update_title()

    # ===================== 数据刷新 =====================
    def _refresh_all(self):
        """刷新所有数据（不排序）"""
        self._refresh_table()
        self._update_title()

    def _refresh_table(self, sort=False):
        """刷新表格数据，sort=True时按对象地址排序"""
        self._updating = True
        config = self.config_mgr.get_config()
        if sort:
            sorted_entries = self._sort_entries(config.get("entries", []))
            self.config_mgr.config["entries"] = sorted_entries
        else:
            sorted_entries = config.get("entries", [])
        type_options = config.get("type_options", ["SREG_TYPE_8", "SREG_TYPE_16", "SREG_TYPE_32"])

        # 刷新头文件输入
        headers = config.get("include_headers", [])
        hdr_text = "".join('"%s"' % h for h in headers) if headers else ""
        self.header_edit.blockSignals(True)
        self.header_edit.setText(hdr_text)
        self.header_edit.blockSignals(False)

        # 先断开信号防止触发
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self.table.setRowCount(len(sorted_entries))

        for i, entry in enumerate(sorted_entries):
            # 对象地址 - 可编辑（统一显示为 0xXXXX 十六进制格式）
            addr_item = QTableWidgetItem(CodeGenerator._norm_addr(entry.get("obj_addr", "")))
            addr_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(i, 0, addr_item)

            # 变量地址 - 可编辑，输入"类型 名称"或"类型 名称[下标]"（数组元素）
            var_addr = entry.get("var_map", "")
            var_addr_display = var_addr if var_addr and var_addr != "0" else ""
            var_addr_item = QTableWidgetItem(var_addr_display)
            self.table.setItem(i, 1, var_addr_item)

            # 对象组描述 - 可编辑
            desc_item = QTableWidgetItem(entry.get("group_desc", ""))
            self.table.setItem(i, 2, desc_item)

            # 变量类型 - 直接嵌入 QComboBox
            combo = QComboBox()
            combo.setFont(QFont("Microsoft YaHei", 11))
            combo.blockSignals(True)
            combo.addItems(type_options)
            current_type = entry.get("var_type", type_options[0])
            idx = combo.findText(current_type)
            if idx >= 0:
                combo.setCurrentIndex(idx)
            combo.blockSignals(False)
            combo.setProperty("row", i)
            combo.currentTextChanged.connect(self._on_type_combo_changed)
            self.table.setCellWidget(i, 3, combo)

            # 读写权限 - 直接嵌入 QComboBox（显示短标签 RW/RO/WO）
            perm_combo = QComboBox()
            perm_combo.setFont(QFont("Microsoft YaHei", 11))
            perm_combo.blockSignals(True)
            perm_combo.addItems(["RW", "RO", "WO"])
            current_perm = entry.get("perm", "SREG_PERM_RW")
            perm_display = self.PERM_REVERSE_MAP.get(current_perm, "RW")
            pidx = perm_combo.findText(perm_display)
            if pidx >= 0:
                perm_combo.setCurrentIndex(pidx)
            perm_combo.blockSignals(False)
            perm_combo.setProperty("row", i)
            perm_combo.currentTextChanged.connect(self._on_perm_combo_changed)
            self.table.setCellWidget(i, 4, perm_combo)

            # 回调 - 可编辑文本，输入函数名或0
            has_cb = entry.get("has_callback", "0").strip()
            cb_display = has_cb if has_cb and has_cb != "0" else ""
            cb_item = QTableWidgetItem(cb_display)
            self.table.setItem(i, 5, cb_item)

        self.table.blockSignals(False)
        self._updating = False

    def _on_item_changed(self, item: QTableWidgetItem):
        """单元格值变更"""
        if self._updating:
            return

        row = item.row()
        col = item.column()
        config = self.config_mgr.get_config()
        entries = config.get("entries", [])

        if row < 0 or row >= len(entries):
            return

        entry = entries[row]
        new_value = item.text().strip()

        if col == 0:  # 对象地址
            if not new_value:
                QMessageBox.warning(self, "错误", "对象地址不能为空")
                self._updating = True
                item.setText(CodeGenerator._norm_addr(entry.get("obj_addr", "")))
                self._updating = False
                return
            # 统一为 0xXXXX 十六进制格式（十进制输入自动转换）
            new_value = CodeGenerator._norm_addr(new_value)
            # 重复地址检查
            for i, e in enumerate(entries):
                if i != row and CodeGenerator._norm_addr(e.get("obj_addr", "")) == new_value:
                    QMessageBox.warning(self, "错误", "对象地址 %s 已存在！" % new_value)
                    self._updating = True
                    item.setText(CodeGenerator._norm_addr(entry.get("obj_addr", "")))
                    self._updating = False
                    return
            entry["obj_addr"] = new_value
            self._updating = True
            item.setText(new_value)
            self._updating = False
        elif col == 1:  # 映射变量
            # 输入 "类型 名称" 或 "类型 名称[下标]"（数组元素），如 "int16_t motor_speed"、"u8 arr[1]"
            if not new_value or new_value == "0":
                entry["var_map"] = "0"
            else:
                entry["var_map"] = new_value
        elif col == 2:  # 对象组描述
            entry["group_desc"] = new_value
        elif col == 5:  # 回调
            # 输入函数名表示有回调，空或0表示无回调
            if not new_value or new_value == "0":
                entry["has_callback"] = "0"
            else:
                entry["has_callback"] = new_value

        self.is_modified = True
        self._update_title()
        self.status_bar.showMessage("已修改条目: %s" % entry.get("obj_addr", ""))

    def _on_type_combo_changed(self, text):
        """变量类型下拉框变更"""
        if self._updating:
            return
        combo = self.sender()
        row = combo.property("row")
        entries = self.config_mgr.config.get("entries", [])
        if row is None or row < 0 or row >= len(entries):
            return
        entries[row]["var_type"] = text
        self.is_modified = True
        self._update_title()
        self.status_bar.showMessage("已修改条目: %s" % entries[row].get("obj_addr", ""))

    # 权限显示名与枚举名映射
    PERM_DISPLAY_MAP = {
        "RW": "SREG_PERM_RW",
        "RO": "SREG_PERM_RO",
        "WO": "SREG_PERM_WO",
    }
    PERM_REVERSE_MAP = {v: k for k, v in PERM_DISPLAY_MAP.items()}

    def _on_perm_combo_changed(self, text):
        """读写权限下拉框变更"""
        if self._updating:
            return
        combo = self.sender()
        row = combo.property("row")
        entries = self.config_mgr.config.get("entries", [])
        if row is None or row < 0 or row >= len(entries):
            return
        perm_enum = self.PERM_DISPLAY_MAP.get(text, "SREG_PERM_RW")
        entries[row]["perm"] = perm_enum
        self.is_modified = True
        self._update_title()
        self.status_bar.showMessage("已修改条目权限: %s -> %s" % (entries[row].get("obj_addr", ""), text))

    def _update_title(self):
        filepath = self.config_mgr.filepath or "未命名"
        modified = " *" if self.is_modified else ""
        self.setWindowTitle("SoftRegEdit - %s%s" % (filepath, modified))

    # ===================== 文件操作 =====================
    def cmd_new(self):
        if self.is_modified:
            r = QMessageBox.question(self, "提示", "当前配置已修改，是否保存？",
                                     QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                return
            if r == QMessageBox.Yes:
                self.cmd_save()
        self.config_mgr.new_config()
        self.is_modified = False
        self._refresh_all()
        self.status_bar.showMessage("已新建配置")

    def cmd_open(self):
        if self.is_modified:
            r = QMessageBox.question(self, "提示", "当前配置已修改，是否保存？",
                                     QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                return
            if r == QMessageBox.Yes:
                self.cmd_save()
        filepath, _ = QFileDialog.getOpenFileName(self, "打开配置文件", "", self.CONFIG_FILETYPES)
        if filepath:
            if self.config_mgr.load(filepath):
                self.is_modified = False
                self._refresh_all()
                self.status_bar.showMessage("已加载: %s" % filepath)
            else:
                QMessageBox.critical(self, "错误", "无法加载配置文件")

    def cmd_save(self):
        if self.config_mgr.filepath is None:
            self.cmd_save_as()
            return
        if self.config_mgr.save():
            self.is_modified = False
            self._update_title()
            self.status_bar.showMessage("已保存: %s" % self.config_mgr.filepath)
        else:
            QMessageBox.critical(self, "错误", "保存失败")

    def cmd_save_as(self):
        filepath, _ = QFileDialog.getSaveFileName(self, "另存为", "", self.CONFIG_FILETYPES)
        if filepath:
            if self.config_mgr.save(filepath):
                self.is_modified = False
                self._update_title()
                self.status_bar.showMessage("已保存: %s" % filepath)
            else:
                QMessageBox.critical(self, "错误", "保存失败")

    # ===================== 条目操作 =====================
    def cmd_entry_add(self):
        """添加新条目 - 只追加新行"""
        config = self.config_mgr.get_config()
        type_options = config.get("type_options", ["SREG_TYPE_8", "SREG_TYPE_16", "SREG_TYPE_32"])
        new_entry = {
            "obj_addr": "0x0001",
            "var_map": "",
            "group_desc": "",
            "var_type": type_options[1] if len(type_options) > 1 else "SREG_TYPE_16",
            "perm": "SREG_PERM_RW",
            "has_callback": "0"
        }
        # 生成唯一地址
        base_addr = 0x0001
        while True:
            addr_str = "0x%04X" % base_addr
            exists = any(e.get("obj_addr") == addr_str for e in self.config_mgr.config["entries"])
            if not exists:
                new_entry["obj_addr"] = addr_str
                break
            base_addr += 1

        self.config_mgr.add_entry(new_entry)
        self.is_modified = True
        self._refresh_all()
        self.status_bar.showMessage("已添加条目: %s" % new_entry["obj_addr"])

        # 选中新条目（排序后最后一行）
        last_row = self.table.rowCount() - 1
        if last_row >= 0:
            self.table.selectRow(last_row)

    def cmd_entry_delete(self):
        selected = self.table.selectedItems()
        if not selected:
            QMessageBox.information(self, "提示", "请先选择一个条目")
            return

        # 收集选中的行号（去重，从大到小删除）
        rows = sorted(set(item.row() for item in selected), reverse=True)
        entries = self.config_mgr.config["entries"]
        for row in rows:
            if 0 <= row < len(entries):
                entries.pop(row)

        self.is_modified = True
        self._refresh_all()
        self.status_bar.showMessage("已删除 %d 个条目" % len(rows))

    def cmd_refresh_sort(self):
        """刷新排序 - 按对象地址排序"""
        self._commit_current_edit()
        self._refresh_table(sort=True)
        self._update_title()
        self.status_bar.showMessage("已按对象地址排序")

    # ===================== 代码生成 =====================
    def cmd_generate(self):
        config = self.config_mgr.get_config()
        last_path = config.get("last_output_path", "")
        initial_dir = os.path.dirname(last_path) if last_path else ""
        initial_file = os.path.basename(last_path) if last_path else "sreg_dict.c"

        filepath, _ = QFileDialog.getSaveFileName(
            self, "生成代码 - 选择文件路径", os.path.join(initial_dir, initial_file),
            "C Source Files (*.c);;All Files (*.*)")
        if not filepath:
            return
        base_path = filepath[:-2] if filepath.endswith(".c") or filepath.endswith(".h") else filepath
        self.config_mgr.config["last_output_path"] = filepath
        try:
            if self.code_gen.generate(config, base_path):
                self.status_bar.showMessage("已生成: %s.c, %s.h" % (base_path, base_path))
                QMessageBox.information(self, "成功", "已生成文件:\n%s.c\n%s.h" % (base_path, base_path))
            else:
                QMessageBox.critical(self, "错误", "生成失败")
        except ValueError as e:
            QMessageBox.warning(self, "校验错误", str(e))

    def _commit_current_edit(self):
        """强制提交当前正在编辑的单元格 - 直接读取编辑器值"""
        # 提交头文件输入
        self._on_header_edit_finished()
        # 找到 viewport 中的 QLineEdit 编辑器并手动提交
        for child in self.table.viewport().children():
            if isinstance(child, QLineEdit) and child.isVisible():
                index = self.table.currentIndex()
                if index.isValid():
                    new_text = child.text()
                    row, col = index.row(), index.column()
                    item = self.table.item(row, col)
                    if item and item.text() != new_text:
                        self._updating = False
                        item.setText(new_text)
                child.hide()
                break
        QApplication.processEvents()

    def cmd_preview_c(self):
        self._commit_current_edit()
        config = self.config_mgr.get_config()
        content = self.code_gen.preview_c(config)
        if content.startswith("错误:"):
            QMessageBox.warning(self, "校验错误", content[3:])
        else:
            dlg = CodePreviewWindow(self, title="预览 .c", content=content)
            dlg.exec()

    def cmd_preview_h(self):
        self._commit_current_edit()
        config = self.config_mgr.get_config()
        content = self.code_gen.preview_h(config)
        if content.startswith("错误:"):
            QMessageBox.warning(self, "校验错误", content[3:])
        else:
            dlg = CodePreviewWindow(self, title="预览 .h", content=content)
            dlg.exec()

    def cmd_about(self):
        QMessageBox.information(self, "关于",
            "SoftRegEdit - 软件寄存器管理工具 v1.0\n\n"
            "功能:\n"
            "  - 可视化管理软件寄存器字典配置\n"
            "  - 支持配置文件的保存/加载\n"
            "  - 自动生成 .c/.h 文件\n"
            "  - 双击单元格直接编辑\n"
            "  - 自动 extern 变量和回调函数\n"
            "  - 支持数组元素映射 (如 u8 arr[1])\n"
            "  - 自动包含头文件\n\n"
            "操作: 双击表格单元格即可编辑")

    def closeEvent(self, event):
        if self.is_modified:
            r = QMessageBox.question(self, "提示", "当前配置已修改，是否保存？",
                                     QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                event.ignore()
                return
            if r == QMessageBox.Yes:
                self.cmd_save()
        event.accept()