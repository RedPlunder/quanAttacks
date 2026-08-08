"""
新浪财经号平台适配器

新浪财经号 (mp.finance.sina.com.cn) 是新浪旗下的财经自媒体平台。
侧重专业的财经资讯和深度分析内容。

登录方式: 新浪微博账号 / 手机号 + 密码
编辑器: 富文本编辑器, 支持 HTML

注意:
- 新浪使用统一的微博通行证登录
- 登录成功后需要选择进入"财经号"而非微博
- CSS 选择器需要根据实际页面结构确认
"""

import asyncio
import random
import logging

from ..platform_base import BasePlatform
from ..article_reader import Article
from ..formatter import get_formatter

logger = logging.getLogger(__name__)


class SinaPlatform(BasePlatform):
    """新浪财经号平台"""

    def get_platform_name(self) -> str:
        return "sina"

    def get_platform_label(self) -> str:
        return "新浪财经号"

    def get_login_url(self) -> str:
        # 新浪通行证 (微博登录)
        return "https://weibo.com/login.php"

    def get_publish_url(self) -> str:
        # 新浪财经号内容管理后台
        return "https://mp.finance.sina.com.cn/write"

    async def _do_login(self, page) -> bool:
        """执行新浪财经号登录

        流程:
        1. 导航到微博登录页
        2. 选择账号密码登录
        3. 填写用户名和密码
        4. 点击登录
        5. 登录成功后跳转到财经号管理后台

        注意: 新浪使用微博统一登录, 登录后需确认已关联财经号。
        """
        try:
            # --- 步骤1: 导航到微博登录页 ---
            await page.goto(self.get_login_url(), wait_until="domcontentloaded", timeout=30000)
            await self._random_delay(1.5, 2.5)

            # --- 步骤2: 切换为密码登录 ---
            # 微博默认显示扫码登录
            pwd_login_selectors = [
                'a:has-text("密码登录")',
                'span:has-text("密码登录")',
                'a:has-text("账号密码")',
                '.password-login-tab',
                'a[node-type="normalLoginTab"]',
            ]
            for selector in pwd_login_selectors:
                try:
                    tab = page.locator(selector).first
                    if await tab.is_visible(timeout=2000):
                        await tab.click()
                        await self._random_delay(0.5, 1)
                        logger.info("切换到密码登录")
                        break
                except Exception:
                    continue

            # --- 步骤3: 填写用户名 ---
            username_selectors = [
                'input[name="username"]',
                'input[placeholder*="手机"]',
                'input[placeholder*="邮箱"]',
                'input[placeholder*="账号"]',
                '#loginName',
                'input[node-type="username"]',
            ]
            username_filled = False
            for selector in username_selectors:
                try:
                    inp = page.locator(selector).first
                    if await inp.is_visible(timeout=2000):
                        await inp.fill(self.credential.username)
                        username_filled = True
                        logger.info("已填写用户名")
                        break
                except Exception:
                    continue

            if not username_filled:
                logger.error("未找到用户名输入框")
                return False

            # --- 步骤4: 填写密码 ---
            pwd_selectors = [
                'input[name="password"]',
                'input[type="password"]',
                'input[placeholder*="密码"]',
                '#loginPassword',
                'input[node-type="password"]',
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
            captcha_selectors = [
                '.geetest_wrap',         # 极验验证码
                '.geetest_panel',
                '.captcha',
                '[class*="verify"]',
                'img[src*="captcha"]',
            ]
            for selector in captcha_selectors:
                try:
                    el = page.locator(selector).first
                    if await el.is_visible(timeout=1000):
                        logger.warning(
                            "检测到验证码! 请在浏览器中手动完成验证, "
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

            # --- 步骤6: 点击登录 ---
            submit_selectors = [
                'a:has-text("登录")',
                'button:has-text("登录")',
                '.login-btn',
                'a[node-type="submitBtn"]',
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
                logger.error("未找到登录按钮")
                return False

            # --- 步骤7: 等待登录完成 ---
            await self._random_delay(3, 5)

            try:
                await page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                pass

            current_url = page.url.lower()
            if "login" not in current_url and "passport" not in current_url:
                logger.info("登录成功")
                return True

            # 检查错误提示
            error_selectors = [
                '.error_text',
                '.login_error',
                '.W_input_error',
            ]
            for selector in error_selectors:
                try:
                    if await page.locator(selector).first.is_visible(timeout=1000):
                        error_text = await page.locator(selector).first.text_content()
                        logger.error(f"登录失败: {error_text}")
                        return False
                except Exception:
                    continue

            logger.info("登录成功")
            return True

        except Exception as e:
            logger.error(f"登录过程异常: {e}")
            return False

    async def _do_publish(self, page, article: Article) -> bool:
        """在新浪财经号发布文章

        流程:
        1. 确认已进入财经号管理后台
        2. 点击"写文章"
        3. 填写标题 (新浪风格: "主体: 核心事实")
        4. 粘贴正文 (HTML)
        5. 设置分类、标签
        6. 发布或存草稿
        """
        try:
            formatter = get_formatter()
            formatted = formatter.format_for_sina(article.title, article.content)

            # --- 步骤1: 导航到财经号后台 ---
            await page.goto(self.get_publish_url(), wait_until="domcontentloaded", timeout=30000)
            await self._random_delay(1.5, 3)

            # 检查是否需要从微博切换到财经号
            # (如果仍停留在微博页面)
            if "finance.sina.com.cn" not in page.url and "mp.finance" not in page.url:
                logger.info("当前未在财经号后台, 尝试导航...")
                await page.goto("https://mp.finance.sina.com.cn/", wait_until="domcontentloaded")
                await self._random_delay(1, 2)

            # --- 步骤2: 查找"写文章"入口 ---
            write_selectors = [
                'a:has-text("写文章")',
                'a:has-text("发布文章")',
                'a:has-text("新建文章")',
                'button:has-text("写文章")',
                '.write-btn',
                '.new-article',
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
                '#articleTitle',
                '.title-input input',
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
            # 新浪财经号编辑器
            content_selectors = [
                '[contenteditable="true"]',
                '.editor-body',
                '#editor',
                '.article-editor',
                '.ql-editor',
                '[class*="editor"] [contenteditable]',
            ]
            content_filled = False
            for selector in content_selectors:
                try:
                    editor = page.locator(selector).first
                    if await editor.is_visible(timeout=3000):
                        # 尝试通过 JS 设置 HTML 内容
                        try:
                            await editor.evaluate(
                                f"""el => {{
                                    el.innerHTML = `{formatted['content']}`;
                                    el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                }}"""
                            )
                        except Exception:
                            # 降级: 粘贴纯文本
                            await editor.click()
                            await editor.fill(formatted["content"])
                        content_filled = True
                        logger.info("已填写正文内容")
                        break
                except Exception:
                    continue

            if not content_filled:
                # 尝试 textarea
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
                '.success-msg',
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

    async def _random_delay(self, min_sec: float, max_sec: float):
        delay = random.uniform(min_sec, max_sec)
        await asyncio.sleep(delay)
