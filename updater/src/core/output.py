"""
输出管理模块 — 管理文件写入、备份、测试模式
"""
import json
import os
import shutil
import logging
from datetime import datetime
from typing import Any, Optional

logger = logging.getLogger("updater.output")


class OutputManager:
    """管理输出路径和文件写入"""

    def __init__(self, output_dir: str, test_mode: bool = False,
                 test_output_dir: str = "data_test", backup: bool = True):
        self.output_dir = output_dir
        self.test_mode = test_mode
        self.test_output_dir = test_output_dir
        self.backup = backup

    @property
    def actual_output_dir(self) -> str:
        return self.test_output_dir if self.test_mode else self.output_dir

    def ensure_dir(self, subdir: str = "") -> str:
        """确保目录存在，返回路径"""
        target = os.path.join(self.actual_output_dir, subdir)
        os.makedirs(target, exist_ok=True)
        return target

    def backup_existing(self, filename: str):
        """备份已有文件"""
        if not self.backup or self.test_mode:
            return
        src = os.path.join(self.output_dir, filename)
        if not os.path.exists(src):
            return

        backup_dir = os.path.join(self.output_dir, "backup")
        os.makedirs(backup_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"{filename}.{timestamp}.bak"
        dst = os.path.join(backup_dir, backup_name)

        shutil.copy2(src, dst)
        logger.info("已备份: %s → %s", filename, backup_name)

    def write_text(self, filename: str, content: str, subdir: str = "") -> str:
        """写入文本文件"""
        if not self.test_mode:
            self.backup_existing(filename)
        target_dir = self.ensure_dir(subdir)
        path = os.path.join(target_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info("已写入: %s (%d 行)", path, content.count("\n") + 1)
        return path

    def write_json(self, filename: str, data: Any, subdir: str = "") -> str:
        """写入 JSON 文件"""
        if not self.test_mode:
            self.backup_existing(filename)
        target_dir = self.ensure_dir(subdir)
        path = os.path.join(target_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logger.info("已写入: %s", path)
        return path

    def read_json(self, filename: str, subdir: str = "") -> Any:
        """读取 JSON 文件"""
        for base_dir in [self.actual_output_dir, self.output_dir]:
            path = os.path.join(base_dir, subdir, filename)
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
        return None

    def read_text(self, filename: str, subdir: str = "") -> str:
        """读取文本文件"""
        for base_dir in [self.actual_output_dir, self.output_dir]:
            path = os.path.join(base_dir, subdir, filename)
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    return f.read()
        return ""

    def path_for(self, filename: str, subdir: str = "") -> str:
        """获取输出文件路径"""
        return os.path.join(self.actual_output_dir, subdir, filename)

    RESUME_FILENAME = "_resume_state.json"

    def save_resume(self, update_type: str, remaining: list,
                    total: int) -> str:
        """保存断点状态（原子写入）"""
        state = {
            "update_type": update_type,
            "started_at": datetime.now().isoformat(),
            "total": total,
            "remaining": remaining,
        }
        path = os.path.join(self.actual_output_dir, self.RESUME_FILENAME)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return path

    def load_resume(self) -> Optional[dict]:
        """读取断点状态，不存在返回 None"""
        path = os.path.join(self.actual_output_dir, self.RESUME_FILENAME)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning("断点文件损坏，忽略: %s", e)
            return None

    def clear_resume(self):
        """清除断点状态"""
        path = os.path.join(self.actual_output_dir, self.RESUME_FILENAME)
        if os.path.exists(path):
            os.remove(path)
            logger.info("断点状态已清除")

    @staticmethod
    def should_resume(state: Optional[dict], update_type: str) -> bool:
        """判断是否可以断点续传"""
        if not state:
            return False
        if state.get("update_type") != update_type:
            return False
        remaining = state.get("remaining", [])
        return len(remaining) > 0
