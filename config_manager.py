"""
配置管理模块 - 负责配置文件的加载、保存、导入、导出
配置文件格式: JSON
"""
import json
import os
import copy
from datetime import datetime


# 默认配置模板
DEFAULT_CONFIG = {
    "version": "1.0.0",
    "last_output_path": "",      # 上次生成代码的路径
    "created_time": "",
    "modified_time": "",
    # 数据类型选项
    "type_options": ["SREG_TYPE_8", "SREG_TYPE_16", "SREG_TYPE_32"],
    # 权限选项
    "perm_options": ["SREG_PERM_RW", "SREG_PERM_RO", "SREG_PERM_WO"],
    # 包含头文件列表
    "include_headers": [],
    # 寄存器条目列表
    "entries": []
}

# 条目模板
DEFAULT_ENTRY = {
    "obj_addr": "0x0001",       # 对象地址
    "var_map": "",              # 映射变量: ""或"0"表示无，"类型 名称"表示有，"类型 名称[下标]"映射数组元素
    "group_desc": "",           # 对象组描述（默认空）
    "var_type": "SREG_TYPE_16", # 变量类型
    "perm": "SREG_PERM_RW",     # 读写权限
    "has_callback": "0",        # 回调: "0"表示无回调，函数名表示有回调
}


class ConfigManager:
    """配置管理器"""

    def __init__(self):
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.config["created_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.config["modified_time"] = self.config["created_time"]
        self.filepath = None

    def new_config(self):
        """新建空配置"""
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.config["created_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.config["modified_time"] = self.config["created_time"]
        self.filepath = None

    def load(self, filepath: str) -> bool:
        """加载配置文件"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.config = self._merge_with_default(data)
            self.filepath = filepath
            return True
        except Exception as e:
            print(f"加载配置文件失败: {e}")
            return False

    def save(self, filepath: str = None) -> bool:
        """保存配置文件"""
        if filepath is None:
            filepath = self.filepath
        if filepath is None:
            return False
        try:
            self.config["modified_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else '.', exist_ok=True)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=4)
            self.filepath = filepath
            return True
        except Exception as e:
            print(f"保存配置文件失败: {e}")
            return False

    def export_config(self, filepath: str) -> bool:
        """导出配置"""
        return self.save(filepath)

    def import_config(self, filepath: str) -> bool:
        """导入配置"""
        return self.load(filepath)

    def get_config(self) -> dict:
        """获取当前配置"""
        return self.config

    def set_config(self, config: dict):
        """设置配置"""
        self.config = config
        self.config["modified_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


    def add_entry(self, entry: dict = None) -> int:
        """添加条目"""
        if entry is None:
            entry = copy.deepcopy(DEFAULT_ENTRY)
        self.config["entries"].append(entry)
        return len(self.config["entries"]) - 1

    def remove_entry(self, index: int) -> bool:
        """删除条目"""
        if 0 <= index < len(self.config["entries"]):
            self.config["entries"].pop(index)
            return True
        return False

    def update_entry(self, index: int, **kwargs) -> bool:
        """更新条目"""
        if 0 <= index < len(self.config["entries"]):
            for key, value in kwargs.items():
                if key in self.config["entries"][index]:
                    self.config["entries"][index][key] = value
            return True
        return False

    def move_entry(self, from_index: int, to_index: int) -> bool:
        """移动条目位置"""
        entries = self.config["entries"]
        if 0 <= from_index < len(entries) and 0 <= to_index < len(entries):
            item = entries.pop(from_index)
            entries.insert(to_index, item)
            return True
        return False

    def _merge_with_default(self, data: dict) -> dict:
        """将加载的数据与默认配置合并"""
        merged = copy.deepcopy(DEFAULT_CONFIG)
        for key, value in data.items():
            if key in merged:
                if isinstance(merged[key], dict) and isinstance(value, dict):
                    merged[key].update(value)
                else:
                    merged[key] = value
            else:
                merged[key] = value
        # 兼容旧版条目格式
        for entry in merged.get("entries", []):
            if "var_map" not in entry:
                entry["var_map"] = ""
            if "has_callback" not in entry:
                entry["has_callback"] = "0"
            # 兼容旧版布尔值
            if isinstance(entry.get("has_callback"), bool):
                entry["has_callback"] = "0" if not entry["has_callback"] else ""
            if entry.get("has_callback") is True:
                entry["has_callback"] = ""
            if entry.get("has_callback") is False:
                entry["has_callback"] = "0"
            # 兼容旧版缺少权限字段
            if "perm" not in entry:
                entry["perm"] = "SREG_PERM_RW"
        return merged

    @staticmethod
    def get_config_extension() -> str:
        return ".sreg.json"

    @staticmethod
    def get_config_filetypes() -> list:
        return [("SoftReg Config", "*.sreg.json"), ("JSON Files", "*.json"), ("All Files", "*.*")]