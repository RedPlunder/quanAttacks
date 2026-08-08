"""
平台适配器抽象基类

定义所有平台适配器必须实现的统一接口。
每个平台的登录、发布、状态检查逻辑在此接口下各自实现。
"""

import json
import logging
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class BasePlatform(ABC):
    """平台适配器抽象基类

    每个财经平台 (同花顺/东方财富/新浪财经) 继承此类,
    实现各自的登录和发布逻辑。

    子类需要实现:
    - get_platform_name()      → 返回平台标识
    - get_platform_label()     → 返回平台中文名称
    - get_login_url()          → 返回登录页面 URL
    - get_publish_url()        → 返回发布页面 URL
    - _do_login(page, creds)   → 执行登录操作
    - _do_publish(page, article) → 执行发布操作

    Cookie 管理:
    - 登录成功后自动保存 Cookie 到文件
    - 下次启动时优先加载 Cookie, 避免重复登录
    """

    def __init__(self, credential, cookie_path: str):
        """
        Args:
            credential: PlatformCredentials 实例
            cookie_path: Cookie 存储文件路径
        """
        self.credential = credential
        self.cookie_path = Path(cookie_path)

    # ==================== 抽象方法 (子类必须实现) ====================

    @abstractmethod
    def get_platform_name(self) -> str:
        """返回平台标识, 如 'tonghuashun'"""
        ...

    @abstractmethod
    def get_platform_label(self) -> str:
        """返回平台中文名称, 如 '同花顺自媒体'"""
        ...

    @abstractmethod
    def get_login_url(self) -> str:
        """返回登录页面 URL"""
        ...

    @abstractmethod
    def get_publish_url(self) -> str:
        """返回文章发布/编辑器页面 URL"""
        ...

    @abstractmethod
    async def _do_login(self, page) -> bool:
        """执行登录操作

        子类在此实现具体的登录步骤:
        1. 导航到登录页面
        2. 填写用户名/密码
        3. 处理验证码 (如有)
        4. 点击登录按钮
        5. 等待登录成功跳转

        Args:
            page: Playwright Page 对象

        Returns:
            登录是否成功
        """
        ...

    @abstractmethod
    async def _do_publish(self, page, article) -> bool:
        """执行文章发布操作

        子类在此实现具体的发布步骤:
        1. 导航到发布/编辑器页面
        2. 填写标题
        3. 填写/粘贴正文 (HTML 或纯文本)
        4. 设置标签、分类等
        5. 点击发布/提交按钮
        6. 等待发布成功提示

        Args:
            page: Playwright Page 对象
            article: Article 数据对象

        Returns:
            发布是否成功
        """
        ...

    # ==================== 公共方法 ====================

    async def login(self, page) -> bool:
        """登录到平台 (带 Cookie 管理)

        优先尝试加载已保存的 Cookie, 如果有效则跳过登录。
        否则执行完整的登录流程并保存 Cookie。

        Args:
            page: Playwright Page 对象

        Returns:
            是否已登录 (含 Cookie 恢复成功)
        """
        # 1. 尝试从文件加载 Cookie
        if self._load_cookies(page):
            logger.info(f"[{self.get_platform_label()}] Cookie 加载成功, 验证登录状态...")
            if await self.check_login_status(page):
                logger.info(f"[{self.get_platform_label()}] Cookie 有效, 已登录")
                return True
            else:
                logger.info(f"[{self.get_platform_label()}] Cookie 已过期, 重新登录")

        # 2. 执行实际登录
        if not self.credential.is_configured:
            logger.error(
                f"[{self.get_platform_label()}] 未配置账号密码, "
                f"请在 .env 中设置 {self.get_platform_name().upper()}_USERNAME 和 "
                f"{self.get_platform_name().upper()}_PASSWORD"
            )
            return False

        success = await self._do_login(page)
        if success:
            self._save_cookies(page)
            logger.info(f"[{self.get_platform_label()}] 登录成功, Cookie 已保存")
        else:
            logger.error(f"[{self.get_platform_label()}] 登录失败")

        return success

    async def publish(self, page, article) -> bool:
        """发布单篇文章

        包含重试逻辑, 失败时自动重试。

        Args:
            page: Playwright Page 对象
            article: Article 数据对象

        Returns:
            是否发布成功
        """
        label = self.get_platform_label()
        logger.info(f"[{label}] 开始发布: {article.title}")

        for attempt in range(1, 4):  # 最多重试3次
            try:
                success = await self._do_publish(page, article)
                if success:
                    logger.info(f"[{label}] 发布成功: {article.title}")
                    return True
                else:
                    logger.warning(
                        f"[{label}] 发布失败 (第{attempt}次): {article.title}"
                    )
            except Exception as e:
                logger.error(
                    f"[{label}] 发布异常 (第{attempt}次): {article.title} - {e}"
                )

        logger.error(f"[{label}] 发布最终失败: {article.title}")
        return False

    async def check_login_status(self, page) -> bool:
        """检查当前登录状态是否有效

        默认实现: 访问发布页面, 如果被重定向到登录页则判定为未登录。
        子类可以覆盖此方法提供更精确的检查。

        Args:
            page: Playwright Page 对象

        Returns:
            是否已登录
        """
        try:
            await page.goto(self.get_publish_url(), wait_until="domcontentloaded", timeout=15000)
            # 如果 URL 中包含 login 字样, 说明被重定向到了登录页
            current_url = page.url.lower()
            if "login" in current_url or "signin" in current_url:
                return False
            return True
        except Exception:
            return False

    # ==================== Cookie 管理 ====================

    def _save_cookies(self, page) -> None:
        """保存浏览器 Cookie 到文件

        Playwright 的 Cookie 格式与 requests 兼容。
        """
        try:
            cookies = page.context.cookies()
            self.cookie_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.cookie_path, "w", encoding="utf-8") as f:
                json.dump(cookies, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"保存 Cookie 失败: {e}")

    def _load_cookies(self, page) -> bool:
        """从文件加载 Cookie 到浏览器

        Returns:
            是否成功加载 (文件存在且有效)
        """
        if not self.cookie_path.exists():
            return False
        try:
            with open(self.cookie_path, "r", encoding="utf-8") as f:
                cookies = json.load(f)
            if cookies:
                page.context.add_cookies(cookies)
                return True
        except Exception as e:
            logger.warning(f"加载 Cookie 失败: {e}")
        return False
