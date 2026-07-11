"""统一的路径解析模块。

之前 _get_data_dir / _get_app_root / _get_state_file / _get_data_path
分散在 books.py / lore.py / state.py / parser.py / character_stories.py
五个文件里各自实现一遍，逻辑稍有不同（有的判断 _MEIPASS，有的判断 frozen，
有的还查 candidates 列表）。本模块统一为一份实现，其余模块直接 import 使用。

使用方式：
    from paths import get_data_dir, get_app_root, ensure_dir

    DATA_DIR = get_data_dir()
    STATE_FILE = DATA_DIR / "state.json"
"""

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """是否运行在 PyInstaller 打包环境中。"""
    return hasattr(sys, "_MEIPASS") or getattr(sys, "frozen", False)


def get_app_root() -> Path:
    """获取应用根目录。

    - 打包环境（onefile）：返回 sys._MEIPASS（临时解压目录）
    - 打包环境（onedir）：返回可执行文件所在目录
    - 开发环境：返回本文件所在目录（项目根）
    """
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # 开发环境
    file_dir = Path(__file__).resolve().parent
    if file_dir.is_dir():
        return file_dir
    return Path.cwd()


def get_data_dir() -> Path:
    """获取数据目录。

    - 打包环境：~/.star_rail_viewer/
    - 开发环境：<app_root>/data/
    """
    if is_frozen():
        home = Path.home()
        data_dir = home / ".star_rail_viewer"
        data_dir.mkdir(parents=True, exist_ok=True)
        return data_dir
    return get_app_root() / "data"


def get_state_file() -> Path:
    """获取状态文件路径。"""
    return get_data_dir() / "state.json"


def get_config_file() -> Path:
    """获取 AI 配置文件路径。"""
    return get_data_dir() / "ai_config.json"


def get_encryption_key_path() -> Path:
    """获取 API Key 加密密钥路径。"""
    if is_frozen():
        home = Path.home()
        key_dir = home / ".star_rail_viewer"
        key_dir.mkdir(parents=True, exist_ok=True)
        return key_dir / ".encryption_key"
    return get_data_dir() / ".encryption_key"


def ensure_dir(path: Path) -> Path:
    """确保目录存在，返回该目录。"""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


# 模块级常量，方便直接 import
DATA_DIR = get_data_dir()
APP_ROOT = get_app_root()
STATE_FILE = get_state_file()
CONFIG_FILE = get_config_file()
