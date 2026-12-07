# -*- coding: utf-8 -*-
"""Os-Easy 教学系统的固有事实：安装目录、关键文件名、服务名、设备路径。

这些值来自厂商安装包与真机逆向，不是运维偏好，所以集中在这里当「事实表」用：
改之前先确认现场版本。运行期要探测到底装在哪，用 core/ospaths.py 的函数，
那边只做 exists 判断，值一律从这里取。

协议层的端口列表（7777/8045/9003/9030…）在 core/ports.py，不放这里：那张表带
方向与说明，属于协议知识，不属于安装位置。
"""

#: 厂商目录名（Program Files 下的那一级）
VENDOR_DIRNAME = "Os-Easy"

#: 安装目录的最后一级
INSTALL_DIRNAME = "os-easy multicast teaching system"

#: 配置目录名：core.conf 在安装目录的这个子目录里（不是根目录）
SKIN_DIRNAME = "skin"

#: 主配置文件名
CORE_CONF_NAME = "core.conf"

#: 教师/学生角色持久化文件名（写在安装目录根下）
TEA_SIDE_INI = "TeaSide.ini"

#: 版本文件名（安装目录根下；内容是 {"version":"V10.9.1.5145"}）
VERSION_FILE = "version"

#: 候选安装目录；顺序即优先级，第一个是默认值。
#: 客观事实：厂商的客户端/服务端都是 32 位程序，默认装在 (x86) 下；64 位安装与
#: D: 盘安装是少数派，只作后备候选，不要排到前面去（否则现场探测先命中错目录）。
DEFAULT_INSTALL_DIRS = (
    "C:\\Program Files (x86)\\Os-Easy\\os-easy multicast teaching system",
    "C:\\Program Files\\Os-Easy\\os-easy multicast teaching system",
    "D:\\Os-Easy\\os-easy multicast teaching system",
)

#: 界面/CLI 未显式指定时的默认目录（32 位默认安装位置）
PREFERRED_INSTALL_DIR = DEFAULT_INSTALL_DIRS[0]

#: 关键可执行文件/模块名：补丁页、Agent 投放、服务管控都会按名字找
EXE_TEACHER = "Teacher.exe"
EXE_STUDENT = "Student.exe"
EXE_MMPC = "MMPC.exe"
EXE_MULTICLIENT = "MultiClient.exe"
EXE_DEVICECONTROL = "DeviceControl_x64.exe"
EXE_SCREENRENDER = "ScreenRender.exe"
DLL_STUDENT_LOGIC = "StudentLogic.dll"
DLL_MAIN_LOGIC = "MainLogic.dll"

#: 本工具会读写的厂商配置文件（相对安装目录）
CONF_FILES = (CORE_CONF_NAME, TEA_SIDE_INI)

#: 会被本工具启停的服务名（Windows 服务名，大小写不敏感，统一大写书写）
SERVICE_MMPC = "MMPC"

#: 内核驱动名（.sys 去扩展名；卸载/启停按这个名找）
DRIVERS = ("KbFilter", "OeNetLimit", "easyusbflt", "ProcFireWall",
           "ssdtTookit", "mmcprotect", "npf")

#: 设备控制对象的 Win32 路径（用户态 DeviceIoControl 用）
DEVICE_NETLIMIT = "\\\\.\\OeNetLimit"
DEVICE_USBFLT = "\\\\.\\EasyUsbflt"
DEVICE_KBD = "\\\\.\\Kbd"


def install_dir_choices():
    """候选目录元组，供下拉框/提示复用。"""
    return DEFAULT_INSTALL_DIRS


def default_install_dir():
    """默认目录：即使目标机尚未安装也返回首选路径（界面预填用，绝不返回空）。"""
    return PREFERRED_INSTALL_DIR


__all__ = ["VENDOR_DIRNAME", "INSTALL_DIRNAME", "SKIN_DIRNAME", "CORE_CONF_NAME",
           "TEA_SIDE_INI", "VERSION_FILE", "DEFAULT_INSTALL_DIRS",
           "PREFERRED_INSTALL_DIR",
           "EXE_TEACHER", "EXE_STUDENT", "EXE_MMPC", "EXE_MULTICLIENT",
           "EXE_DEVICECONTROL", "EXE_SCREENRENDER", "DLL_STUDENT_LOGIC",
           "DLL_MAIN_LOGIC", "CONF_FILES", "SERVICE_MMPC", "DRIVERS",
           "DEVICE_NETLIMIT", "DEVICE_USBFLT", "DEVICE_KBD",
           "install_dir_choices", "default_install_dir"]