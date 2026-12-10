# SoftRegEdit

**SoftRegEdit** 是一款面向嵌入式 C 开发的**软件寄存器字典管理工具**：通过可视化表格维护"寄存器条目 → 实际变量"的映射关系，并一键生成可直接编入工程的 `sreg_dict.c` / `sreg_dict.h` 源文件，免去手工编写与维护寄存器映射表的繁琐与出错风险。

- 图形界面基于 **PySide6（Qt for Python）** 实现，双击单元格即可编辑
- 配置以 `.sreg.json` 文件持久化，便于版本管理与团队共享
- 生成代码严格遵循 `sreg_dict.c/h` 结构约定，自动完成排序、校验、`extern` 声明与头文件包含
- 支持 PyInstaller 打包为独立可执行程序，无需安装 Python 环境即可分发

---

## 详细功能

### 1. 配置管理（`config_manager.py`）

- **新建 / 打开 / 保存 / 另存为** 配置文件，标准扩展名为 `.sreg.json`（同时接受 `.json`、任意文件）
- 配置内容为 UTF-8 JSON（缩进 4），自动记录 `created_time` / `modified_time` 时间戳
- 加载时自动与默认配置**合并**，并**兼容旧版字段**：缺少 `var_map`、`has_callback`、`perm` 的旧条目会被自动补全，旧版布尔型回调也会被转换
- 记忆上次生成代码的路径（`last_output_path`），下次生成时自动定位
- 数据类型选项（`type_options`）、权限选项（`perm_options`）、包含头文件列表（`include_headers`）、寄存器条目（`entries`）均保存在配置中
- 提供条目的增、删、改、移动等接口，供 UI 层调用

### 2. 条目编辑（`ui_main.py`）

- 主表格共 6 列：**对象地址、映射变量、对象组描述、变量类型、读写权限、回调**，双击单元格直接编辑
- **变量类型**、**读写权限**为内嵌下拉框（类型：`SREG_TYPE_8/16/32`；权限：`RW/RO/WO`，对应 `SREG_PERM_RW/RO/WO`）
- **对象地址**统一归一化为 `0xXXXX` 十六进制格式（输入十进制自动转换）；空地址、重复地址即时弹窗拦截
- **添加**条目时自动分配未占用的唯一地址；**删除**支持多行选中批量删除
- **刷新排序**：按对象地址升序重排条目
- **包含头文件**独立输入行，格式为连续引号包裹的文件名（如 `"motor_cfg.h""sys.h"`），回车或失焦提交，格式非法时警告并清空
- 标题栏显示当前文件路径与修改标记 `*`；新建 / 打开 / 关闭窗口时若有未保存修改会询问是否保存
- 状态栏实时反馈操作结果（添加、删除、排序、加载、保存、生成等）

### 3. 代码生成与校验（`code_generator.py`）

- **生成前校验**，任一规则不通过则弹出"校验错误"并中止生成：
  - 映射变量必填（不能为空或 `0`）
  - 映射变量格式必须为 `类型 名称` 或 `类型 名称[下标]`（如 `int16_t motor_speed`、`u8 comm_buf[1]`）
  - 变量名必须是合法 C 标识符；数组下标必须为数字或标识符
  - 同一变量在各条目间的**类型与数组形式必须一致**
  - 回调函数名必须是合法 C 标识符（留空或 `0` 表示无回调）
- **生成时**按对象地址升序排序，输出同名的一对 `.c` / `.h` 文件
- **`.c` 文件**内容：
  - `#include "<文件名>.h"`
  - `sreg_struct_t <文件名>_table[]` 表项：`{类型, 权限, &映射变量, 回调}`，行尾附对象组描述注释
  - `__sreg_get_baseaddr()` 函数：`switch(reg_addr)` 将地址映射为表下标，非法地址返回 `SREG_INVAL_ADDR`
- **`.h` 文件**内容：
  - 文件名宏保护（`__<文件名大写>_H`）与 `extern "C"` 兼容块
  - **INCLUDE 段**：固定包含 `sreg_def.h`，并追加用户在"包含头文件"中指定的头文件
  - **EXTERN 段**：`extern` 声明表数组、各映射变量（同名去重；数组元素映射只声明一次 `extern 类型 名称[];`）、回调函数原型（`extern SREG_STATE_T 函数名(void *hsreg_table);`）
- **预览功能**：生成前可在弹窗中查看 `.c` / `.h` 完整内容（只读、Consolas 字体，支持全选 / 复制）

### 4. 界面与其它（`ui_widgets.py`、`main.py`）

- 菜单栏：**文件**（新建 / 打开 / 保存 / 另存为 / 退出）、**生成**（生成代码 / 预览 .c / 预览 .h）、**帮助**（关于）
- 行选择、交替行色、淡蓝色选中与悬停高亮、隐藏行号、自适应列宽
- 代码预览对话框；下拉框 / 复选框委托等自定义控件
- 启动时启用高 DPI 缩放适配（PassThrough 策略），全局字体微软雅黑 11 号

---

## 文件架构

```
SoftRegEdit/
├── main.py               # 程序入口：创建 QApplication、高 DPI 适配、全局字体、启动主窗口
├── ui_main.py            # 主窗口：菜单栏、工具按钮、包含头文件输入、条目表格、各类命令处理
├── ui_widgets.py         # 自定义控件：代码预览窗口（CodePreviewWindow）、下拉框/复选框委托
├── config_manager.py     # 配置管理：.sreg.json 的新建/加载/保存/导入导出、条目增删改与合并兼容
├── code_generator.py     # 代码生成：配置校验、.c/.h 内容构建、按地址排序、预览
├── requirements.txt      # 运行依赖声明（PySide6>=6.5.0）
├── SoftRegEdit.spec      # PyInstaller 打包配置（单文件、无控制台、启用 UPX）
├── LICENSE               # Apache License 2.0 许可证全文
├── .gitignore            # 忽略 __pycache__、.idea、build、dist
├── README.md             # 项目说明文档
├── build/                # PyInstaller 打包中间产物（不入库）
├── dist/                 # PyInstaller 打包输出目录（不入库）
└── __pycache__/          # Python 字节码缓存（不入库）
```

模块调用关系：

```
main.py
  └── ui_main.MainWindow
        ├── config_manager.ConfigManager   # 配置数据的读写与条目维护
        ├── code_generator.CodeGenerator   # 校验 + 生成/预览 .c/.h
        └── ui_widgets.CodePreviewWindow   # 代码预览弹窗
```

---

## 使用方法

### 1. 环境要求

- Python 3.8+（推荐 3.9 及以上）与 pip
- 依赖库：`PySide6 >= 6.5.0`（见 `requirements.txt`）

### 2. 安装依赖

```powershell
# Windows（PowerShell），进入工程目录
cd d:\ProgramData\python_project\SoftRegEdit

# 可选：创建并激活虚拟环境
python -m venv .venv
.venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

Linux / macOS 激活虚拟环境的命令为 `source .venv/bin/activate`。

### 3. 运行程序

```powershell
python main.py
```

启动后显示主窗口（默认 1200×650，最小 900×550）。

### 4. 打包为可执行程序（可选）

```powershell
pip install pyinstaller
pyinstaller SoftRegEdit.spec
```

打包配置为**单文件、窗口模式（无控制台）、启用 UPX**，产物输出到 `dist\SoftRegEdit.exe`，可直接分发给未安装 Python 的用户。如需修改程序名等参数，编辑 `SoftRegEdit.spec` 中的 `name` 字段即可。

### 5. 界面操作流程

1. **添加条目**：点击「添加」按钮新增一行，程序自动分配一个未占用的对象地址（从 `0x0001` 起递增）。
2. **编辑条目**：双击单元格直接编辑。

   | 列名 | 编辑方式 | 说明 |
   |------|----------|------|
   | 对象地址 | 文本 | 统一显示为 `0xXXXX`；输入十进制会自动转换；空值或与其它条目重复会弹窗警告并还原 |
   | 映射变量 | 文本 | 格式 `类型 名称` 或 `类型 名称[下标]`，如 `int16_t motor_speed`、`u8 comm_buf[1]`；留空表示无映射 |
   | 对象组描述 | 文本 | 生成代码中表项行尾的注释内容 |
   | 变量类型 | 下拉框 | `SREG_TYPE_8` / `SREG_TYPE_16` / `SREG_TYPE_32` |
   | 读写权限 | 下拉框 | `RW` / `RO` / `WO`，对应 `SREG_PERM_RW` / `SREG_PERM_RO` / `SREG_PERM_WO` |
   | 回调 | 文本 | 填写回调函数名表示有回调；留空或填 `0` 表示无回调 |

3. **设置包含头文件**：在「包含头文件」输入框中按 `"xx.h""yy.h"` 格式输入（引号包裹、可连续排列），按回车或点击别处提交；这些头文件会生成到 `.h` 的 INCLUDE 段。
4. **排序**：点击「刷新排序」按对象地址升序重排条目（生成代码时也会自动按地址排序）。
5. **预览**：菜单「生成 → 预览 .c / 预览 .h」查看生成结果，弹窗中可全选、复制。
6. **生成代码**：菜单「生成 → 生成代码...」，选择保存路径（默认定位到上次输出位置），将同时生成同名 `.c` 与 `.h` 一对文件；若校验失败会弹出具体错误信息。
7. **保存配置**：菜单「文件 → 保存 / 另存为」，将当前所有条目与设置保存为 `.sreg.json`，下次可重新打开继续编辑。

### 6. 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Ctrl+N` | 新建配置 |
| `Ctrl+O` | 打开配置文件 |
| `Ctrl+S` | 保存配置 |
| `Alt+F` 后按 `Q` | 退出程序（"退出"菜单项助记键，无 Ctrl+Q 快捷键） |

---

## 配置文件格式（`.sreg.json`）

```json
{
    "version": "1.0.0",
    "last_output_path": "D:/project/sreg_dict.c",
    "created_time": "2026-01-01 10:00:00",
    "modified_time": "2026-01-01 12:00:00",
    "type_options": ["SREG_TYPE_8", "SREG_TYPE_16", "SREG_TYPE_32"],
    "perm_options": ["SREG_PERM_RW", "SREG_PERM_RO", "SREG_PERM_WO"],
    "include_headers": ["motor_cfg.h"],
    "entries": [
        {
            "obj_addr": "0x0001",
            "var_map": "int16_t motor_speed",
            "group_desc": "电机转速",
            "var_type": "SREG_TYPE_16",
            "perm": "SREG_PERM_RW",
            "has_callback": "0"
        },
        {
            "obj_addr": "0x0002",
            "var_map": "u8 comm_buf[1]",
            "group_desc": "通信缓冲",
            "var_type": "SREG_TYPE_8",
            "perm": "SREG_PERM_RO",
            "has_callback": "on_comm_write"
        }
    ]
}
```

| 字段 | 说明 |
|------|------|
| `obj_addr` | 对象地址，推荐 `0xXXXX` 十六进制字符串，生成时统一归一化 |
| `var_map` | 映射变量：`类型 名称` 或 `类型 名称[下标]`；`""` / `"0"` 表示无映射 |
| `group_desc` | 对象组描述，作为生成表项的行尾注释 |
| `var_type` | 变量类型枚举，须属于 `type_options` |
| `perm` | 读写权限枚举，须属于 `perm_options` |
| `has_callback` | 回调函数名；`"0"` 表示无回调 |
| `include_headers` | 生成 `.h` 时额外包含的头文件列表 |

---

## 生成代码示例

以上面的配置为例，选择输出基名 `sreg_dict` 后将生成一对文件：

**`sreg_dict.c`**

```c
#include "sreg_dict.h"

sreg_struct_t sreg_dict_table[] = {
    {SREG_TYPE_16, SREG_PERM_RW, &motor_speed, 0}, // 电机转速
    {SREG_TYPE_8, SREG_PERM_RO, &comm_buf[1], on_comm_write}, // 通信缓冲
};

SREG_STATE_T __sreg_get_baseaddr(uint16_t reg_addr, sreg_struct_t **baseaddr)
{
    uint16_t i = 0;
    switch (reg_addr)
    {
    case 0x0001: i = 0; break;
    case 0x0002: i = 1; break;
    default: return SREG_INVAL_ADDR;
    }
    if(baseaddr!=0)
    {
        *baseaddr = &sreg_dict_table[i];
    }

    return SREG_OK;
}
```

**`sreg_dict.h`**

```c
#ifndef __SREG_DICT_H
#define __SREG_DICT_H

#ifdef __cplusplus
extern "C" {
#endif


/* ====================================== INCLUDE ====================================== */

#include "sreg_def.h"
#include "motor_cfg.h"

/* ========================================================================================= */

/* ====================================== EXTERN ====================================== */

extern sreg_struct_t sreg_dict_table[];
extern int16_t motor_speed;
extern u8 comm_buf[];
extern SREG_STATE_T on_comm_write(void *hsreg_table);

/* ========================================================================================= */

#ifdef __cplusplus
}
#endif

#endif
```

将生成的文件加入工程编译即可；工程中需已提供 `sreg_def.h`（定义 `sreg_struct_t`、`SREG_STATE_T`、`SREG_TYPE_*`、`SREG_PERM_*`、`SREG_OK`、`SREG_INVAL_ADDR` 等），映射变量与回调函数在工程其它模块中定义。

---

## 许可证

本项目基于 **Apache License 2.0** 开源，详见 [LICENSE](LICENSE)。
