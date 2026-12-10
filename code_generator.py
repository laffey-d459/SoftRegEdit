"""
代码生成模块 - 根据配置生成 .c 和 .h 文件
严格参考 sreg_dict.c / sreg_dict.h 格式
"""
import os
import re


class CodeGenerator:
    """代码生成器"""

    def __init__(self):
        pass

    def validate(self, config: dict) -> str:
        """校验配置，返回错误信息，无错误返回空字符串"""
        entries = config.get("entries", [])
        var_decls = {}  # 变量名 -> (类型, 是否数组)
        for i, entry in enumerate(entries):
            obj_addr = self._norm_addr(entry.get("obj_addr", ""))
            var_addr = entry.get("var_map", "").strip()
            has_cb = entry.get("has_callback", "0").strip()
            if not var_addr or var_addr == "0":
                return "条目 %s 的映射变量未填写" % obj_addr
            # 校验变量映射格式："类型 名称" 或 "类型 名称[下标]"（数组元素）
            parts = var_addr.split()
            if len(parts) < 2:
                return "条目 %s 的映射变量格式不正确，应为\"类型 名称\"或\"类型 名称[下标]\"（如 int16_t motor_speed 或 u8 arr[1]）" % obj_addr
            var_type, var_name, var_index = self._parse_var_map(var_addr)
            if not re.match(r'^[A-Za-z_]\w*$', var_name):
                return "条目 %s 的映射变量格式不正确，应为\"类型 名称\"或\"类型 名称[下标]\"（如 int16_t motor_speed 或 u8 arr[1]）" % obj_addr
            if var_index is not None and not re.match(r'^(\d+|[A-Za-z_]\w*)$', var_index):
                return "条目 %s 的映射变量数组下标格式不正确: %s（应为数字或标识符，如 u8 arr[1]）" % (obj_addr, var_index)
            # 同一变量/数组在各条目间的类型和数组形式必须一致
            is_array = var_index is not None
            if var_name in var_decls:
                prev_type, prev_is_array = var_decls[var_name]
                if prev_type != var_type or prev_is_array != is_array:
                    return "条目 %s 的映射变量 %s 与其它条目声明不一致（类型或数组形式冲突）" % (obj_addr, var_name)
            else:
                var_decls[var_name] = (var_type, is_array)
            # 校验回调函数名格式（如果填了的话）
            if has_cb and has_cb != "0":
                if " " in has_cb or not has_cb.isidentifier():
                    return "条目 %s 的回调函数名格式不正确: %s" % (obj_addr, has_cb)
        return ""

    def generate(self, config: dict, base_path: str) -> bool:
        """
        生成 .c 和 .h 文件
        @param config: 配置字典
        @param base_path: 文件路径（不含扩展名），如 /path/to/sreg_dict
        """
        err = self.validate(config)
        if err:
            raise ValueError(err)
        try:
            c_path = base_path + ".c"
            h_path = base_path + ".h"
            c_content = self._build_c_content(config, base_path)
            h_content = self._build_h_content(config, base_path)
            dir_path = os.path.dirname(base_path)
            if dir_path:
                os.makedirs(dir_path, exist_ok=True)
            with open(c_path, 'w', encoding='utf-8') as f:
                f.write(c_content)
            with open(h_path, 'w', encoding='utf-8') as f:
                f.write(h_content)
            return True
        except ValueError:
            raise
        except Exception as e:
            print(f"生成文件失败: {e}")
            return False

    @staticmethod
    def _sort_entries(entries):
        """按对象地址排序条目"""
        def addr_key(e):
            try:
                return int(e.get("obj_addr", "0"), 0)
            except ValueError:
                return 0
        return sorted(entries, key=addr_key)

    @staticmethod
    def _norm_addr(addr) -> str:
        """将地址统一为 0xXXXX 十六进制格式，十进制输入自动转换"""
        s = str(addr).strip()
        if not s:
            return "0x0000"
        try:
            val = int(s, 0)
        except ValueError:
            return s
        if val < 0:
            val = 0
        return "0x%04X" % val

    @staticmethod
    def _parse_var_map(var_map: str):
        """
        解析映射变量，支持数组元素形式
        @return: (类型, 名称, 下标)，下标为 None 表示普通变量
        如 'int16_t motor_speed' -> ('int16_t', 'motor_speed', None)
           'u8 arr[1]'          -> ('u8', 'arr', '1')
        """
        parts = var_map.strip().split()
        if len(parts) < 2:
            return ("", "", None)
        var_type = " ".join(parts[:-1])
        name_part = parts[-1]
        m = re.match(r'^([A-Za-z_]\w*)\[([^\[\]]+)\]$', name_part)
        if m:
            return (var_type, m.group(1), m.group(2))
        return (var_type, name_part, None)

    @staticmethod
    def _parse_var_name(var_address: str) -> str:
        """提取变量引用表达式，如 'int16_t motor_speed' -> 'motor_speed'，'u8 arr[1]' -> 'arr[1]'"""
        _var_type, var_name, var_index = CodeGenerator._parse_var_map(var_address)
        if not var_name:
            return var_address.strip()
        if var_index is not None:
            return "%s[%s]" % (var_name, var_index)
        return var_name

    def _build_c_content(self, config: dict, base_path: str = "") -> str:
        """构建 .c 文件内容"""
        lines = []
        project_name = os.path.basename(base_path) if base_path else "sreg_dict"
        entries = self._sort_entries(config.get("entries", []))

        # include
        lines.append("#include \"%s.h\"" % project_name)
        lines.append("")

        # 文件名_table 数组
        table_name = project_name + "_table"
        if entries:
            lines.append("sreg_struct_t %s[] = {" % table_name)
            for i, entry in enumerate(entries):
                var_type = entry.get("var_type", "SREG_TYPE_16")
                var_addr = entry.get("var_map", "").strip()
                has_cb = entry.get("has_callback", "0").strip()

                # 变量名：添加 & 取地址符
                var_name = ("&" + self._parse_var_name(var_addr)) if var_addr and var_addr != "0" else "0"

                # 回调函数名：直接用输入的函数名
                cb_name = has_cb if has_cb and has_cb != "0" else "0"

                group_desc = entry.get("group_desc", "").strip()
                perm = entry.get("perm", "SREG_PERM_RW").strip()
                if not perm:
                    perm = "SREG_PERM_RW"

                if group_desc:
                    lines.append("    {%s, %s, %s, %s}, // %s" % (var_type, perm, var_name, cb_name, group_desc))
                else:
                    lines.append("    {%s, %s, %s, %s}, //" % (var_type, perm, var_name, cb_name))
            lines.append("};")
            lines.append("")

        # __sreg_get_baseaddr 函数
        lines.append("SREG_STATE_T __sreg_get_baseaddr(uint16_t reg_addr, sreg_struct_t **baseaddr)")
        lines.append("{")
        lines.append("    uint16_t i = 0;")
        lines.append("    switch (reg_addr)")
        lines.append("    {")
        if entries:
            for i, entry in enumerate(entries):
                obj_addr = self._norm_addr(entry.get("obj_addr", "0x2000"))
                lines.append("    case %s: i = %d; break;" % (obj_addr, i))
        lines.append("    default: return SREG_INVAL_ADDR;")
        lines.append("    }")
        lines.append("    if(baseaddr!=0)")
        lines.append("    {")
        lines.append("        *baseaddr = &%s[i];" % table_name)
        lines.append("    }")
        lines.append("")
        lines.append("    return SREG_OK;")
        lines.append("}")

        return "\n".join(lines)

    def _build_h_content(self, config: dict, base_path: str = "") -> str:
        """构建 .h 文件内容"""
        lines = []
        project_name = os.path.basename(base_path) if base_path else "sreg_dict"
        entries = self._sort_entries(config.get("entries", []))
        guard_name = "__" + project_name.upper() + "_H"
        include_headers = config.get("include_headers", [])

        # 头文件保护
        lines.append("#ifndef %s" % guard_name)
        lines.append("#define %s" % guard_name)
        lines.append("")
        lines.append("#ifdef __cplusplus")
        lines.append("extern \"C\" {")
        lines.append("#endif")
        lines.append("")
        lines.append("")

        # INCLUDE 分段 - 包含用户指定的头文件
        lines.append("/* ====================================== INCLUDE ====================================== */")
        lines.append("")
        lines.append("#include \"sreg_def.h\"")
        # 包含头文件 - 生成为 #include "xxx.h""yyy.h" 格式
        if include_headers:
            include_parts = "".join('#include "%s"' % h.strip() for h in include_headers if h.strip())
            lines.append(include_parts)
            lines.append("")
        lines.append("/* ========================================================================================= */")
        lines.append("")

        # EXTERN 分段 - extern 声明
        lines.append("/* ====================================== EXTERN ====================================== */")
        lines.append("")
        # 文件名_table 数组声明
        lines.append("extern sreg_struct_t %s[];" % (project_name + "_table"))
        emitted_names = set()  # 已 extern 的变量/函数名，同一数组的多个元素只 extern 一次
        for entry in entries:
            var_addr = entry.get("var_map", "").strip()
            has_cb = entry.get("has_callback", "0").strip()
            # extern 变量：数组元素映射（如 "u8 arr[1]"）只 extern 一次数组本身 "extern u8 arr[];"
            if var_addr and var_addr != "0":
                var_type, var_name, var_index = self._parse_var_map(var_addr)
                if var_name and var_name not in emitted_names:
                    emitted_names.add(var_name)
                    if var_index is not None:
                        lines.append("extern %s %s[];" % (var_type, var_name))
                    else:
                        lines.append("extern %s %s;" % (var_type, var_name))
            # extern 回调函数（原型与 sreg_func 类型一致）
            if has_cb and has_cb != "0":
                cb_name = has_cb
                if cb_name not in emitted_names:
                    emitted_names.add(cb_name)
                    lines.append("extern SREG_STATE_T %s(void *hsreg_table);" % cb_name)
        lines.append("")
        lines.append("/* ========================================================================================= */")
        lines.append("")

        # 结尾
        lines.append("#ifdef __cplusplus")
        lines.append("}")
        lines.append("#endif")
        lines.append("")
        lines.append("#endif")

        return "\n".join(lines)

    def preview_c(self, config: dict, base_name: str = "sreg_dict") -> str:
        """预览 .c 文件内容"""
        err = self.validate(config)
        if err:
            return "错误: %s" % err
        return self._build_c_content(config, base_name)

    def preview_h(self, config: dict, base_name: str = "sreg_dict") -> str:
        """预览 .h 文件内容"""
        err = self.validate(config)
        if err:
            return "错误: %s" % err
        return self._build_h_content(config, base_name)