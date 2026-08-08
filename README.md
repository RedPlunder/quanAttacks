# 财经文章批量发布工具

将 `articals/` 目录下的 Markdown 格式财经文章，通过浏览器自动化批量发布到同花顺、东方财富、新浪财经等平台。

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt

# 安装 Playwright 浏览器
playwright install chromium
```

### 2. 配置凭证

```bash
# 复制配置文件模板
cp .env.example .env

# 编辑 .env 文件, 填入各平台的账号密码
```

### 3. 登录平台 (首次使用)

首次使用需要手动登录以保存 Cookie：

```bash
# 登录同花顺
python cli.py login --platform tonghuashun

# 或一次性登录所有已配置的平台
python cli.py login --all
```

浏览器会打开, 如遇到验证码请手动完成。登录成功后 Cookie 会保存到 `cookies/` 目录, 后续发布无需重复登录。

### 4. 开始发布

```bash
# 预览模式 - 查看将要发布的内容
python cli.py publish --all --dry-run

# 发布所有草稿到文章指定的平台
python cli.py publish --all

# 发布指定文章到同花顺
python cli.py publish --file "2026-08-07-example-article.md" --platform tonghuashun

# 发布所有草稿, 但只发到同花顺和东方财富
python cli.py publish --all --platforms tonghuashun,eastmoney
```

## 命令参考

### `list` - 列出文章

```bash
python cli.py list                    # 列出所有草稿
python cli.py list --status draft     # 列出草稿
python cli.py list --status published # 列出已发布
python cli.py list --status all       # 列出全部
```

### `publish` - 发布文章

| 参数 | 说明 |
|------|------|
| `--all` | 发布所有草稿文章 |
| `--file` / `-f` | 指定单篇文章文件 |
| `--platform` / `-p` | 指定单个目标平台 |
| `--platforms` | 指定多个平台 (逗号分隔) |
| `--dry-run` | 预览模式, 不实际发布 |

### `login` - 登录平台

```bash
python cli.py login --platform tonghuashun  # 登录指定平台
python cli.py login --all                   # 登录所有已配置平台
```

### `format` - 预览格式化效果

```bash
python cli.py format --file "article.md" --platform eastmoney
```

## 文章格式

文章使用 **Markdown + YAML Frontmatter** 格式, 存放在 `articals/` 目录:

```markdown
---
title: "文章标题"
date: 2026-08-07
author: 作者名
tags: [标签1, 标签2]
platforms: [tonghuashun, eastmoney, sina]
category: 新闻
status: draft
---

## 正文标题

正文内容...
```

### Frontmatter 字段说明

| 字段 | 必填 | 说明 |
|------|------|------|
| `title` | 是 | 文章标题 |
| `date` | 否 | 发布日期, 默认当天 |
| `author` | 否 | 作者, 默认"财经观察" |
| `tags` | 否 | 标签列表 |
| `platforms` | 否 | 目标平台列表, 不填则发布到所有已配置平台 |
| `category` | 否 | 分类: 新闻/公告/分析 |
| `status` | 否 | draft(草稿) / published(已发布) |
| `summary` | 否 | 自定义摘要, 不填则自动提取正文前200字 |

## 支持平台

| 平台 | 标识 | 说明 |
|------|------|------|
| 同花顺自媒体 | `tonghuashun` | mj.10jqka.com.cn |
| 东方财富号 | `eastmoney` | mp.eastmoney.com |
| 新浪财经号 | `sina` | mp.finance.sina.com.cn |

## 项目结构

```
quanAttacks/
├── articals/                      # 文章存放目录
│   └── 2026-08-07-example-article.md
├── publisher/                     # 发布工具核心模块
│   ├── __init__.py
│   ├── config.py                  # 配置管理
│   ├── article_reader.py          # 文章读取解析
│   ├── formatter.py               # Markdown → HTML 转换
│   ├── platform_base.py           # 平台适配器基类
│   ├── platforms/                 # 各平台具体实现
│   │   ├── tonghuashun.py         # 同花顺
│   │   ├── eastmoney.py           # 东方财富
│   │   └── sina.py                # 新浪财经
│   └── publisher.py               # 发布引擎
├── cookies/                       # Cookie 存储 (自动创建)
├── cli.py                         # 命令行入口
├── .env.example                   # 配置文件模板
├── .env                           # 实际配置 (需自行创建)
├── requirements.txt               # Python 依赖
└── README.md
```

## 重要注意事项

1. **账号注册**：使用前需要在各平台注册自媒体/创作者账号
2. **验证码处理**：登录时如遇到滑块/图形验证码, 程序会暂停等待手动处理 (60秒超时)
3. **操作间隔**：程序内置随机延迟来模拟人类操作, 避免触发反爬机制
4. **Cookie 有效期**：各平台 Cookie 有有效期, 如果发布时提示登录过期, 需要重新执行 `login` 命令
5. **页面结构变化**：平台可能会更新页面布局, 导致选择器失效。如遇此问题, 需要更新对应平台适配器中的 CSS 选择器
6. **法律合规**：请自行确认使用自动化工具发布内容是否符合平台服务条款
7. **仅供学习**：本工具仅供学习研究使用, 发布的内容应遵守相关法律法规
