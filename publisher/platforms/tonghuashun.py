"""
同花顺自媒体平台适配器

同花顺自媒体 (mj.10jqka.com.cn) 是同花顺旗下的内容创作平台。
发布者可通过该平台发布财经分析、市场解读等内容。

登录方式: 手机号 + 验证码 / 密码
编辑器: 富文本编辑器, 支持 HTML 格式

注意:
- 本适配器基于平台常见的页面结构编写
- CSS 选择器和 XPath 可能需要根据实际页面调整
- 首次使用时建议在非 headless 模式下观察登录流程
"""

import asyncio
import random
import logging

from ..platform_base import BasePlatform
from ..article_reader import Article
from ..formatter import get_formatter

logger = logging.getLogger(__name__)


class TonghuashunPlatform(BasePlatform):
    """同花顺自媒体平台"""

    def get_platform_name(self) -> str:
        return "tonghuashun"

    def get_platform_label(self) -> str:
        return "同花顺自媒体"

    def get_login_url(self) -> str:
        return "https://mj.10jqka.com.cn/"

    def get_publish_url(self) -> str:
        # 同花顺自媒体创作中心 - 写文章页面
        return "https://mj.10jqka.com.cn/write"

    async def _do_login(self, page) -> bool:
        """执行同花顺自媒体登录

        流程:
        1. 导航到自媒体首页
        2. 点击"登录"按钮
        3. 选择手机号登录
        4. 输入手机号和密码
        5. 点击登录
        6. 等待跳转到创作中心

        注意: 同花顺可能使用滑块验证码或短信验证码,
        如果遇到验证码, 程序会暂停等待手动处理。
        """
        try:
            # --- 步骤1: 导航到自媒体首页 ---
            await page.goto(self.get_login_url(), wait_until="domcontentloaded", timeout=30000)
            await self._random_delay(1, 2)

            # --- 步骤2: 查找并点击登录入口 ---
            # 常见的登录按钮选择器 (需根据实际页面调整):
            # - 页面右上角的"登录"链接
            # - 弹窗中的登录按钮
            login_selectors = [
                'a:has-text("登录")',
                'button:has-text("登录")',
                '.login-btn',
                '#loginBtn',
                '[class*="login"]',
            ]

            clicked = False
            for selector in login_selectors:
                try:
                    login_btn = page.locator(selector).first
                    if await login_btn.is_visible(timeout=2000):
                        await login_btn.click()
                        clicked = True
                        logger.info("点击登录按钮成功")
                        break
                except Exception:
                    continue

            if not clicked:
                logger.warning("未找到登录按钮, 可能在已登录状态或页面结构已变化")
                # 尝试直接进入发布页面看是否已登录
                return await self.check_login_status(page)

            await self._random_delay(1, 2)

            # --- 步骤3: 切换到手机号/密码登录 ---
            # 有些平台默认显示扫码登录, 需要切换到密码登录
            password_login_selectors = [
                'a:has-text("密码登录")',
                'span:has-text("密码登录")',
                'div:has-text("密码登录")',
                '.password-login',
            ]
            for selector in password_login_selectors:
                try:
                    tab = page.locator(selector).first
                    if await tab.is_visible(timeout=2000):
                        await tab.click()
                        await self._random_delay(0.5, 1)
                        break
                except Exception:
                    continue

            # --- 步骤4: 填写手机号和密码 ---
            # 手机号输入框
            phone_selectors = [
                'input[type="tel"]',
                'input[placeholder*="手机"]',
                'input[name="phone"]',
                'input[name="mobile"]',
                'input[name="username"]',
                '#phone',
            ]
            phone_input = None
            for selector in phone_selectors:
                try:
                    phone_input = page.locator(selector).first
                    if await phone_input.is_visible(timeout=2000):
                        break
                except Exception:
                    continue

            if phone_input:
                await phone_input.fill(self.credential.username)
                logger.info("已填写手机号")
            else:
                logger.error("未找到手机号输入框")
                return False

            # 密码输入框
            pwd_selectors = [
                'input[type="password"]',
                'input[placeholder*="密码"]',
                'input[name="password"]',
                'input[name="pwd"]',
                '#password',
            ]
            pwd_input = None
            for selector in pwd_selectors:
                try:
                    pwd_input = page.locator(selector).first
                    if await pwd_input.is_visible(timeout=2000):
                        break
                except Exception:
                    continue

            if pwd_input:
                await pwd_input.fill(self.credential.password)
                logger.info("已填写密码")
            else:
                logger.error("未找到密码输入框")
                return False

            # --- 步骤5: 检查验证码 ---
            captcha_selectors = [
                '.captcha',
                '#captcha',
                '[class*="verify"]',
                'iframe[src*="captcha"]',
                '.slider-captcha',
            ]
            has_captcha = False
            for selector in captcha_selectors:
                try:
                    el = page.locator(selector).first
                    if await el.is_visible(timeout=1000):
                        has_captcha = True
                        logger.warning(
                            "检测到验证码! 请在浏览器中手动完成验证, "
                            "程序将等待最多 60 秒..."
                        )
                        # 等待验证码元素消失 (说明验证通过)
                        try:
                            await el.wait_for(state="hidden", timeout=60000)
                            logger.info("验证码已通过")
                        except Exception:
                            logger.error("验证码等待超时")
                            return False
                        break
                except Exception:
                    continue

            # --- 步骤6: 点击登录按钮 ---
            submit_selectors = [
                'button:has-text("登录")',
                'button:has-text("登 录")',
                'input[type="submit"]',
                '.submit-btn',
                '#submitBtn',
                '[class*="submit"]',
            ]
            for selector in submit_selectors:
                try:
                    submit_btn = page.locator(selector).first
                    if await submit_btn.is_visible(timeout=2000):
                        await submit_btn.click()
                        logger.info("已点击登录按钮")
                        break
                except Exception:
                    continue

            # --- 步骤7: 等待登录成功 ---
            # 等待页面跳转或出现用户信息
            await self._random_delay(2, 4)

            # 检查是否登录成功: URL 不再包含 login
            await page.wait_for_load_state("networkidle", timeout=15000)
            current_url = page.url.lower()
            if "login" not in current_url:
                logger.info("登录成功")
                return True

            # 额外检查: 查找用户头像/昵称等登录态元素
            logged_in_selectors = [
                '.user-avatar',
                '.user-name',
                '.user-info',
                '[class*="avatar"]',
            ]
            for selector in logged_in_selectors:
                try:
                    if await page.locator(selector).first.is_visible(timeout=2000):
                        logger.info("检测到登录态元素, 登录成功")
                        return True
                except Exception:
                    continue

            logger.error("登录状态检查失败, 请确认账号密码正确")
            return False

        except Exception as e:
            logger.error(f"登录过程异常: {e}")
            return False

    async def _do_publish(self, page, article: Article) -> bool:
        """在同花顺自媒体平台发布文章

        流程:
        1. 导航到写文章页面
        2. 填写标题
        3. 切换到 HTML/源码模式, 粘贴正文
        4. 设置标签、分类
        5. 点击发布
        6. 等待发布成功确认
        """
        try:
            formatter = get_formatter()
            formatted = formatter.format_for_tonghuashun(article.title, article.content)

            # --- 步骤1: 导航到写文章页面 ---
            await page.goto(self.get_publish_url(), wait_until="domcontentloaded", timeout=30000)
            await self._random_delay(1, 2)

            # 检查是否需要新建文章 (有些平台有"写文章"按钮)
            new_article_selectors = [
                'a:has-text("写文章")',
                'button:has-text("写文章")',
                'a:has-text("发布")',
                '.new-article-btn',
                '#writeBtn',
            ]
            for selector in new_article_selectors:
                try:
                    btn = page.locator(selector).first
                    if await btn.is_visible(timeout=2000):
                        await btn.click()
                        await self._random_delay(1, 2)
                        break
                except Exception:
                    continue

            # --- 步骤2: 填写标题 ---
            title_selectors = [
                'input[placeholder*="标题"]',
                'input[name="title"]',
                '#articleTitle',
                '.title-input input',
                '[class*="title"] input',
            ]
            title_filled = False
            for selector in title_selectors:
                try:
                    title_input = page.locator(selector).first
                    if await title_input.is_visible(timeout=3000):
                        await title_input.click()
                        await title_input.fill(formatted["title"])
                        title_filled = True
                        logger.info(f"已填写标题: {formatted['title']}")
                        break
                except Exception:
                    continue

            if not title_filled:
                logger.error("未找到标题输入框")
                return False

            await self._random_delay(0.5, 1)

            # --- 步骤3: 填写正文 ---
            # 优先尝试切换到 HTML 源码模式, 直接粘贴 HTML
            html_mode_selectors = [
                'button:has-text("HTML")',
                'button:has-text("源码")',
                'a:has-text("HTML")',
                '.html-mode-btn',
                '[class*="source-code"]',
            ]
            for selector in html_mode_selectors:
                try:
                    html_btn = page.locator(selector).first
                    if await html_btn.is_visible(timeout=2000):
                        await html_btn.click()
                        await self._random_delay(0.3, 0.5)
                        break
                except Exception:
                    continue

            # 正文编辑器 (富文本 / 源码输入区)
            content_selectors = [
                'textarea',
                '[contenteditable="true"]',
                '.editor-body',
                '#editor',
                '.ql-editor',
                '[class*="editor"]',
                '.rich-text-editor',
            ]
            content_filled = False
            for selector in content_selectors:
                try:
                    editor = page.locator(selector).first
                    if await editor.is_visible(timeout=3000):
                        await editor.click()
                        # 清空现有内容
                        await editor.fill("")
                        # 填入格式化后的内容
                        await editor.fill(formatted["content"])
                        content_filled = True
                        logger.info("已填写正文内容")
                        break
                except Exception:
                    continue

            if not content_filled:
                logger.error("未找到正文编辑器")
                return False

            await self._random_delay(1, 2)

            # --- 步骤4: 设置标签 (如有) ---
            if article.tags:
                tag_selectors = [
                    'input[placeholder*="标签"]',
                    'input[placeholder*="关键词"]',
                    '.tag-input input',
                    '#tagsInput',
                ]
                for selector in tag_selectors:
                    try:
                        tag_input = page.locator(selector).first
                        if await tag_input.is_visible(timeout=2000):
                            tags_text = ",".join(article.tags[:5])  # 最多5个标签
                            await tag_input.fill(tags_text)
                            logger.info(f"已填写标签: {tags_text}")
                            break
                    except Exception:
                        continue

            # --- 步骤5: 点击发布 ---
            await self._random_delay(1, 2)
            publish_selectors = [
                'button:has-text("发布")',
                'button:has-text("发 布")',
                'button:has-text("提交")',
                'a:has-text("发布")',
                '.publish-btn',
                '#publishBtn',
                '[class*="publish"]',
            ]
            published = False
            for selector in publish_selectors:
                try:
                    pub_btn = page.locator(selector).first
                    if await pub_btn.is_visible(timeout=3000):
                        await pub_btn.click()
                        published = True
                        logger.info("已点击发布按钮")
                        break
                except Exception:
                    continue

            if not published:
                logger.error("未找到发布按钮")
                return False

            # --- 步骤6: 等待发布结果 ---
            await self._random_delay(3, 5)

            # 检查是否有成功提示或页面跳转
            success_indicators = [
                'text=发布成功',
                'text=提交成功',
                'text=操作成功',
                '.success-msg',
                '.success-tip',
            ]
            for indicator in success_indicators:
                try:
                    if await page.locator(indicator).first.is_visible(timeout=5000):
                        logger.info("检测到发布成功提示")
                        return True
                except Exception:
                    continue

            # 如果页面 URL 变化为文章列表/管理页, 也视为成功
            if "write" not in page.url.lower() and "edit" not in page.url.lower():
                logger.info("页面已跳转, 假定发布成功")
                return True

            logger.warning("未检测到明确的发布成功信号, 假定发布成功")
            return True

        except Exception as e:
            logger.error(f"发布过程异常: {e}")
            return False

    # ==================== 辅助方法 ====================

    async def _random_delay(self, min_sec: float, max_sec: float):
        """随机延迟, 模拟人类操作节奏"""
        delay = random.uniform(min_sec, max_sec)
        await asyncio.sleep(delay)
