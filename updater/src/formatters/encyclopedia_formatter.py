"""
百科数据格式化器
"""
import logging

logger = logging.getLogger("updater.formatter.encyclopedia")

# 百科文件名映射
ENCYCLOPEDIA_FILENAMES = {
    "星海纪闻": "星海纪闻.txt",
    "专有名词": "专有名词.txt",
    "互动文本": "互动文本.txt",
    "过场提示": "过场提示.txt",
}


class EncyclopediaFormatter:
    """格式化百科数据"""

    @staticmethod
    def should_update(existing: str, new_content: str) -> bool:
        """判断是否需要更新（检查内容是否有实质变化）"""
        if not existing:
            return True

        # 比较去除日期后的内容变化
        import re
        existing_clean = re.sub(r'# 更新日期：\d{4}-\d{2}-\d{2}', '', existing).strip()
        new_clean = re.sub(r'# 更新日期：\d{4}-\d{2}-\d{2}', '', new_content).strip()

        # 如果长度差异大于 5%，认为有变化
        len_diff = abs(len(new_clean) - len(existing_clean))
        if existing_clean and len_diff / len(existing_clean) > 0.05:
            return True

        return existing_clean != new_clean
