#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小红书评论爬虫工具
支持爬取指定笔记的评论数据并导出为CSV格式
"""

import time
import csv
import os
import re
from datetime import datetime
from pathlib import Path
os.environ.setdefault('WDM_LOCAL', '1')
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from safety import safe_csv_cell, validate_xhs_note_url, validate_xhs_page_url


class XHSCommentScraper:
    MAX_COMMENTS = 1000
    MAX_SCROLL_ATTEMPTS = 100
    MAX_RUNTIME_SECONDS = 900

    def __init__(self, headless=False, debug_page_path=None, profile_dir=None):
        """初始化爬虫"""
        self.driver = None
        self.headless = headless
        self.debug_page_path = debug_page_path
        self.profile_dir = Path(profile_dir).resolve() if profile_dir else None
        self.comments = []

    def setup_driver(self):
        """配置浏览器驱动"""
        chrome_options = Options()
        if self.headless:
            chrome_options.add_argument('--headless=new')
        chrome_options.add_argument('--window-size=1440,1000')
        chrome_options.add_argument('--disable-notifications')
        chrome_options.add_argument('--disable-popup-blocking')
        chrome_options.add_argument('--no-first-run')
        chrome_options.add_argument('--no-default-browser-check')
        if self.profile_dir:
            self.profile_dir.mkdir(parents=True, exist_ok=True)
            chrome_options.add_argument(f'--user-data-dir={self.profile_dir}')
            chrome_options.add_argument('--profile-directory=Default')

        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=chrome_options)
        self.driver.set_page_load_timeout(60)
        self.driver.set_script_timeout(30)

    def scrape_comments(self, note_url, max_comments=100, scroll_pause=2, wait_for_login=30):
        """
        爬取评论
        :param note_url: 小红书笔记URL
        :param max_comments: 最大爬取评论数
        :param scroll_pause: 滚动间隔时间（秒）
        :param wait_for_login: 等待登录的时间（秒）
        """
        note_url = validate_xhs_note_url(note_url)
        max_comments = max(1, min(int(max_comments), self.MAX_COMMENTS))
        scroll_pause = max(0.5, min(float(scroll_pause), 10.0))
        wait_for_login = max(0.0, min(float(wait_for_login), 300.0))
        started_at = time.monotonic()
        if not self.driver:
            self.setup_driver()

        print(f"正在访问: {note_url}")
        self.driver.get(note_url)
        WebDriverWait(self.driver, 30).until(
            lambda driver: driver.execute_script('return document.readyState') in {'interactive', 'complete'}
        )
        validate_xhs_page_url(self.driver.current_url)

        if self._login_required():
            print(f"\n当前浏览器会话需要登录，请在 {wait_for_login} 秒内完成扫码...")
            WebDriverWait(self.driver, wait_for_login).until(lambda driver: not self._login_required())
            print("登录状态已确认，后续任务将在会话有效期内复用该状态\n")
        else:
            print("已复用现有登录状态，无需重复扫码\n")

        # 滚动加载更多评论
        print("开始滚动加载评论...")

        try:
            comment_container = self.driver.find_element(By.CSS_SELECTOR, '.comments-container, [class*="comment-container"]')
            scroll_target = self._find_scroll_target(comment_container)
            print("找到评论区域，将滚动实际承载评论的节点")
        except Exception:
            print("未找到评论区域，将滚动整个页面")
            comment_container = None
            scroll_target = None

        scroll_attempts = 0
        max_scroll_attempts = min(self.MAX_SCROLL_ATTEMPTS, max(15, (max_comments + 19) // 20 * 6))
        no_change_count = 0
        processed_reply_keys = {}

        while scroll_attempts < max_scroll_attempts:
            validate_xhs_page_url(self.driver.current_url)
            if time.monotonic() - started_at >= self.MAX_RUNTIME_SECONDS:
                print("已达到单次采集时限，停止滚动")
                break
            try:
                comment_elements = self.driver.find_elements(By.CSS_SELECTOR, '[class*="comment-item"]')
                current_count = len(comment_elements)
            except Exception:
                current_count = 0

            print(f"第 {scroll_attempts + 1} 次滚动，当前评论数: {current_count}")

            scroll_target = self._find_scroll_target(comment_container) if comment_container else None
            self._scroll_to_bottom(scroll_target, comment_elements)

            time.sleep(scroll_pause)

            expanded_count = self._expand_replies(comment_container, processed_reply_keys)
            if expanded_count:
                print(f"点击了 {expanded_count} 个评论展开按钮")
                time.sleep(min(3, max(1, scroll_pause)))

            try:
                new_elements = self.driver.find_elements(By.CSS_SELECTOR, '[class*="comment-item"]')
                new_count = len(new_elements)
                pending_reply_count = len(self._find_reply_buttons(comment_container, processed_reply_keys))

                if new_count == current_count and not expanded_count and not pending_reply_count:
                    no_change_count += 1
                    if no_change_count >= 6:
                        print("连续多次滚动后评论数量不再增加，页面可能已无更多可见评论")
                        break
                else:
                    no_change_count = 0
                if new_count >= max_comments and not pending_reply_count:
                    print(f"已达到目标评论数: {new_count}")
                    break
            except Exception:
                pass

            scroll_attempts += 1

        print(f"滚动完成，共滚动 {scroll_attempts} 次")

        # 解析评论数据
        self._parse_comments(max_comments)

        return self.comments

    def _find_reply_buttons(self, comment_container, processed_reply_keys):
        root = comment_container or self.driver
        try:
            candidates = root.find_elements(
                By.XPATH,
                ".//*[self::button or @role='button' or @tabindex='0' or contains(@class, 'show-more') or contains(@class, 'more-repl') or contains(@class, 'reply-more')]",
            )
        except Exception:
            return []
        buttons = []
        for index, button in enumerate(candidates):
            try:
                if not button.is_enabled():
                    continue
                text = ' '.join((button.text or '').split())
                aria = ' '.join((button.get_attribute('aria-label') or '').split())
                expanded = (button.get_attribute('aria-expanded') or '').lower()
                class_name = button.get_attribute('class') or ''
                label = f'{text} {aria}'
                normalized = re.sub(r'\d+', '', label).replace(' ', '')
                if expanded == 'true' and 'show-more' not in class_name:
                    continue
                if not re.search(r'(回复|评论)', normalized):
                    continue
                if not re.search(r'(展开|查看|还有|更多|全部)', normalized):
                    continue
                try:
                    owner = button.find_element(By.XPATH, "ancestor::*[contains(@class, 'comment-item') or contains(@class, 'CommentItem')][1]")
                    owner_text = ' '.join((owner.text or '').split())[:120] if isinstance(owner.text, str) else str(index)
                except Exception:
                    owner_text = str(index)
                key = button.get_attribute('data-id') or button.get_attribute('id') or f'{normalized}:{owner_text}'
                if processed_reply_keys.get(key, 0) < 20:
                    buttons.append((key, button))
            except Exception:
                continue
        return buttons

    def _expand_replies(self, comment_container, processed_reply_keys):
        expanded_count = 0
        for _ in range(10):
            try:
                clicked = self.driver.execute_script(
                    r"""
                    const root = arguments[0] || document;
                    const candidates = Array.from(root.querySelectorAll('.show-more, [class*="more-repl"], [class*="reply-more"], button, [role="button"]'));
                    const targets = candidates.filter((element) => {
                        const text = (element.innerText || element.textContent || element.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ');
                        return /(回复|评论)/.test(text) && /(展开|查看|还有|更多|全部|下一页)/.test(text) && (element.classList.contains('show-more') || element.getAttribute('aria-expanded') !== 'true');
                    });
                    targets.forEach((element) => { element.scrollIntoView({block: 'center'}); element.click(); });
                    return targets.length;
                    """,
                    comment_container,
                ) or 0
                expanded_count += int(clicked)
                if clicked:
                    time.sleep(0.5)
                    continue
            except Exception:
                pass
            buttons = self._find_reply_buttons(comment_container, processed_reply_keys)
            if not buttons:
                break
            for key, button in buttons:
                processed_reply_keys[key] = processed_reply_keys.get(key, 0) + 1
                try:
                    self.driver.execute_script("arguments[0].click();", button)
                    expanded_count += 1
                except Exception:
                    continue
            time.sleep(0.3)
        return expanded_count

    def _find_scroll_target(self, comment_container):
        if comment_container is None:
            return None
        return self.driver.execute_script(
            """
            let node = arguments[0];
            while (node && node !== document.body) {
                const style = window.getComputedStyle(node);
                const scrollable = node.scrollHeight > node.clientHeight + 2;
                if (scrollable && /(auto|scroll|overlay)/.test(style.overflowY)) return node;
                node = node.parentElement;
            }
            return document.scrollingElement;
            """,
            comment_container,
        )

    def _scroll_to_bottom(self, scroll_target, comment_elements):
        if comment_elements:
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'end'});", comment_elements[-1])
        if scroll_target is None:
            self.driver.execute_script("window.scrollTo(0, document.documentElement.scrollHeight);")
            return
        self.driver.execute_script(
            "arguments[0].scrollTop = arguments[0].scrollHeight; arguments[0].dispatchEvent(new Event('scroll', {bubbles:true}));",
            scroll_target,
        )

    def _login_required(self):
        current_url = str(self.driver.current_url or '').lower()
        if '/login' in current_url:
            return True
        selectors = [
            '[class*="login-container"]',
            '[class*="login-modal"]',
            '[class*="qrcode"]',
            '[class*="qr-code"]',
        ]
        for selector in selectors:
            try:
                if any(element.is_displayed() for element in self.driver.find_elements(By.CSS_SELECTOR, selector)):
                    return True
            except Exception:
                continue
        return False

    def _parse_comments(self, max_comments=None):
        """解析评论数据"""
        self.comments = []

        try:
            if self.debug_page_path:
                debug_path = os.path.abspath(self.debug_page_path)
                with open(debug_path, "w", encoding="utf-8") as f:
                    f.write(self.driver.page_source)
                print(f"页面源码已保存到: {debug_path}")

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
                if self.debug_page_path:
                    print("请检查显式配置的调试页面文件，查找正确的评论元素class名称")
                return

            limit = min(max_comments or self.MAX_COMMENTS, self.MAX_COMMENTS)
            for idx, element in enumerate(comment_elements[:limit], 1):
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
            writer.writerows({key: safe_csv_cell(value) for key, value in row.items()} for row in self.comments[:self.MAX_COMMENTS])

        print(f"数据已保存到: {filename}")

    def close(self):
        """关闭浏览器"""
        if self.driver:
            try:
                self.driver.quit()
            finally:
                self.driver = None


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
