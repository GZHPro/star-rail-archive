#!/usr/bin/env python
"""
崩铁 WIKI 数据更新器 — GUI 入口（tkinter）
"""
import logging
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
except ImportError:
    print("tkinter 不可用，请使用 CLI 模式: python cli.py --all")
    sys.exit(1)

from core.config import Config
from updater import WikiUpdater

logger = logging.getLogger("updater.gui")

# 任务分类列表
CATEGORIES = [
    "开拓任务", "开拓续闻", "同行任务",
    "冒险任务", "活动任务", "日常任务", "交互事件",
]

# 更新内容类型
UPDATE_TYPES = [
    ("任务剧情", "missions"),
    ("书架读物", "books"),
    ("百科词条", "encyclopedia"),
]


class UpdaterGUI:
    """更新器 GUI"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("崩铁 WIKI 数据更新器")
        self.root.geometry("720x580")
        self.root.resizable(True, True)

        # 配置
        config_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "config.json"
        )
        self.config = Config(config_path)

        self.updater: WikiUpdater = None
        self.running = False
        self.update_thread: threading.Thread = None

        self._build_ui()

    def _build_ui(self):
        """构建界面"""
        # === 主布局 ===
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # === 左侧：数据分类选择 ===
        left_frame = ttk.LabelFrame(main_frame, text="更新内容", padding=8)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # 任务分类勾选
        ttk.Label(left_frame, text="任务分类：").pack(anchor=tk.W)

        self.mission_vars = {}
        for cat in CATEGORIES:
            var = tk.BooleanVar(value=True)
            self.mission_vars[cat] = var
            ttk.Checkbutton(left_frame, text=cat, variable=var).pack(
                anchor=tk.W, padx=10
            )

        ttk.Separator(left_frame, orient=tk.HORIZONTAL).pack(
            fill=tk.X, pady=5
        )

        # 更新内容类型
        self.type_vars = {}
        for label, key in UPDATE_TYPES:
            var = tk.BooleanVar(value=True)
            self.type_vars[key] = var
            ttk.Checkbutton(left_frame, text=label, variable=var).pack(
                anchor=tk.W, padx=10
            )

        # === 右侧：设置与控制 ===
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))

        # 设置
        settings_frame = ttk.LabelFrame(right_frame, text="设置", padding=8)
        settings_frame.pack(fill=tk.X, pady=(0, 5))

        # 输出路径
        ttk.Label(settings_frame, text="输出目录：").grid(
            row=0, column=0, sticky=tk.W, pady=2
        )
        self.output_var = tk.StringVar(value=self.config.output_dir)
        output_entry = ttk.Entry(settings_frame, textvariable=self.output_var)
        output_entry.grid(row=0, column=1, sticky=tk.EW, padx=5, pady=2)
        ttk.Button(settings_frame, text="浏览", command=self._browse_output).grid(
            row=0, column=2, padx=2
        )

        # 请求间隔
        ttk.Label(settings_frame, text="请求间隔(秒)：").grid(
            row=1, column=0, sticky=tk.W, pady=2
        )
        self.delay_var = tk.DoubleVar(value=self.config.delay)
        delay_spin = ttk.Spinbox(
            settings_frame, from_=0.1, to=10.0, increment=0.1,
            textvariable=self.delay_var, width=8
        )
        delay_spin.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)

        # 模式选项
        mode_frame = ttk.Frame(settings_frame)
        mode_frame.grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=5)

        self.test_var = tk.BooleanVar(value=self.config.test_mode)
        ttk.Checkbutton(mode_frame, text="测试模式", variable=self.test_var).pack(
            side=tk.LEFT, padx=(0, 10)
        )

        self.overwrite_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(mode_frame, text="覆盖已有任务", variable=self.overwrite_var).pack(
            side=tk.LEFT, padx=(0, 10)
        )

        self.full_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(mode_frame, text="全量刷新", variable=self.full_var).pack(
            side=tk.LEFT
        )

        # 按钮
        btn_frame = ttk.Frame(right_frame)
        btn_frame.pack(fill=tk.X, pady=10)

        self.start_btn = ttk.Button(
            btn_frame, text="▶ 开始更新", command=self._start_update
        )
        self.start_btn.pack(side=tk.LEFT, padx=(0, 5), fill=tk.X, expand=True)

        self.stop_btn = ttk.Button(
            btn_frame, text="■ 停止", command=self._stop_update, state=tk.DISABLED
        )
        self.stop_btn.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 进度条
        self.progress = ttk.Progressbar(
            right_frame, mode="indeterminate"
        )
        self.progress.pack(fill=tk.X, pady=5)

        # 日志
        log_frame = ttk.LabelFrame(right_frame, text="日志", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 0))

        self.log_text = tk.Text(log_frame, height=12, wrap=tk.WORD,
                                font=("Consolas", 9))
        log_scroll = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)

        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # 状态栏
        self.status_var = tk.StringVar(value="就绪")
        status_bar = ttk.Label(
            self.root, textvariable=self.status_var,
            relief=tk.SUNKEN, anchor=tk.W
        )
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

        # 列权重
        settings_frame.columnconfigure(1, weight=1)

        # 重定向日志
        self._setup_log_redirect()

    def _setup_log_redirect(self):
        """重定向日志到 GUI"""

        class TextHandler(logging.Handler):
            def __init__(self, text_widget):
                super().__init__()
                self.text_widget = text_widget

            def emit(self, record):
                msg = self.format(record)
                self.text_widget.after(0, self._append, msg)

            def _append(self, msg):
                self.text_widget.insert(tk.END, msg + "\n")
                self.text_widget.see(tk.END)

        handler = TextHandler(self.log_text)
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S"
        ))
        logging.getLogger("updater").addHandler(handler)
        logging.getLogger("updater").setLevel(logging.INFO)

    def _browse_output(self):
        """浏览输出目录"""
        path = filedialog.askdirectory(
            title="选择输出目录",
            initialdir=self.output_var.get()
        )
        if path:
            self.output_var.set(path)

    def _get_selected_categories(self) -> list[str]:
        """获取勾选的任务分类"""
        return [
            cat for cat, var in self.mission_vars.items()
            if var.get()
        ]

    def _start_update(self):
        """开始更新"""
        if self.running:
            return
        if self.update_thread and self.update_thread.is_alive():
            logger.warning("上次更新线程仍在运行，请等待或强制停止")
            return

        # 验证
        categories = self._get_selected_categories()
        active_types = [
            key for key, var in self.type_vars.items()
            if var.get()
        ]
        if not active_types:
            messagebox.showwarning("提示", "请至少选择一项更新内容")
            return

        # 更新配置
        self.config.output_dir = self.output_var.get()
        self.config.set("delay", self.delay_var.get())
        self.config.test_mode = self.test_var.get()
        self.config.overwrite = self.overwrite_var.get()
        self.config.mode = "full" if self.full_var.get() else "incremental"

        # 重置中断标记
        WikiUpdater._interrupted = False

        # 更新状态
        self.running = True
        self.start_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)
        self.progress.start()
        self.status_var.set("更新中...")

        self.log_text.insert(tk.END, "\n" + "=" * 50 + "\n")
        self.log_text.insert(tk.END, "开始更新...\n")
        self.log_text.see(tk.END)

        # 在新线程中运行
        self.update_thread = threading.Thread(
            target=self._run_update,
            args=(categories, active_types),
            daemon=True
        )
        self.update_thread.start()

    def _run_update(self, categories, active_types):
        """在后台线程中执行更新"""
        try:
            self.updater = WikiUpdater(self.config)

            include_missions = "missions" in active_types
            include_books = "books" in active_types
            include_encyclopedia = "encyclopedia" in active_types

            if include_missions:
                self.updater.update_missions(
                    categories=categories if categories else None,
                    force_full=self.full_var.get()
                )
                if WikiUpdater._interrupted:
                    self.root.after(0, self._on_update_complete, "已中断（任务剧情）")
                    return

            if include_books:
                self.updater.update_books()
                if WikiUpdater._interrupted:
                    self.root.after(0, self._on_update_complete, "已中断（书架读物）")
                    return

            if include_encyclopedia:
                self.updater.update_encyclopedia()
                if WikiUpdater._interrupted:
                    self.root.after(0, self._on_update_complete, "已中断（百科词条）")
                    return

            self.root.after(0, self._on_update_complete, "更新完成！")

        except Exception as e:
            logger.error("更新异常: %s", e)
            self.root.after(0, self._on_update_complete, f"更新失败: {e}")

    def _on_update_complete(self, message):
        """更新完成回调"""
        self.running = False
        self.start_btn.configure(state=tk.NORMAL)
        self.stop_btn.configure(state=tk.DISABLED)
        self.progress.stop()
        self.status_var.set(message)

        if self.updater and "已中断" not in message:
            self.updater._print_summary()

        self.log_text.insert(tk.END, f"\n{message}\n")
        self.log_text.see(tk.END)

    def _stop_update(self):
        """停止更新"""
        WikiUpdater._interrupted = True
        if self.updater:
            self.updater.session.session.close()
        self.running = False
        self.start_btn.configure(state=tk.NORMAL)
        self.stop_btn.configure(state=tk.DISABLED)
        self.progress.stop()
        self.status_var.set("已停止")
        self.log_text.insert(tk.END, "\n用户已停止更新\n")


def main():
    root = tk.Tk()
    app = UpdaterGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
