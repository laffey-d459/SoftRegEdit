"""
SoftRegEdit - 软件寄存器管理工具
主程序入口 (PySide6)

功能:
  - 可视化管理软件寄存器字典配置（宏定义、字典条目）
  - 支持配置文件的保存、加载、导入、导出（.sreg.json格式）
  - 自动生成 .c/.h 文件（格式参考 sreg_dict.c/h）

使用方法:
  python main.py
"""
import sys
import os

# 确保当前目录在搜索路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from ui_main import MainWindow


def main():
    # 高DPI适配
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)

    # 全局字体
    font = QFont("Microsoft YaHei", 11)
    app.setFont(font)

    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()