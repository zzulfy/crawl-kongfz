#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试孔夫子旧书网网站结构
"""

import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import time
import random


def main():
    ua = UserAgent()
    session = requests.Session()
    headers = {
        "User-Agent": ua.random,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }

    # 测试首页
    print("=" * 60)
    print("测试孔夫子旧书网")
    print("=" * 60)

    urls = [
        "https://www.kongfz.com/",
        "https://book.kongfz.com/",
        "https://search.kongfz.com/productResult?key=红楼梦",
    ]

    for url in urls:
        print(f"\n访问: {url}")
        try:
            time.sleep(random.uniform(0.5, 1.5))
            resp = session.get(url, headers=headers, timeout=30)
            resp.encoding = 'utf-8'
            print(f"状态码: {resp.status_code}")

            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, 'lxml')

                # 找书籍链接
                book_links = []
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    if '/product/' in href or '/book/' in href or '/item/' in href:
                        book_links.append(href)

                print(f"找到书籍链接: {len(set(book_links))} 个")

                if book_links:
                    print(f"示例链接: {book_links[0]}")

        except Exception as e:
            print(f"错误: {e}")


if __name__ == "__main__":
    main()
