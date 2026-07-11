"""
配置管理模块
"""
import json
import os
from typing import Any, Optional

DEFAULT_CONFIG = {
    "base_url": "https://wiki.biligame.com/sr",
    "output_dir": "E:\\final_complete\\data",
    "test_output_dir": "E:\\final_complete\\data_test",
    "delay": 1.0,
    "adaptive_delay": True,
    "min_delay": 0.1,
    "max_delay": 5.0,
    "max_retries": 3,
    "overwrite": False,
    "mode": "incremental",
    "resume": True,
}


class Config:
    def __init__(self, config_path: Optional[str] = None):
        self.data = dict(DEFAULT_CONFIG)
        self.config_path = config_path
        if config_path and os.path.exists(config_path):
            self._load(config_path)

    def _load(self, path: str):
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
            self.data.update(loaded)

    def save(self, path: Optional[str] = None):
        target = path or self.config_path
        if target:
            with open(target, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def set(self, key: str, value: Any):
        self.data[key] = value

    @property
    def output_dir(self) -> str:
        return self.data["output_dir"]

    @output_dir.setter
    def output_dir(self, value: str):
        self.data["output_dir"] = value

    @property
    def test_output_dir(self) -> str:
        return self.data.get("test_output_dir", "E:\\final_complete\\data_test")

    @property
    def test_mode(self) -> bool:
        return self.data.get("test_mode", False)

    @test_mode.setter
    def test_mode(self, value: bool):
        self.data["test_mode"] = value

    @property
    def actual_output_dir(self) -> str:
        return self.test_output_dir if self.test_mode else self.output_dir

    @property
    def overwrite(self) -> bool:
        return self.data["overwrite"]

    @overwrite.setter
    def overwrite(self, value: bool):
        self.data["overwrite"] = value

    @property
    def mode(self) -> str:
        return self.data.get("mode", "incremental")

    @mode.setter
    def mode(self, value: str):
        self.data["mode"] = value

    @property
    def delay(self) -> float:
        return float(self.data.get("delay", 1.0))

    @property
    def adaptive_delay(self) -> bool:
        return bool(self.data.get("adaptive_delay", True))

    @property
    def resume(self) -> bool:
        return bool(self.data.get("resume", True))

    @resume.setter
    def resume(self, value: bool):
        self.data["resume"] = value
