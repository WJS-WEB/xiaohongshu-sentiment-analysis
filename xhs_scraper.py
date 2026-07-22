#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小红书评论爬虫工具
支持爬取指定笔记的评论数据并导出为CSV格式
"""

import time
import json
import csv
import re
import os
from datetime import datetime
os.environ.setdefault('WDM_LOCAL', '1')
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager


class XHSCommentScraper:
    def __init__(self, headless=False):
        """初始化爬虫"""
        self.driver = None
        self.headless = headless
        self.comments = []

    def setup_driver(self):
        """配置浏览器驱动"""
        chrome_options = Options()
        if self.headless:
            chrome_options.add_argument('--headless')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        chrome_options.add_experimental_option('excludeSwitches', ['enable-automation'])
        chrome_options.add_experimental_option('useAutomationExtension', False)

        # 使用webdriver-manager自动管理ChromeDriver
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=chrome_options)
        self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': 'Object.defineProperty(navigator, "webdriver", {get: () => undefined})'
        })

    def scrape_comments(self, note_url, max_comments=100, scroll_pause=2, wait_for_login=30):
        """
        爬取评论
        :param note_url: 小红书笔记URL
        :param max_comments: 最大爬取评论数
        :param scroll_pause: 滚动间隔时间（秒）
        :param wait_for_login: 等待登录的时间（秒）
        """
        if not self.driver:
            self.setup_driver()

        print(f"正在访问: {note_url}")
        self.driver.get(note_url)

        # 等待页面加载和用户登录
        print(f"\n等待 {wait_for_login} 秒，请在浏览器中登录小红书...")
        print("如果已经登录，请等待程序自动继续\n")
        time.sleep(wait_for_login)

        # 滚动加载更多评论
        print("开始滚动加载评论...")

        # 尝试找到评论容器
        try:
            comment_container = self.driver.find_element(By.CSS_SELECTOR, '.comments-container, [class*="comment-container"]')
            print("找到评论容器，将在容器内滚动")
            use_container = True
        except:
            print("未找到评论容器，将滚动整个页面")
            use_container = False
            comment_container = None

        scroll_attempts = 0
        max_scroll_attempts = 50  # 最多滚动50次
        no_change_count = 0  # 连续无变化次数

        while scroll_attempts < max_scroll_attempts:
            # 获取当前评论数
            try:
                comment_elements = self.driver.find_elements(By.CSS_SELECTOR, '[class*="comment-item"]')
                current_count = len(comment_elements)
            except:
                current_count = 0

            print(f"第 {scroll_attempts + 1} 次滚动，当前评论数: {current_count}")

            # 如果已经达到目标数量，停止
            if current_count >= max_comments:
                print(f"已达到目标评论数: {current_count}")
                break

            # 滚动
            if use_container and comment_container:
                # 在评论容器内滚动
                self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", comment_container)
            else:
                # 滚动整个页面
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")

            time.sleep(scroll_pause)

            # 尝试点击"查看更多评论"或"展开更多"按钮
            try:
                more_buttons = self.driver.find_elements(By.XPATH,
                    "//*[contains(text(), '更多') or contains(text(), '展开') or contains(@class, 'more') or contains(@class, 'load')]")
                for btn in more_buttons:
                    try:
                        if btn.is_displayed() and btn.is_enabled():
                            self.driver.execute_script("arguments[0].click();", btn)
                            print("点击了'查看更多'按钮")
                            time.sleep(1)
                    except:
                        pass
            except:
                pass

            # 检查评论数是否有变化
            try:
                new_elements = self.driver.find_elements(By.CSS_SELECTOR, '[class*="comment-item"]')
                new_count = len(new_elements)

                if new_count == current_count:
                    no_change_count += 1
                    if no_change_count >= 5:  # 连续5次无变化则停止
                        print(f"评论数量不再增加，停止滚动")
                        break
                else:
                    no_change_count = 0
            except:
                pass

            scroll_attempts += 1

        print(f"滚动完成，共滚动 {scroll_attempts} 次")

        # 解析评论数据
        self._parse_comments()

        return self.comments

    def _parse_comments(self):
        """解析评论数据"""
        self.comments = []

        try:
            # 保存页面源码用于调试
            with open("debug_page.html", "w", encoding="utf-8") as f:
                f.write(self.driver.page_source)
            print("页面源码已保存到 debug_page.html")

            # 尝试多种可能的评论选择器
            comment_selectors = [
                '[class*="comment-item"]',
                '[class*="CommentItem"]',
                '[class*="note-comment"]',
                'div[class*="comment"]',
                '[class*="Comment"]',
                'li[class*="comment"]',
                '[data-v*="comment"]',
            ]

            comment_elements = []
            matched_selector = None
            for selector in comment_selectors:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements and len(elements) > 0:
                    comment_elements = elements
                    matched_selector = selector
                    print(f"使用选择器: {selector}, 找到 {len(elements)} 个元素")
                    break

            if not comment_elements:
                print("警告: 未找到评论元素")
                print("尝试的选择器:", comment_selectors)
                print("请检查 debug_page.html 文件，查找正确的评论元素class名称")
                return

            for idx, element in enumerate(comment_elements, 1):
                try:
                    # 尝试多种方式提取文本
                    text = element.text.strip()

                    comment_data = {
                        '序号': idx,
                        '用户名': self._safe_extract(element, '[class*="user"], [class*="name"], [class*="nickname"]'),
                        '评论内容': self._safe_extract(element, '[class*="content"], [class*="text"], [class*="desc"]') or text,
                        '发布时间': self._safe_extract(element, '[class*="time"], [class*="date"], [class*="Time"]'),
                        '点赞数': self._safe_extract(element, '[class*="like"], [class*="count"], [class*="Like"]'),
                        '爬取时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }

                    # 过滤空评论
                    if comment_data['评论内容']:
                        self.comments.append(comment_data)

                except Exception as e:
                    print(f"解析第 {idx} 条评论时出错: {e}")
                    continue

            print(f"成功解析 {len(self.comments)} 条评论")

        except Exception as e:
            print(f"解析评论失败: {e}")
            import traceback
            traceback.print_exc()

    def _safe_extract(self, element, selector):
        """安全提取元素文本"""
        try:
            sub_element = element.find_element(By.CSS_SELECTOR, selector)
            return sub_element.text.strip()
        except:
            return ""

    def save_to_csv(self, filename='xhs_comments.csv'):
        """保存为CSV文件"""
        if not self.comments:
            print("没有数据可保存")
            return

        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=['序号', '用户名', '评论内容', '发布时间', '点赞数', '爬取时间'])
            writer.writeheader()
            writer.writerows(self.comments)

        print(f"数据已保存到: {filename}")

    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()


def main():
    """主函数"""
    print("=" * 50)
    print("小红书评论爬虫工具")
    print("=" * 50)

    # 获取用户输入
    note_url = input("\n请输入小红书笔记链接: ").strip()
    max_comments = input("最大爬取评论数 (默认100): ").strip()
    max_comments = int(max_comments) if max_comments else 100

    # 创建爬虫实例
    scraper = XHSCommentScraper(headless=False)

    try:
        # 爬取评论
        comments = scraper.scrape_comments(note_url, max_comments=max_comments)

        # 保存数据
        if comments:
            filename = f"xhs_comments_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            scraper.save_to_csv(filename)
            print(f"\n爬取完成! 共获取 {len(comments)} 条评论")
        else:
            print("\n未获取到评论数据")

    except Exception as e:
        print(f"\n爬取过程中出错: {e}")
    finally:
        scraper.close()


if __name__ == "__main__":
    main()
