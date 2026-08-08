"""
格式转换模块

将 Markdown 格式的文章转换为各平台所需的 HTML 格式。
处理平台间的格式差异 (标题层级、图片、链接等)。
"""

import re
from typing import Optional

import markdown as md_lib


class ArticleFormatter:
    """文章格式转换器

    将 Markdown 正文转换为 HTML, 并根据各平台要求进行调整。
    """

    def __init__(self):
        # Markdown 转 HTML 的转换器, 启用常用扩展
        self._md = md_lib.Markdown(
            extensions=[
                "extra",            # 表格、代码块、脚注等
                "codehilite",       # 代码高亮
                "nl2br",            # 换行转 <br>
                "sane_lists",       # 更合理的列表解析
            ],
            output_format="html",
        )

    def to_html(self, markdown_text: str) -> str:
        """将 Markdown 文本转换为 HTML

        Args:
            markdown_text: Markdown 格式文本

        Returns:
            HTML 字符串 (不含 <html><body> 包裹)
        """
        html = self._md.reset().convert(markdown_text)
        return html.strip()

    def to_plain_text(self, markdown_text: str) -> str:
        """将 Markdown 转换为纯文本 (去除所有标记)

        Args:
            markdown_text: Markdown 格式文本

        Returns:
            纯文本字符串
        """
        text = markdown_text
        # 去除标题标记
        text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
        # 去除粗体/斜体
        text = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", text)
        # 去除链接 [text](url) → text
        text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
        # 去除图片 ![alt](url)
        text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
        # 去除行内代码
        text = re.sub(r"`(.*?)`", r"\1", text)
        # 去除列表标记
        text = re.sub(r"^[\s]*[-*+]\s+", "", text, flags=re.MULTILINE)
        text = re.sub(r"^[\s]*\d+\.\s+", "", text, flags=re.MULTILINE)
        # 去除水平线
        text = re.sub(r"^[-*_]{3,}\s*$", "", text, flags=re.MULTILINE)
        # 压缩多余空行
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def format_for_tonghuashun(self, title: str, content: str) -> dict:
        """格式化为同花顺平台格式

        同花顺自媒体支持富文本编辑器, 通常接受 HTML 格式。
        标题要求: 15-25字, 信息密度高。

        Args:
            title: 文章标题
            content: Markdown 正文

        Returns:
            {"title": str, "content": str, "content_type": "html"}
        """
        html_content = self.to_html(content)
        return {
            "title": title,
            "content": html_content,
            "content_type": "html",
        }

    def format_for_eastmoney(self, title: str, content: str) -> dict:
        """格式化为东方财富号平台格式

        东方财富号支持富文本, 标题偏重磅/热点风格。
        正文中常用加粗导语。

        Args:
            title: 文章标题
            content: Markdown 正文

        Returns:
            {"title": str, "content": str, "content_type": "html"}
        """
        html_content = self.to_html(content)

        # 东方财富号风格: 在第一段前添加加粗摘要
        # (可在编辑器中选择性使用)
        return {
            "title": title,
            "content": html_content,
            "content_type": "html",
        }

    def format_for_sina(self, title: str, content: str) -> dict:
        """格式化为新浪财经号平台格式

        新浪财经偏传统新闻风格, 支持 HTML。
        标题通常使用"主体: 核心事实"格式。

        Args:
            title: 文章标题
            content: Markdown 正文

        Returns:
            {"title": str, "content": str, "content_type": "html"}
        """
        html_content = self.to_html(content)
        return {
            "title": title,
            "content": html_content,
            "content_type": "html",
        }

    def format_for_platform(
        self, platform: str, title: str, content: str
    ) -> Optional[dict]:
        """根据平台名称选择对应的格式化方法

        Args:
            platform: 平台标识 ('tonghuashun', 'eastmoney', 'sina')
            title: 文章标题
            content: Markdown 正文

        Returns:
            格式化后的字典, 或 None (不支持的平台)
        """
        formatters = {
            "tonghuashun": self.format_for_tonghuashun,
            "eastmoney": self.format_for_eastmoney,
            "sina": self.format_for_sina,
        }
        formatter = formatters.get(platform.lower())
        if formatter:
            return formatter(title, content)
        return None


# 全局单例
_formatter_instance: Optional[ArticleFormatter] = None


def get_formatter() -> ArticleFormatter:
    """获取 ArticleFormatter 单例"""
    global _formatter_instance
    if _formatter_instance is None:
        _formatter_instance = ArticleFormatter()
    return _formatter_instance
