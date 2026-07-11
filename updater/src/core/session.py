"""
网络请求模块 — 带自适应限速、重试、User-Agent 管理
（手动重试，避免 urllib3 信号冲突）
"""
import time
import logging
from typing import Optional

import requests

logger = logging.getLogger("updater.session")


class AdaptiveSession:
    """带自适应延迟的网络会话

    根据请求成功率自动调整延迟时间：
    - 连续失败 → 逐步增加延迟（最高 max_delay）
    - 连续成功 → 逐步降低延迟（最低 min_delay）
    """

    BASE_URL = "https://wiki.biligame.com"
    SR_URL = f"{BASE_URL}/sr"

    def __init__(self, delay: float = 1.0, min_delay: float = 0.1,
                 max_delay: float = 5.0, max_retries: int = 3,
                 adaptive: bool = True):
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.adaptive = adaptive
        self.max_retries = max_retries

        self._current_delay = delay
        self._consecutive_success = 0
        self._consecutive_failures = 0
        self._last_request_time = 0.0

        # 构建 session（不使用 Retry 适配器，避免 signal 冲突）
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": f"{self.SR_URL}/%E9%A6%96%E9%A1%B5",
        })

    def _wait_if_needed(self):
        """保证请求间隔不小于当前延迟"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._current_delay:
            time.sleep(self._current_delay - elapsed)

    def _adjust_delay(self, success: bool):
        """自适应调整延迟"""
        if not self.adaptive:
            return
        if success:
            self._consecutive_success += 1
            self._consecutive_failures = 0
            if self._consecutive_success >= 5 and self._current_delay > self.min_delay:
                self._current_delay = max(self.min_delay, self._current_delay * 0.8)
                self._consecutive_success = 0
        else:
            self._consecutive_failures += 1
            self._consecutive_success = 0
            self._current_delay = min(self.max_delay, self._current_delay * 2.0)
            logger.warning("请求失败，延迟调整为 %.1fs", self._current_delay)

    def get(self, url: str, **kwargs) -> Optional[requests.Response]:
        """发送 GET 请求，手动重试（避免 signal 线程冲突）"""
        timeout = kwargs.pop("timeout", 10)

        for attempt in range(self.max_retries + 1):
            self._wait_if_needed()

            try:
                resp = self.session.get(url, timeout=timeout, **kwargs)
                resp.encoding = "utf-8"
                self._last_request_time = time.time()

                if resp.status_code == 200:
                    self._adjust_delay(success=True)
                    return resp

                # 可重试的状态码
                if resp.status_code in (429, 500, 502, 503, 504):
                    logger.warning("HTTP %d (%s), 重试 %d/%d",
                                   resp.status_code, url, attempt + 1, self.max_retries)
                    self._adjust_delay(success=False)
                    if attempt < self.max_retries:
                        time.sleep(self._current_delay)
                    continue

                logger.warning("HTTP %d: %s", resp.status_code, url)
                self._adjust_delay(success=False)
                return None

            except (requests.ConnectionError, requests.Timeout) as e:
                self._last_request_time = time.time()
                self._adjust_delay(success=False)
                logger.warning("请求异常 (%s), 重试 %d/%d: %s",
                               url, attempt + 1, self.max_retries, e)
                if attempt < self.max_retries:
                    time.sleep(self._current_delay)
                continue

            except requests.RequestException as e:
                logger.error("请求失败: %s — %s", url, e)
                self._last_request_time = time.time()
                self._adjust_delay(success=False)
                return None

        logger.error("重试耗尽: %s", url)
        return None

    def warmup(self) -> bool:
        """预热：获取首页 cookie"""
        resp = self.get(f"{self.SR_URL}/%E9%A6%96%E9%A1%B5")
        if resp:
            logger.info("预热成功, cookies: %d", len(self.session.cookies))
            return True
        logger.warning("预热失败")
        return False

    @property
    def current_delay(self) -> float:
        return self._current_delay

    def set_delay(self, delay: float):
        self._current_delay = delay
