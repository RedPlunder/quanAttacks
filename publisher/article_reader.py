"""
文章读取与解析模块

扫描 articals/ 目录, 解析 Markdown + YAML Frontmatter 格式的文章文件。
支持按状态、平台、日期等条件过滤。
"""

import os
import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import date

import frontmatter
import yaml


@dataclass
class Article:
    """文章数据模型"""
    # 文件信息
    filepath: str = ""          # 文件完整路径
    filename: str = ""          # 文件名

    # Frontmatter 元数据 (从 YAML 头部解析)
    title: str = ""             # 文章标题
    date: str = ""              # 发布日期 "YYYY-MM-DD"
    author: str = "财经观察"     # 作者
    tags: List[str] = field(default_factory=list)       # 标签列表
    platforms: List[str] = field(default_factory=list)  # 目标平台
    category: str = "新闻"       # 分类: 新闻/公告/分析
    status: str = "draft"       # 状态: draft/published

    # 正文内容
    content: str = ""           # Markdown 原文
    summary: str = ""           # 摘要 (frontmatter 中的 summary 或正文前200字)

    def __post_init__(self):
        """规范化数据"""
        # 确保 platforms 是列表
        if isinstance(self.platforms, str):
            self.platforms = [p.strip() for p in self.platforms.split(",") if p.strip()]
        # 确保 tags 是列表
        if isinstance(self.tags, str):
            self.tags = [t.strip() for t in self.tags.split(",") if t.strip()]

    @property
    def is_draft(self) -> bool:
        """是否为草稿"""
        return self.status == "draft"

    @property
    def target_platforms(self) -> List[str]:
        """获取目标平台列表 (小写, 去重)"""
        return list(dict.fromkeys(p.lower() for p in self.platforms))

    def __repr__(self) -> str:
        return (
            f"Article(title={self.title!r}, status={self.status!r}, "
            f"platforms={self.platforms!r}, file={self.filename!r})"
        )


class ArticleReader:
    """文章读取器

    扫描指定目录, 解析所有 .md 文件, 返回 Article 对象列表。
    """

    # 有效的平台名称
    VALID_PLATFORMS = {"tonghuashun", "eastmoney", "sina"}

    def __init__(self, articles_dir: str):
        """
        Args:
            articles_dir: 文章存放目录的路径
        """
        self.articles_dir = Path(articles_dir)
        if not self.articles_dir.exists():
            self.articles_dir.mkdir(parents=True, exist_ok=True)

    def scan(self) -> List[Article]:
        """扫描目录下所有 .md 文件并解析

        Returns:
            Article 对象列表
        """
        articles = []
        for md_file in sorted(self.articles_dir.glob("*.md")):
            try:
                article = self._parse_file(md_file)
                if article:
                    articles.append(article)
            except Exception as e:
                print(f"[WARN] 解析文件失败: {md_file.name} - {e}")
        return articles

    def list_drafts(self) -> List[Article]:
        """列出所有待发布的草稿

        Returns:
            状态为 'draft' 的文章列表
        """
        return [a for a in self.scan() if a.is_draft]

    def list_published(self) -> List[Article]:
        """列出已发布的文章

        Returns:
            状态为 'published' 的文章列表
        """
        return [a for a in self.scan() if a.status == "published"]

    def filter_by_platform(
        self, articles: List[Article], platform: str
    ) -> List[Article]:
        """按目标平台过滤

        Args:
            articles: Article 列表
            platform: 平台名称 (如 'tonghuashun')

        Returns:
            匹配的文章列表
        """
        platform_lower = platform.lower()
        return [
            a for a in articles
            if platform_lower in a.target_platforms or not a.target_platforms
        ]
        # 注意: 未指定 platforms 的文章默认发布到所有平台

    def get_article(self, filepath: str) -> Optional[Article]:
        """读取指定的单篇文章

        Args:
            filepath: 文件路径 (可以是相对于 articles_dir 的文件名或绝对路径)

        Returns:
            Article 对象, 如果文件不存在则返回 None
        """
        path = Path(filepath)
        if not path.is_absolute():
            path = self.articles_dir / path
        if not path.exists():
            print(f"[ERROR] 文件不存在: {path}")
            return None
        return self._parse_file(path)

    def update_status(self, article: Article, new_status: str) -> bool:
        """更新文章的 frontmatter 状态

        直接修改 .md 文件中的 status 字段。

        Args:
            article: Article 对象
            new_status: 新状态值

        Returns:
            是否更新成功
        """
        filepath = Path(article.filepath)
        if not filepath.exists():
            return False

        content = filepath.read_text(encoding="utf-8")
        # 替换 status 行
        new_content = re.sub(
            r"^status:\s*.*$",
            f"status: {new_status}",
            content,
            flags=re.MULTILINE,
        )
        if new_content != content:
            filepath.write_text(new_content, encoding="utf-8")
            article.status = new_status
            return True
        return False

    def _parse_file(self, filepath: Path) -> Optional[Article]:
        """解析单个 Markdown 文件

        Args:
            filepath: 文件路径

        Returns:
            Article 对象
        """
        post = frontmatter.load(str(filepath))

        # 提取元数据
        metadata = dict(post.metadata) if post.metadata else {}

        # 生成摘要: frontmatter 中的 summary 或正文前200字
        summary = metadata.get("summary", "")
        if not summary:
            raw_text = post.content.strip()
            # 去除 Markdown 标记 (
            clean_text = re.sub(r"[#*>`\[\]()!|~]", "", raw_text)
            clean_text = re.sub(r"\s+", " ", clean_text)
            summary = clean_text[:200]

        article = Article(
            filepath=str(filepath.resolve()),
            filename=filepath.name,
            title=metadata.get("title", filepath.stem),
            date=str(metadata.get("date", date.today().isoformat())),
            author=metadata.get("author", "财经观察"),
            tags=metadata.get("tags", []),
            platforms=metadata.get("platforms", []),
            category=metadata.get("category", "新闻"),
            status=metadata.get("status", "draft"),
            content=post.content.strip(),
            summary=summary,
        )

        return article
