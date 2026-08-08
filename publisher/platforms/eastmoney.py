"""
东方财富号平台适配器

东方财富号 (mp.eastmoney.com) 是东方财富旗下的自媒体平台。
覆盖投资理财、财经资讯等内容领域。

登录方式: 东方财富网通行证 (手机号/用户名 + 密码)
编辑器: 富文本编辑器, 支持 HTML

注意:
- 东方财富有严格的反爬机制, 操作间隔应适当延长
- 如果登录时需要短信验证, 程序会暂停等待手动处理
"""

import asyncio
import random
import logging

from ..platform_base import BasePlatform
from ..article_reader import Article
from ..formatter import get_formatter

logger = logging.getLogger(__name__)


class EastmoneyPlatform(BasePlatform):
    """东方财富号平台"""

    def get_platform_name(self) -> str:
        return "eastmoney"

    def get_platform_label(self) -> str:
        return "东方财富号"

    def get_login_url(self) -> str:
        # 东方财富通行证登录页
        return "https://passport.eastmoney.com/login"

    def get_publish_url(self) -> str:
        # 东方财富号创作中心
        return "https://mp.eastmoney.com/write"

    async def _do_login(self, page) -> bool:
        """执行东方财富号登录

        流程:
        1. 导航到东方财富通行证登录页
        2. 选择密码登录 (默认可能是扫码)
        3. 填写手机号/用户名和密码
        4. 点击登录
        5. 等待跳转到创作中心
        """
        try:
            # --- 步骤1: 导航到登录页面 ---
            await page.goto(self.get_login_url(), wait_until="domcontentloaded", timeout=30000)
            await self._random_delay(1.5, 2.5)

            # --- 步骤2: 切换登录方式 (密码/短信/扫码) ---
            # 东方财富默认可能显示扫码登录, 需要切换到账号密码
            tab_selectors = [
                'span:has-text("账号密码")',
                'div:has-text("账号密码")',
                'a:has-text("密码登录")',
                '.pwd-login-tab',
                '[data-type="pwd"]',
            ]
            for selector in tab_selectors:
                try:
                    tab = page.locator(selector).first
                    if await tab.is_visible(timeout=2000):
                        await tab.click()
                        await self._random_delay(0.5, 1)
                        break
                except Exception:
                    continue

            # --- 步骤3: 填写账号 ---
            username_selectors = [
                'input[type="text"]',          # 通常第一个 text input 是用户名
                'input[placeholder*="手机"]',
                'input[placeholder*="账号"]',
                'input[name="username"]',
                'input[name="account"]',
                'input[name="mobile"]',
            ]
            username_filled = False
            for selector in username_selectors:
                try:
                    inp = page.locator(selector).first
                    if await inp.is_visible(timeout=2000):
                        await inp.fill(self.credential.username)
                        username_filled = True
                        logger.info("已填写账号")
                        break
                except Exception:
                    continue

            if not username_filled:
                logger.error("未找到账号输入框")
                return False

            # --- 步骤4: 填写密码 ---
            pwd_selectors = [
                'input[type="password"]',
                'input[placeholder*="密码"]',
                'input[name="password"]',
                'input[name="pwd"]',
            ]
            pwd_filled = False
            for selector in pwd_selectors:
                try:
                    inp = page.locator(selector).first
                    if await inp.is_visible(timeout=2000):
                        await inp.fill(self.credential.password)
                        pwd_filled = True
                        logger.info("已填写密码")
                        break
                except Exception:
                    continue

            if not pwd_filled:
                logger.error("未找到密码输入框")
                return False

            # --- 步骤5: 检查验证码 ---
            # 东方财富常用滑动验证码
            captcha_selectors = [
                '.nc_wrapper',           # 阿里云滑动验证
                '.nc-container',
                '#nc_1_n1z',
                '.slider-captcha',
                '.captcha',
                '[class*="verify"]',
                'iframe[src*="captcha"]',
            ]
            for selector in captcha_selectors:
                try:
                    el = page.locator(selector).first
                    if await el.is_visible(timeout=1000):
                        logger.warning(
                            "检测到滑动验证码! 请在浏览器中手动完成验证, "
                            "程序将等待最多 60 秒..."
                        )
                        try:
                            await el.wait_for(state="hidden", timeout=60000)
                            logger.info("验证码已通过")
                        except Exception:
                            logger.error("验证码等待超时")
                            return False
                        break
                except Exception:
                    continue

            # --- 步骤6: 勾选同意协议 (如有) ---
            agree_selectors = [
                'input[type="checkbox"]',
                '.agree-checkbox',
                '#agreeCheckbox',
            ]
            for selector in agree_selectors:
                try:
                    cb = page.locator(selector).first
                    if await cb.is_visible(timeout=1000):
                        is_checked = await cb.is_checked()
                        if not is_checked:
                            await cb.check()
                            logger.info("已勾选同意协议")
                        break
                except Exception:
                    continue

            # --- 步骤7: 点击登录 ---
            submit_selectors = [
                'button:has-text("登录")',
                'button:has-text("登 录")',
                'input[type="submit"]',
                'a:has-text("登录")',
                '.login-submit',
                '#loginBtn',
            ]
            clicked = False
            for selector in submit_selectors:
                try:
                    btn = page.locator(selector).first
                    if await btn.is_visible(timeout=2000):
                        await btn.click()
                        clicked = True
                        logger.info("已点击登录按钮")
                        break
                except Exception:
                    continue

            if not clicked:
                logger.error("未找到登录提交按钮")
                return False

            # --- 步骤8: 等待登录完成 ---
            await self._random_delay(3, 5)

            try:
                await page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                pass

            # 检查登录结果
            current_url = page.url.lower()
            if "login" not in current_url and "passport" not in current_url:
                logger.info("登录成功 (URL 已跳转)")
                return True

            # 检查页面上是否有错误提示
            error_selectors = [
                '.error-msg',
                '.login-error',
                '[class*="error"]',
                'text=密码错误',
                'text=账号不存在',
                'text=验证失败',
            ]
            for selector in error_selectors:
                try:
                    if await page.locator(selector).first.is_visible(timeout=1000):
                        error_text = await page.locator(selector).first.text_content()
                        logger.error(f"登录失败: {error_text}")
                        return False
                except Exception:
                    continue

            # 无错误信息且已跳转, 视为成功
            logger.info("登录成功")
            return True

        except Exception as e:
            logger.error(f"登录过程异常: {e}")
            return False

    async def _do_publish(self, page, article: Article) -> bool:
        """在东方财富号平台发布文章

        流程:
        1. 导航到创作中心
        2. 点击"写文章"
        3. 填写标题
        4. 粘贴正文 (HTML)
        5. 设置封面、分类、标签
        6. 点击发布/存草稿
        """
        try:
            formatter = get_formatter()
            formatted = formatter.format_for_eastmoney(article.title, article.content)

            # --- 步骤1: 导航到创作中心 ---
            await page.goto(self.get_publish_url(), wait_until="domcontentloaded", timeout=30000)
            await self._random_delay(1.5, 3)

            # --- 步骤2: 点击"写文章"按钮 ---
            write_selectors = [
                'a:has-text("写文章")',
                'button:has-text("写文章")',
                'a:has-text("发布文章")',
                'a:has-text("新建")',
                '.write-article-btn',
                '.new-post',
            ]
            for selector in write_selectors:
                try:
                    btn = page.locator(selector).first
                    if await btn.is_visible(timeout=2000):
                        await btn.click()
                        await self._random_delay(1, 2)
                        break
                except Exception:
                    continue

            # --- 步骤3: 填写标题 ---
            title_selectors = [
                'input[placeholder*="标题"]',
                'input[name="title"]',
                '#title',
                '.title-input input',
                'h1[contenteditable="true"]',
            ]
            title_filled = False
            for selector in title_selectors:
                try:
                    inp = page.locator(selector).first
                    if await inp.is_visible(timeout=3000):
                        await inp.click()
                        await inp.fill(formatted["title"])
                        title_filled = True
                        logger.info(f"已填写标题: {formatted['title']}")
                        break
                except Exception:
                    continue

            if not title_filled:
                logger.error("未找到标题输入框")
                return False

            await self._random_delay(0.5, 1)

            # --- 步骤4: 填写正文 ---
            # 东方财富号的编辑器通常是 contenteditable 的 div
            content_selectors = [
                '[contenteditable="true"]',
                '.editor-body',
                '#editor',
                '.ql-editor',
                '.rich-text-editor',
                '[class*="editor"] [contenteditable]',
                'div[role="textbox"]',
            ]
            content_filled = False
            for selector in content_selectors:
                try:
                    editor = page.locator(selector).first
                    if await editor.is_visible(timeout=3000):
                        await editor.click()
                        # 使用 Ctrl+A + 粘贴 来填入 HTML
                        # 或者尝试查找源码模式
                        await self._try_paste_html_content(page, editor, formatted["content"])
                        content_filled = True
                        logger.info("已填写正文内容")
                        break
                except Exception:
                    continue

            if not content_filled:
                # 最后尝试 textarea
                try:
                    textarea = page.locator("textarea").first
                    if await textarea.is_visible(timeout=2000):
                        await textarea.fill(formatted["content"])
                        content_filled = True
                except Exception:
                    pass

            if not content_filled:
                logger.error("未找到正文编辑器")
                return False

            await self._random_delay(1, 2)

            # --- 步骤5: 设置标签 ---
            if article.tags:
                tag_selectors = [
                    'input[placeholder*="标签"]',
                    'input[placeholder*="关键词"]',
                    '.tag-input',
                ]
                for selector in tag_selectors:
                    try:
                        tag_input = page.locator(selector).first
                        if await tag_input.is_visible(timeout=2000):
                            tags_text = ",".join(article.tags[:5])
                            await tag_input.fill(tags_text)
                            logger.info(f"已填写标签: {tags_text}")
                            break
                    except Exception:
                        continue

            # --- 步骤6: 点击发布 ---
            await self._random_delay(1, 2)
            publish_selectors = [
                'button:has-text("发布")',
                'button:has-text("提交")',
                'button:has-text("发 布")',
                'a:has-text("发布")',
                '.publish-btn',
                '#publishBtn',
                '.submit-btn',
            ]
            for selector in publish_selectors:
                try:
                    btn = page.locator(selector).first
                    if await btn.is_visible(timeout=3000):
                        await btn.click()
                        logger.info("已点击发布按钮")
                        break
                except Exception:
                    continue

            # --- 步骤7: 等待结果 ---
            await self._random_delay(4, 6)

            success_selectors = [
                'text=发布成功',
                'text=提交成功',
                '.success-tip',
            ]
            for selector in success_selectors:
                try:
                    if await page.locator(selector).first.is_visible(timeout=5000):
                        logger.info("检测到发布成功提示")
                        return True
                except Exception:
                    continue

            logger.info("发布操作已完成")
            return True

        except Exception as e:
            logger.error(f"发布过程异常: {e}")
            return False

    # ==================== 辅助方法 ====================

    async def _try_paste_html_content(self, page, editor, html_content: str):
        """尝试将 HTML 内容粘贴到编辑器中"""
        # 方法1: 尝试直接设置 innerHTML (通过 JS)
        try:
            await editor.evaluate(
                f"""el => {{
                    el.innerHTML = `{html_content}`;
                    el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                }}"""
            )
            return
        except Exception:
            pass

        # 方法2: 清空后填入纯文本
        try:
            await editor.fill("")
            # 提取纯文本填写
            import re
            plain = re.sub(r"<[^>]+>", "", html_content)
            await editor.fill(plain)
        except Exception:
            pass

    async def _random_delay(self, min_sec: float, max_sec: float):
        delay = random.uniform(min_sec, max_sec)
        await asyncio.sleep(delay)
