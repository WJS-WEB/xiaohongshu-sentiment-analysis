#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查爬虫运行状态
"""

import os
import glob
from datetime import datetime

def check_status():
    print("=" * 60)
    print("小红书爬虫运行状态检查")
    print("=" * 60)

    # 检查CSV文件
    csv_files = glob.glob("xhs_comments_*.csv")

    if csv_files:
        print(f"\n找到 {len(csv_files)} 个CSV文件:")
        for f in sorted(csv_files, reverse=True):
            size = os.path.getsize(f)
            mtime = datetime.fromtimestamp(os.path.getmtime(f))
            print(f"  - {f}")
            print(f"    大小: {size} 字节")
            print(f"    修改时间: {mtime.strftime('%Y-%m-%d %H:%M:%S')}")

            # 读取行数
            try:
                with open(f, 'r', encoding='utf-8-sig') as file:
                    lines = len(file.readlines())
                    print(f"    评论数: {lines - 1} 条 (不含表头)")
            except:
                pass
            print()
    else:
        print("\n暂无CSV文件生成")
        print("可能原因:")
        print("- 程序还在启动浏览器")
        print("- 正在下载ChromeDriver")
        print("- 等待手动登录")
        print("- 正在爬取数据中")

    print("=" * 60)
    print("提示: 如果浏览器已打开，请检查是否需要手动登录")
    print("=" * 60)

if __name__ == "__main__":
    check_status()
