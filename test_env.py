#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
环境测试脚本
用于验证小红书爬虫所需的环境是否配置正确
"""

import sys
import io

# 设置标准输出编码为UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def test_python_version():
    """测试Python版本"""
    print("=" * 50)
    print("1. 检查Python版本")
    print("=" * 50)
    version = sys.version_info
    print(f"Python版本: {version.major}.{version.minor}.{version.micro}")
    if version.major >= 3 and version.minor >= 7:
        print("✓ Python版本符合要求 (>= 3.7)")
        return True
    else:
        print("✗ Python版本过低，需要 >= 3.7")
        return False

def test_dependencies():
    """测试依赖包"""
    print("\n" + "=" * 50)
    print("2. 检查依赖包")
    print("=" * 50)

    packages = {
        'selenium': 'Selenium',
        'webdriver_manager': 'WebDriver Manager',
        'requests': 'Requests',
        'bs4': 'BeautifulSoup4',
        'pandas': 'Pandas',
        'lxml': 'lxml'
    }

    all_ok = True
    for module, name in packages.items():
        try:
            __import__(module)
            print(f"✓ {name} 已安装")
        except ImportError:
            print(f"✗ {name} 未安装")
            all_ok = False

    return all_ok

def test_chrome_driver():
    """测试ChromeDriver"""
    print("\n" + "=" * 50)
    print("3. 检查ChromeDriver")
    print("=" * 50)

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager

        print("正在下载/检查ChromeDriver...")
        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')

        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.quit()

        print("✓ ChromeDriver 配置成功")
        return True
    except Exception as e:
        print(f"✗ ChromeDriver 配置失败: {e}")
        return False

def main():
    """主函数"""
    print("\n小红书爬虫环境检测工具\n")

    results = []
    results.append(("Python版本", test_python_version()))
    results.append(("依赖包", test_dependencies()))
    results.append(("ChromeDriver", test_chrome_driver()))

    print("\n" + "=" * 50)
    print("检测结果汇总")
    print("=" * 50)

    all_passed = True
    for name, passed in results:
        status = "✓ 通过" if passed else "✗ 失败"
        print(f"{name}: {status}")
        if not passed:
            all_passed = False

    print("\n" + "=" * 50)
    if all_passed:
        print("✓ 环境配置完成，可以开始使用爬虫工具！")
        print("\n运行命令: python xhs_scraper.py")
    else:
        print("✗ 环境配置未完成，请根据上述提示解决问题")
        print("\n安装依赖: pip install -r requirements.txt")
    print("=" * 50)

if __name__ == "__main__":
    main()
