#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小红书页面结构分析工具
用于查看页面HTML结构，帮助调整选择器
"""

import sys
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import time

def analyze_page(url):
    print("=" * 60)
    print("小红书页面结构分析")
    print("=" * 60)

    chrome_options = Options()
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)

    try:
        print(f"\n正在访问: {url}")
        driver.get(url)

        print("\n请在浏览器中手动登录（如需要），然后按回车继续...")
        input()

        print("\n等待页面加载...")
        time.sleep(5)

        # 保存页面源码
        with open("page_source.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print("页面源码已保存到: page_source.html")

        # 尝试查找评论相关的元素
        print("\n正在分析页面结构...")

        # 查找所有可能包含评论的元素
        selectors = [
            "div[class*='comment']",
            "div[class*='Comment']",
            "div[class*='note-comment']",
            "div[class*='interaction']",
            "[data-v*='comment']",
            ".comment",
            "#comment",
        ]

        for selector in selectors:
            try:
                elements = driver.find_elements("css selector", selector)
                if elements:
                    print(f"\n找到 {len(elements)} 个元素匹配: {selector}")
                    if len(elements) > 0:
                        print(f"第一个元素的HTML片段:")
                        print(elements[0].get_attribute('outerHTML')[:500])
            except:
                pass

        print("\n\n请手动检查 page_source.html 文件，查找评论相关的class名称")

    finally:
        print("\n按回车关闭浏览器...")
        input()
        driver.quit()

if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://xhslink.com/o/4GimArbo9v4"
    analyze_page(url)
