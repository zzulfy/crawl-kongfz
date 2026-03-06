#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
快速测试 - 验证爬虫功能
"""

import sys
import time
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent


def test_connection():
    """测试连接"""
    print("=" * 60)
    print("测试孔夫子旧书网连接")
    print("=" * 60)

    ua = UserAgent()
    session = requests.Session()

    urls = [
        "https://www.kongfz.com/",
        "https://search.kongfz.com/productResult?key=红楼梦",
    ]

    for url in urls:
        print(f"\n访问: {url}")
        try:
            headers = {
                "User-Agent": ua.random,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
            resp = session.get(url, headers=headers, timeout=30)
            resp.encoding = 'utf-8'
            print(f"状态码: {resp.status_code}")

            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, 'lxml')
                book_links = []
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    if '/product/' in href or '/book/' in href:
                        book_links.append(href)

                unique_links = list(set(book_links))
                print(f"找到书籍链接: {len(unique_links)} 个")
                if unique_links:
                    print(f"示例: {unique_links[0][:60]}")

        except Exception as e:
            print(f"错误: {e}")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    test_connection()
