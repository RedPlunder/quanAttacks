#!/usr/bin/env python3
"""
财经文章批量发布工具 - 命令行入口

用法示例:
    # 列出所有待发布文章
    python cli.py list

    # 列出所有草稿
    python cli.py list --status draft

    # 预览模式 - 查看将要发布的内容
    python cli.py publish --all --dry-run

    # 发布所有草稿到所有配置的平台
    python cli.py publish --all

    # 发布指定文章到同花顺
    python cli.py publish --file "2026-08-07-article.md" --platform tonghuashun

    # 只发布到同花顺和东方财富
    python cli.py publish --all --platforms tonghuashun,eastmoney

    # 登录到指定平台 (首次使用, 保存 Cookie)
    python cli.py login --platform tonghuashun
"""

import asyncio
import logging
import sys
from pathlib import Path

import click

# 将项目根目录添加到 Python 路径
_project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(_project_root))

from publisher.config import load_config
from publisher.article_reader import ArticleReader
from publisher.publisher import Publisher, PLATFORM_REGISTRY
from publisher.formatter import get_formatter


# ==================== 日志配置 ====================

def setup_logging(verbose: bool = False):
    """配置日志输出"""
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(message)s"
    datefmt = "%H:%M:%S"
    logging.basicConfig(level=level, format=fmt, datefmt=datefmt)


# ==================== CLI 入口 ====================

@click.group()
@click.option("--verbose", "-v", is_flag=True, help="显示详细日志")
@click.pass_context
def cli(ctx, verbose):
    """财经文章批量发布工具

    将 articals/ 目录下的 Markdown 文章批量发布到同花顺、东方财富、新浪财经等平台。
    """
    setup_logging(verbose)
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose


# ==================== list 命令 ====================

@cli.command("list")
@click.option("--status", "-s", default="draft", help="过滤状态: draft / published / all")
def list_articles(status):
    """列出文章"""
    config = load_config()
    reader = ArticleReader(config.articles_dir)

    if status == "all":
        articles = reader.scan()
    elif status == "draft":
        articles = reader.list_drafts()
    elif status == "published":
        articles = reader.list_published()
    else:
        click.echo(f"不支持的状态: {status}, 请使用 draft / published / all")
        return

    if not articles:
        click.echo(f"没有找到状态为 '{status}' 的文章")
        return

    click.echo(f"\n共 {len(articles)} 篇文章 (status={status}):\n")
    click.echo("-" * 80)

    for i, a in enumerate(articles, 1):
        platforms_str = ", ".join(a.target_platforms) if a.target_platforms else "(全部平台)"
        click.echo(f"  [{i}] {a.title}")
        click.echo(f"      文件: {a.filename}")
        click.echo(f"      日期: {a.date} | 分类: {a.category} | 平台: {platforms_str}")
        click.echo(f"      标签: {', '.join(a.tags) if a.tags else '(无)'}")
        click.echo(f"      摘要: {a.summary[:80]}...")
        click.echo()

    click.echo("-" * 80)


# ==================== publish 命令 ====================

@cli.command("publish")
@click.option("--all", "publish_all", is_flag=True, help="发布所有草稿文章")
@click.option("--file", "-f", default=None, help="指定要发布的文章文件")
@click.option("--platform", "-p", default=None, help="指定单个目标平台 (tonghuashun/eastmoney/sina)")
@click.option("--platforms", default=None, help="指定多个平台, 逗号分隔 (e.g. tonghuashun,eastmoney)")
@click.option("--dry-run", is_flag=True, help="预览模式, 不实际发布")
def publish(publish_all, file, platform, platforms, dry_run):
    """发布文章到财经平台"""
    config = load_config()
    reader = ArticleReader(config.articles_dir)

    # --- 确定要发布的文章 ---
    articles = []
    if file:
        article = reader.get_article(file)
        if article is None:
            click.echo(f"文件不存在: {file}")
            return
        articles = [article]
    elif publish_all:
        articles = reader.list_drafts()
        if not articles:
            click.echo("没有待发布的草稿文章")
            return
    else:
        click.echo("请指定 --all (发布所有草稿) 或 --file (指定文件)")
        return

    # --- 确定目标平台 ---
    target_platforms = None  # None = 使用文章自身的 platforms 字段
    if platform:
        target_platforms = [platform.strip().lower()]
    elif platforms:
        target_platforms = [p.strip().lower() for p in platforms.split(",") if p.strip()]

    # 验证平台名称
    if target_platforms:
        for p in target_platforms:
            if p not in PLATFORM_REGISTRY:
                click.echo(f"不支持的平台: {p}, 支持: {list(PLATFORM_REGISTRY.keys())}")
                return

    # --- 显示发布计划 ---
    click.echo("\n" + "=" * 60)
    click.echo("  发布计划")
    click.echo("=" * 60)
    if dry_run:
        click.echo("  *** DRY RUN 模式 - 不会实际发布 ***")
    click.echo(f"  文章数量: {len(articles)}")
    for a in articles:
        pts = target_platforms or a.target_platforms or list(PLATFORM_REGISTRY.keys())
        click.echo(f"    - {a.title}  →  {', '.join(pts)}")
    if target_platforms:
        click.echo(f"  目标平台: {', '.join(target_platforms)}")
    else:
        click.echo(f"  目标平台: 使用文章自身指定的平台")
    click.echo("=" * 60)

    if not dry_run:
        click.echo("\n确认发布? [y/N] ", nl=False)
        confirm = input().strip().lower()
        if confirm != "y":
            click.echo("已取消")
            return

    # --- 执行发布 ---
    publisher = Publisher(config)
    report = asyncio.run(
        publisher.run(
            articles=articles,
            platforms=target_platforms,
            dry_run=dry_run,
        )
    )

    # --- 输出报告 ---
    click.echo()
    click.echo(report.summary())


# ==================== login 命令 ====================

@cli.command("login")
@click.option("--platform", "-p", required=True, help="平台名称 (tonghuashun/eastmoney/sina)")
@click.option("--all", "login_all", is_flag=True, help="登录所有已配置的平台")
def login(platform, login_all):
    """登录到指定平台并保存 Cookie

    首次使用时需要先执行登录, 成功后 Cookie 会被保存,
    后续发布操作将自动使用已保存的 Cookie。
    """
    config = load_config()

    if login_all:
        target_platforms = [
            name for name in PLATFORM_REGISTRY
            if config.get_platform_credentials(name).is_configured
        ]
        if not target_platforms:
            click.echo("没有配置任何平台凭证, 请先编辑 .env 文件")
            return
    else:
        platform = platform.strip().lower()
        if platform not in PLATFORM_REGISTRY:
            click.echo(f"不支持的平台: {platform}, 支持: {list(PLATFORM_REGISTRY.keys())}")
            return
        target_platforms = [platform]

    click.echo(f"正在登录: {', '.join(target_platforms)}")
    click.echo("浏览器将打开, 如遇到验证码请手动处理...")

    publisher = Publisher(config)
    results = asyncio.run(publisher.login_only(target_platforms))

    click.echo("\n登录结果:")
    for name, success in results.items():
        status = "✓ 成功" if success else "✗ 失败"
        click.echo(f"  {name}: {status}")


# ==================== format 命令 ====================

@cli.command("format")
@click.option("--file", "-f", required=True, help="文章文件路径")
@click.option("--platform", "-p", default="tonghuashun", help="目标平台 (查看该平台的格式化效果)")
def format_article(file, platform):
    """预览文章在各平台的格式化效果"""
    config = load_config()
    reader = ArticleReader(config.articles_dir)
    article = reader.get_article(file)

    if article is None:
        click.echo(f"文件不存在: {file}")
        return

    formatter = get_formatter()
    formatted = formatter.format_for_platform(platform, article.title, article.content)

    if formatted is None:
        click.echo(f"不支持的平台: {platform}")
        return

    click.echo(f"\n{'='*60}")
    click.echo(f"  平台: {platform}")
    click.echo(f"  标题: {formatted['title']}")
    click.echo(f"  格式: {formatted['content_type']}")
    click.echo(f"{'='*60}")
    click.echo("\n--- 正文预览 (前500字) ---\n")
    click.echo(formatted['content'][:500])
    click.echo("\n...")


# ==================== 主入口 ====================

if __name__ == "__main__":
    cli()
