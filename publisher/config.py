"""
配置管理模块

从 .env 文件和系统环境变量加载配置。
支持每个平台独立的凭证配置和全局发布设置。
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

# 尝试加载 dotenv, 如果未安装则跳过
try:
    from dotenv import load_dotenv
    # 查找项目根目录的 .env 文件
    _project_root = Path(__file__).resolve().parent.parent
    _env_file = _project_root / ".env"
    if _env_file.exists():
        load_dotenv(_env_file)
except ImportError:
    pass


@dataclass
class PlatformCredentials:
    """单个平台的登录凭证"""
    username: str = ""
    password: str = ""
    cookie_path: str = ""

    @property
    def is_configured(self) -> bool:
        """检查是否已配置凭证"""
        return bool(self.username and self.password)


@dataclass
class BrowserConfig:
    """浏览器配置"""
    browser_type: str = "chromium"  # chromium / firefox / webkit
    headless: bool = False
    slow_mo: int = 100  # 操作间隔(ms)


@dataclass
class PublishConfig:
    """发布设置"""
    interval: int = 30      # 多篇发布间隔(秒)
    max_retries: int = 3    # 单篇最大重试次数


@dataclass
class Config:
    """全局配置"""
    browser: BrowserConfig = field(default_factory=BrowserConfig)
    tonghuashun: PlatformCredentials = field(default_factory=PlatformCredentials)
    eastmoney: PlatformCredentials = field(default_factory=PlatformCredentials)
    sina: PlatformCredentials = field(default_factory=PlatformCredentials)
    publish: PublishConfig = field(default_factory=PublishConfig)
    articles_dir: str = ""
    cookies_dir: str = ""

    def get_platform_credentials(self, platform: str) -> Optional[PlatformCredentials]:
        """根据平台名称获取凭证"""
        mapping = {
            "tonghuashun": self.tonghuashun,
            "eastmoney": self.eastmoney,
            "sina": self.sina,
        }
        return mapping.get(platform)


def _env(key: str, default: str = "") -> str:
    """获取环境变量, 去除首尾空白"""
    return os.environ.get(key, default).strip()


def load_config() -> Config:
    """
    从环境变量加载配置

    Returns:
        Config 实例
    """
    config = Config()

    # --- 浏览器设置 ---
    config.browser = BrowserConfig(
        browser_type=_env("BROWSER_TYPE", "chromium"),
        headless=_env("HEADLESS", "false").lower() == "true",
        slow_mo=int(_env("SLOW_MO", "100")),
    )

    # --- 同花顺 ---
    config.tonghuashun = PlatformCredentials(
        username=_env("TONGHUASHUN_USERNAME"),
        password=_env("TONGHUASHUN_PASSWORD"),
        cookie_path=_env("TONGHUASHUN_COOKIE_PATH", "./cookies/tonghuashun.json"),
    )

    # --- 东方财富 ---
    config.eastmoney = PlatformCredentials(
        username=_env("EASTMONEY_USERNAME"),
        password=_env("EASTMONEY_PASSWORD"),
        cookie_path=_env("EASTMONEY_COOKIE_PATH", "./cookies/eastmoney.json"),
    )

    # --- 新浪财经 ---
    config.sina = PlatformCredentials(
        username=_env("SINA_USERNAME"),
        password=_env("SINA_PASSWORD"),
        cookie_path=_env("SINA_COOKIE_PATH", "./cookies/sina.json"),
    )

    # --- 发布设置 ---
    config.publish = PublishConfig(
        interval=int(_env("PUBLISH_INTERVAL", "30")),
        max_retries=int(_env("MAX_RETRIES", "3")),
    )

    # --- 路径设置 ---
    project_root = Path(__file__).resolve().parent.parent
    config.articles_dir = str(project_root / "articals")
    config.cookies_dir = str(project_root / "cookies")

    # 确保 cookies 目录存在
    Path(config.cookies_dir).mkdir(parents=True, exist_ok=True)

    return config
