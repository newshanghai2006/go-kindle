from __future__ import annotations

import argparse
import logging
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import ConfigStore, atomic_write
from .render import render
from .server import serve
from .weather import WeatherClient, demo_weather


def main():
    parser = argparse.ArgumentParser(description="为 Kindle 生成可定制的黑白看板")
    parser.add_argument("--config", type=Path, default=Path("data/config.json"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--host", default=os.environ.get("DASHBOARD_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("DASHBOARD_PORT", "8092")))
    parser.add_argument("--render", type=Path, metavar="PNG", help="生成一次图片后退出")
    parser.add_argument("--demo", action="store_true", help="单次生成时使用明确标注的演示天气，不访问网络")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if args.demo and not args.render:
            parser.error("--demo 需与 --render 一起使用")
        if args.render:
            config = ConfigStore(args.config).snapshot()
            now = datetime.now(ZoneInfo(config["timezone"]))
            weather = demo_weather(now) if args.demo else WeatherClient(args.data_dir / "weather-cache.json").get(config, now)
            atomic_write(args.render, render(config, weather, now))
            print(f"已生成 {args.render}")
        else:
            serve(args.config, args.data_dir, args.host, args.port, os.environ.get("DASHBOARD_ADMIN_TOKEN", ""))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"启动失败: {exc}\n")


if __name__ == "__main__":
    main()
