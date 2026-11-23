"""主入口：从 R2 下载当天盘中分析 txt 与 B 站 Cookie，发布到 B 站专栏。

用法：
    python -u src/main.py                    # 下载当天盘中分析并发布
    python -u src/main.py --file-key <key>   # 指定 R2 key 发布
"""
import argparse
import os
import sys
from pathlib import Path

import config


def main():
    parser = argparse.ArgumentParser(description="盘中分析 → B站专栏发布")
    parser.add_argument("--file-key", default="", help="指定 R2 上的 txt key（留空则取当天）")
    parser.add_argument("--work-dir", default=str(Path(config.WORKSPACE_ROOT) / "bili_work"), help="工作目录")
    parser.add_argument("--headed", action="store_true", help="使用有头浏览器（调试用）")
    args = parser.parse_args()

    # stdout 实时刷新，避免被强杀时丢失日志
    os.environ.setdefault("PYTHONUNBUFFERED", "1")

    import r2_client

    work_dir = Path(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    # 交易日判断：非交易日（工作日节假日）源项目不生成产物，跳过避免空等后失败。
    # 指定 --file-key（手动验证指定产物）或 FORCE_RUN 时跳过该判断。
    force_run = os.environ.get("FORCE_RUN", "").strip().lower() in ("1", "true", "yes", "on")
    if not args.file_key and not force_run:
        import trading_day
        if not trading_day.is_trading_day():
            print("🗓️ 今天非交易日（东方财富财经早餐不存在），跳过发布。")
            sys.exit(0)

    try:
        # 1. 下载当天盘中分析 txt
        #    默认等待「今天」的产物：若尚未上传 R2，则每分钟检测一次，
        #    最多等待 WAIT_TIMEOUT（默认 90 分钟），超时终止。
        if args.file_key:
            article_key = args.file_key
            article_path = work_dir / "article.txt"
            r2_client.download_file(article_key, str(article_path))
        else:
            article_path = work_dir / "article.txt"
            article_key = r2_client.wait_for_file(str(article_path))
        print(f"  📄 产物文件: {article_key}")

        # 2. 下载 B 站 Cookie
        print("🍪 下载 B 站 Cookie...")
        cookies_path = work_dir / "cookies.json"
        r2_client.download_file(config.BILI_COOKIES_KEY, str(cookies_path))

        # 3. 调用专栏投稿器
        print("\n🚀 开始发布到 B 站专栏...")
        # 动态导入，避免在未安装 playwright 时启动即报错
        from bilibili_article_uploader import main as upload_main

        upload_argv = [
            "--work-dir", str(work_dir),
            "--panq-file", str(article_path),
            "--cookies-path", str(cookies_path),
        ]
        if args.headed:
            upload_argv.append("--headed")

        upload_main(upload_argv)

    except Exception as e:
        print(f"\n❌ 发布流程失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
