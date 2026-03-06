#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
孔夫子旧书网 - 头部卖家分析器
通过分析头部卖家的书籍来获取销售数据
"""

import time
import random
import re
import json
from datetime import datetime
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import pandas as pd


class SellerAnalyzer:
    def __init__(self):
        self.ua = UserAgent()
        self.session = requests.Session()
        self.base_url = "https://www.kongfz.com"
        self.books = []
        self.seen_urls = set()
        self.sellers = []

    def get_headers(self):
        return {
            "User-Agent": self.ua.random,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }

    def fetch(self, url, timeout=30):
        """请求页面"""
        try:
            time.sleep(random.uniform(0.5, 1.5))
            response = self.session.get(url, headers=self.get_headers(), timeout=timeout)
            response.encoding = 'utf-8'
            return response
        except Exception as e:
            print(f"请求失败 {url}: {e}")
            return None

    def find_top_sellers(self):
        """查找头部卖家"""
        print("正在查找头部卖家...")
        sellers = []

        # 尝试从书店页面找
        urls = [
            "https://www.kongfz.com/",
            "https://book.kongfz.com/",
        ]

        for url in urls:
            try:
                resp = self.fetch(url)
                if resp and resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, 'lxml')

                    # 找店铺链接
                    for link in soup.find_all('a', href=True):
                        href = link['href']
                        text = link.get_text(strip=True)
                        if ('shop.kongfz.com' in href or '/shudian/' in href) and text:
                            if text and len(text) < 50 and '书店' in text or '书社' in text or '书屋' in text:
                                if text not in [s['name'] for s in sellers]:
                                    sellers.append({
                                        'name': text,
                                        'url': href if href.startswith('http') else urljoin(self.base_url, href)
                                    })
            except Exception as e:
                print(f"访问 {url} 失败: {e}")
                continue

        # 添加一些已知的大店铺
        known_sellers = [
            '中国书店', '新华书店', '上海旧书店', '北京书店',
            '孔夫子书店', '古旧书店', '古籍书店', '旧书摊',
        ]

        self.sellers = sellers[:50]
        print(f"找到 {len(self.sellers)} 个卖家")
        return self.sellers

    def parse_book_from_list(self, item, seller_name=''):
        """从列表项解析书籍信息"""
        try:
            book = {
                'title': '',
                'author': '',
                'publisher': '',
                'price': 0,
                'isbn': '',
                'publish_date': '',
                'seller': seller_name,
                'sales': 0,
                'url': '',
                'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }

            # 获取链接
            link = item.find('a', href=True)
            if link:
                book['url'] = link['href']
                if not book['url'].startswith('http'):
                    book['url'] = urljoin(self.base_url, book['url'])
                book['title'] = link.get_text(strip=True)

            # 获取价格
            text = item.get_text()
            price_match = re.search(r'[¥￥]\s*(\d+(?:\.\d{1,2})?)', text)
            if price_match:
                book['price'] = float(price_match.group(1))

            # 尝试获取更多信息
            info_text = item.get_text(separator='|', strip=True)
            parts = info_text.split('|')
            for part in parts:
                part = part.strip()
                if '作者' in part and not book['author']:
                    book['author'] = part.replace('作者', '').replace(':', '').replace('：', '').strip()
                elif '出版社' in part and not book['publisher']:
                    book['publisher'] = part.replace('出版社', '').replace(':', '').replace('：', '').strip()

            return book if book['title'] else None

        except Exception as e:
            return None

    def crawl_seller_shop(self, seller_url, seller_name='', max_books=100):
        """爬取单个卖家店铺"""
        books = []
        print(f"\n正在爬取卖家: {seller_name} - {seller_url}")

        try:
            resp = self.fetch(seller_url)
            if not resp or resp.status_code != 200:
                return books

            soup = BeautifulSoup(resp.text, 'lxml')

            # 尝试各种可能的书籍列表容器
            selectors = [
                'div[class*="book"]',
                'li[class*="book"]',
                'div[class*="item"]',
                'li[class*="item"]',
                'div[class*="product"]',
                'li[class*="product"]',
                'tr',
            ]

            for selector in selectors:
                items = soup.select(selector)
                if items and len(items) > 3:
                    for item in items:
                        book = self.parse_book_from_list(item, seller_name)
                        if book and book['title'] and book['url'] not in self.seen_urls:
                            self.seen_urls.add(book['url'])
                            books.append(book)
                            self.books.append(book)

                            if len(books) >= max_books:
                                break
                    if books:
                        break

            # 如果没找到，直接找所有链接
            if not books:
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    if ('/product/' in href or '/book/' in href or '/item/' in href):
                        if href not in self.seen_urls:
                            self.seen_urls.add(href)
                            book_url = href if href.startswith('http') else urljoin(self.base_url, href)
                            title = link.get_text(strip=True)
                            if title and len(title) < 200:
                                books.append({
                                    'title': title,
                                    'url': book_url,
                                    'seller': seller_name,
                                    'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                })
                                self.books.append({
                                    'title': title,
                                    'url': book_url,
                                    'seller': seller_name,
                                    'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                })

                            if len(books) >= max_books:
                                break

            print(f"  获取 {len(books)} 本书")

        except Exception as e:
            print(f"  爬取失败: {e}")

        return books

    def crawl_search_by_keywords(self, keywords, max_per_keyword=50):
        """通过搜索关键词爬取"""
        print("\n通过关键词搜索...")

        for keyword in keywords:
            if len(self.books) >= 1000:
                break

            print(f"\n搜索: {keyword}")
            try:
                search_url = f"https://search.kongfz.com/productResult?key={keyword}"
                resp = self.fetch(search_url)
                if resp and resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, 'lxml')

                    count = 0
                    for link in soup.find_all('a', href=True):
                        href = link['href']
                        if ('/product/' in href or '/book/' in href):
                            book_url = href if href.startswith('http') else urljoin(self.base_url, href)
                            title = link.get_text(strip=True)

                            if title and book_url not in self.seen_urls and len(title) < 200:
                                self.seen_urls.add(book_url)
                                book = {
                                    'title': title,
                                    'url': book_url,
                                    'keyword': keyword,
                                    'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                }
                                self.books.append(book)
                                count += 1

                                if count % 10 == 0:
                                    print(f"  已获取 {len(self.books)} 本")

                                if count >= max_per_keyword or len(self.books) >= 1000:
                                    break

            except Exception as e:
                print(f"  搜索失败: {e}")
                continue

    def crawl(self):
        """主爬虫流程"""
        print("=" * 60)
        print("孔夫子旧书网 - 头部卖家分析爬虫")
        print("=" * 60)

        # 1. 先通过关键词搜索获取大量书籍
        keywords = [
            '红楼梦', '三国演义', '西游记', '水浒传', '鲁迅', '金庸',
            '古龙', '围城', '三体', '史记', '资治通鉴',
            '毛泽东选集', '邓小平文选', '金瓶梅', '论语', '道德经',
            '唐诗三百首', '宋词三百首', '古籍', '线装书', '民国',
            '清代', '明代', '签名本', '初版本', '影印本',
            '中国通史', '哲学史', '文学史', '小说', '散文', '诗词',
        ]

        self.crawl_search_by_keywords(keywords[:30], max_per_keyword=40)

        if len(self.books) >= 1000:
            return self.books

        # 2. 查找头部卖家
        self.find_top_sellers()

        # 3. 爬取卖家店铺
        for seller in self.sellers:
            if len(self.books) >= 1000:
                break
            self.crawl_seller_shop(seller['url'], seller['name'], max_books=30)

        print(f"\n总计获取 {len(self.books)} 本书籍")
        return self.books

    def save_data(self, filename=None):
        """保存数据"""
        if not self.books:
            print("没有数据可保存")
            return None

        if not filename:
            filename = f"kongfz_books_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

        df = pd.DataFrame(self.books)

        # 尝试按价格排序
        if 'price' in df.columns:
            df = df.sort_values('price', ascending=False)

        # 添加序号
        df.insert(0, '序号', range(1, len(df) + 1))

        # 保存
        df.to_excel(filename, index=False, engine='openpyxl')
        print(f"\n数据已保存到: {filename}")

        # 同时保存JSON
        json_file = filename.replace('.xlsx', '.json')
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(self.books, f, ensure_ascii=False, indent=2)
        print(f"JSON数据已保存到: {json_file}")

        # 打印摘要
        print("\n" + "="*60)
        print("数据摘要")
        print("="*60)
        print(f"总书籍数: {len(self.books)}")
        print("="*60)

        # 打印前30条
        print("\n前30条数据预览:")
        for i, book in enumerate(self.books[:30], 1):
            title = book.get('title', '')[:50]
            price = book.get('price', '-')
            seller = book.get('seller', '')[:10]
            keyword = book.get('keyword', '')[:10]
            source = seller or keyword or '-'
            print(f"{i:2d}. {title:<50} | {price:>8} | {source}")

        return filename


def main():
    analyzer = SellerAnalyzer()

    try:
        analyzer.crawl()
        analyzer.save_data()
    except KeyboardInterrupt:
        print("\n用户中断，保存已获取的数据...")
        if analyzer.books:
            analyzer.save_data()
    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
        if analyzer.books:
            analyzer.save_data()


if __name__ == "__main__":
    main()
