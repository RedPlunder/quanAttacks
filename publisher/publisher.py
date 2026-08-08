"""
发布引擎核心模块

协调各模块完成文章发布的完整流程:
1. 启动浏览器 (Playwright)
2. 登录目标平台
3. 读取待发布文章
4. 逐个平台、逐篇文章发布
5. 记录发布结果
6. 更新文章状态
"""

import asyncio
import logging
import random
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict

from .config import Config, load_config
from .article_reader import ArticleReader, Article
from .platform_base import BasePlatform
from .platforms import TonghuashunPlatform, EastmoneyPlatform, SinaPlatform

logger = logging.getLogger(__name__)


# 平台注册表: 名称 → 平台类
PLATFORM_REGISTRY = {
    "tonghuashun": TonghuashunPlatform,
    "eastmoney": EastmoneyPlatform,
    "sina": SinaPlatform,
}


class PublishResult:
    """单次发布结果"""

    def __init__(self, article_title: str, platform: str):
        self.article_title = article_title
        self.platform = platform
        self.success: bool = False
        self.error: Optional[str] = None
        self.timestamp: str = datetime.now().isoformat()

    def __repr__(self) -> str:
        status = "OK" if self.success else "FAIL"
        return f"[{status}] {self.platform}: {self.article_title}"


class PublishReport:
    """发布报告"""

    def __init__(self):
        self.results: List[PublishResult] = []
        self.start_time: str = datetime.now().isoformat()
        self.end_time: Optional[str] = None

    def add(self, result: PublishResult):
        self.results.append(result)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def success_count(self) -> int:
        return sum(1 for r in self.results if r.success)

    @property
    def fail_count(self) -> int:
        return sum(1 for r in self.results if not r.success)

    def summary(self) -> str:
        """生成摘要报告"""
        self.end_time = datetime.now().isoformat()
        lines = [
            "=" * 50,
            "  发布报告",
            "=" * 50,
            f"  开始时间: {self.start_time}",
            f"  结束时间: {self.end_time}",
            f"  总计: {self.total} | 成功: {self.success_count} | 失败: {self.fail_count}",
            "-" * 50,
        ]
        for result in self.results:
            lines.append(f"  {result}")
        lines.append("=" * 50)
        return "\n".join(lines)


class Publisher:
    """发布引擎

    管理浏览器生命周期、平台登录、文章发布全流程。

    使用方式:
        publisher = Publisher(config)
        report = await publisher.run(articles, platforms=["tonghuashun"])
        print(report.summary())
    """

    def __init__(self, config: Optional[Config] = None):
        """
        Args:
            config: 配置对象, 不传则自动加载
        """
        self.config = config or load_config()
        self.reader = ArticleReader(self.config.articles_dir)
        self._browser = None
        self._context = None
        self._page = None
        self._launched_platforms: Dict[str, bool] = {}  # 记录已登录的平台

    async def run(
        self,
        articles: Optional[List[Article]] = None,
        platforms: Optional[List[str]] = None,
        dry_run: bool = False,
    ) -> PublishReport:
        """执行发布流程

        Args:
            articles: 要发布的文章列表, 为 None 则发布所有草稿
            platforms: 目标平台列表, 为 None 则使用文章自身指定的平台
            dry_run: True 则只模拟不实际发布

        Returns:
            PublishReport 发布报告
        """
        report = PublishReport()

        # --- 准备文章列表 ---
        if articles is None:
            articles = self.reader.list_drafts()

        if not articles:
            logger.warning("没有待发布的文章")
            return report

        logger.info(f"共 {len(articles)} 篇文章待处理")

        if dry_run:
            logger.info("=== DRY RUN 模式 - 不会实际发布 ===")

        # --- 处理每篇文章 (dry_run 不需要浏览器) ---
        for i, article in enumerate(articles):
            logger.info(f"\n{'='*40}")
            logger.info(f"处理文章 ({i+1}/{len(articles)}): {article.title}")
            logger.info(f"{'='*40}")

            # 确定目标平台
            target_platforms = platforms or article.target_platforms
            if not target_platforms:
                # 默认发布到所有配置了凭证的平台
                target_platforms = [
                    name for name in PLATFORM_REGISTRY
                    if self.config.get_platform_credentials(name).is_configured
                ]
                if not target_platforms:
                    logger.error("没有指定目标平台, 且没有配置任何平台凭证")
                    continue

            logger.info(f"  目标平台: {', '.join(target_platforms)}")

            # 对每个平台发布
            for platform_name in target_platforms:
                if dry_run:
                    # 模拟发布
                    logger.info(
                        f"  [DRY RUN] 将在 {platform_name} 发布: "
                        f"{article.title}"
                    )
                    result = PublishResult(article.title, platform_name)
                    result.success = True
                    report.add(result)
                    continue

                # --- 实际发布: 需要启动浏览器 ---
                if self._browser is None:
                    try:
                        from playwright.async_api import async_playwright

                        pw = await async_playwright().start()
                        browser_type = getattr(pw, self.config.browser.browser_type, pw.chromium)
                        self._browser = await browser_type.launch(
                            headless=self.config.browser.headless,
                            slow_mo=self.config.browser.slow_mo,
                        )
                        self._context = await self._browser.new_context(
                            viewport={"width": 1280, "height": 800},
                            user_agent=(
                                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                "AppleWebKit/537.36 (KHTML, like Gecko) "
                                "Chrome/120.0.0.0 Safari/537.36"
                            ),
                        )
                        self._page = await self._context.new_page()
                    except ImportError:
                        logger.error(
                            "请先安装 Playwright: pip install playwright && playwright install chromium"
                        )
                        return report

                # --- 获取或创建平台实例 ---
                platform = self._get_platform(platform_name)
                if platform is None:
                    result = PublishResult(article.title, platform_name)
                    result.error = f"不支持的平台: {platform_name}"
                    report.add(result)
                    continue

                # --- 登录 (如果还没登录) ---
                if platform_name not in self._launched_platforms:
                    logged_in = await platform.login(self._page)
                    if logged_in:
                        self._launched_platforms[platform_name] = True
                    else:
                        result = PublishResult(article.title, platform_name)
                        result.error = "登录失败"
                        report.add(result)
                        continue

                # --- 发布 ---
                success = await platform.publish(self._page, article)
                result = PublishResult(article.title, platform_name)
                result.success = success
                if not success:
                    result.error = "发布失败"
                report.add(result)

                # --- 平台间间隔 ---
                await asyncio.sleep(random.uniform(3, 6))

            # --- 文章间间隔 ---
            if i < len(articles) - 1 and not dry_run:
                interval = self.config.publish.interval
                logger.info(f"  等待 {interval} 秒后处理下一篇文章...")
                await asyncio.sleep(interval)

        # --- 清理资源 ---
        if self._browser:
            await self._browser.close()
            self._browser = None

        # --- 更新文章状态 ---
        if not dry_run:
            for article in articles:
                # 检查该文章是否所有目标平台都发布成功
                article_results = [
                    r for r in report.results
                    if r.article_title == article.title
                ]
                if article_results and all(r.success for r in article_results):
                    self.reader.update_status(article, "published")
                    logger.info(f"文章状态已更新为 published: {article.title}")

        return report

    async def login_only(self, platforms: List[str]) -> Dict[str, bool]:
        """仅执行登录操作 (用于首次设置或刷新登录)

        Args:
            platforms: 要登录的平台列表

        Returns:
            {平台名: 是否成功}
        """
        results = {}
        try:
            from playwright.async_api import async_playwright

            pw = await async_playwright().start()
            browser_type = getattr(pw, self.config.browser.browser_type, pw.chromium)
            self._browser = await browser_type.launch(
                headless=False,  # 登录必须可见
                slow_mo=self.config.browser.slow_mo,
            )
            self._context = await self._browser.new_context(
                viewport={"width": 1280, "height": 800},
            )
            self._page = await self._context.new_page()

            for name in platforms:
                platform = self._get_platform(name)
                if platform is None:
                    results[name] = False
                    continue
                results[name] = await platform.login(self._page)

        except Exception as e:
            logger.error(f"登录过程异常: {e}")
        finally:
            if self._browser:
                await self._browser.close()

        return results

    def _get_platform(self, name: str) -> Optional[BasePlatform]:
        """根据名称获取平台适配器实例

        Args:
            name: 平台标识

        Returns:
            BasePlatform 实例或 None
        """
        name = name.lower()
        platform_cls = PLATFORM_REGISTRY.get(name)
        if platform_cls is None:
            logger.error(f"未知平台: {name}, 支持: {list(PLATFORM_REGISTRY.keys())}")
            return None

        creds = self.config.get_platform_credentials(name)
        if creds is None:
            logger.error(f"未找到平台 {name} 的凭证配置")
            return None

        return platform_cls(
            credential=creds,
            cookie_path=str(Path(self.config.cookies_dir) / f"{name}.json"),
        )
