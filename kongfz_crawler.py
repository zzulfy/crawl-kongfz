#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
孔夫子旧书网爬虫
爬取书籍信息（书名、书号、出版社、作者、价格等）
"""

import time
import random
import re
import json
from datetime import datetime
from urllib.parse import urljoin, urlencode
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import pandas as pd


class KongfzCrawler:
    def __init__(self):
        self.ua = UserAgent()
        self.session = requests.Session()
        self.base_url = "https://www.kongfz.com"
        self.headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }
        self.books = []
        self.seen_urls = set()

    def get_headers(self):
        headers = self.headers.copy()
        headers["User-Agent"] = self.ua.random
        return headers

    def fetch(self, url, timeout=30):
        """请求页面"""
        try:
            time.sleep(random.uniform(0.5, 2))
            response = self.session.get(url, headers=self.get_headers(), timeout=timeout)
            response.encoding = 'utf-8'
            return response
        except Exception as e:
            print(f"请求失败 {url}: {e}")
            return None

    def parse_book_detail(self, book_url):
        """解析书籍详情页"""
        try:
            if book_url in self.seen_urls:
                return None
            self.seen_urls.add(book_url)

            resp = self.fetch(book_url)
            if not resp or resp.status_code != 200:
                return None

            soup = BeautifulSoup(resp.text, 'lxml')

            book = {
                'url': book_url,
                'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'title': '',
                'author': '',
                'publisher': '',
                'price': 0,
                'isbn': '',
                'publish_date': '',
                'seller': '',
                'sales': 0,
                'condition': '',
                'description': '',
            }

            # 提取书名 - 尝试多种方式
            title_elem = soup.find(['h1', 'h2'], class_=re.compile(r'title|name', re.I))
            if title_elem:
                book['title'] = title_elem.get_text(strip=True)
            else:
                title_tag = soup.title
                if title_tag:
                    title_text = title_tag.get_text(strip=True)
                    book['title'] = title_text.split(' - ')[0].split('|')[0].split('【')[0].strip()

            # 提取价格
            price_text = soup.get_text()
            price_patterns = re.findall(r'[¥￥]\s*(\d+(?:\.\d{1,2})?)', price_text)
            if price_patterns:
                prices = [float(p) for p in price_patterns if float(p) > 0]
                if prices:
                    book['price'] = min(prices)

            # 提取页面中的所有信息文本
            info_text = soup.get_text(separator='\n', strip=True)

            # ISBN
            isbn_match = re.search(r'ISBN[：:\s]*([\d\-]{10,})', info_text)
            if isbn_match:
                book['isbn'] = isbn_match.group(1).strip()

            # 作者
            author_match = re.search(r'作者[：:\s]*([^\n\r]{1,50}?)(?:\s{2,}|\n|出版社|出版|ISBN|开本)', info_text)
            if author_match:
                book['author'] = author_match.group(1).strip()

            # 出版社
            publisher_match = re.search(r'出版社[：:\s]*([^\n\r]{1,50}?)(?:\s{2,}|\n|出版时间|ISBN|作者|开本)', info_text)
            if publisher_match:
                book['publisher'] = publisher_match.group(1).strip()

            # 出版时间
            pub_date_match = re.search(r'(?:出版时间|出版日期)[：:\s]*([^\n\r]{1,20}?)(?:\s{2,}|\n|出版社|ISBN|作者|开本)', info_text)
            if pub_date_match:
                book['publish_date'] = pub_date_match.group(1).strip()

            # 品相
            condition_match = re.search(r'(?:品相|品相描述)[：:\s]*([^\n\r]{1,30})', info_text)
            if condition_match:
                book['condition'] = condition_match.group(1).strip()

            # 卖家
            seller_match = re.search(r'(?:店铺|卖家|书店)[：:\s]*([^\n\r]{1,30})', info_text)
            if seller_match:
                book['seller'] = seller_match.group(1).strip()

            # 从meta标签获取关键词
            meta_keywords = soup.find('meta', {'name': 'keywords'})
            if meta_keywords:
                content = meta_keywords.get('content', '')
                if content and not book['title']:
                    book['title'] = content.split(',')[0].strip()

            # 尝试从表格中提取信息
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    if len(cells) >= 2:
                        key = cells[0].get_text(strip=True)
                        value = cells[1].get_text(strip=True)
                        if '书名' in key and not book['title']:
                            book['title'] = value
                        elif '作者' in key and not book['author']:
                            book['author'] = value
                        elif '出版社' in key and not book['publisher']:
                            book['publisher'] = value
                        elif 'ISBN' in key and not book['isbn']:
                            book['isbn'] = value
                        elif '出版时间' in key and not book['publish_date']:
                            book['publish_date'] = value

            return book if book['title'] else None

        except Exception as e:
            print(f"解析书籍详情失败 {book_url}: {e}")
            return None

    def crawl_search_page(self, keyword, max_pages=5):
        """通过搜索页面爬取"""
        books = []
        print(f"\n搜索关键词: {keyword}")

        for page in range(1, max_pages + 1):
            try:
                params = {
                    'key': keyword,
                    'page': page,
                }
                search_url = f"https://search.kongfz.com/productResult?{urlencode(params)}"

                resp = self.fetch(search_url)
                if not resp or resp.status_code != 200:
                    break

                soup = BeautifulSoup(resp.text, 'lxml')

                # 找所有书籍链接
                book_links = set()
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    if '/product/' in href or '/book/' in href:
                        if not href.startswith('http'):
                            book_url = urljoin(self.base_url, href)
                        else:
                            book_url = href
                        if book_url not in self.seen_urls:
                            book_links.add(book_url)

                print(f"  第{page}页找到 {len(book_links)} 个书籍链接")

                for book_url in list(book_links)[:20]:
                    book = self.parse_book_detail(book_url)
                    if book and book['title']:
                        book['keyword'] = keyword
                        books.append(book)
                        self.books.append(book)
                        print(f"    [{len(self.books)}] {book['title'][:30]} - ¥{book['price']}")

                        if len(self.books) >= 1000:
                            return books

                if len(book_links) == 0:
                    break

            except Exception as e:
                print(f"搜索页面失败: {e}")
                break

        return books

    def crawl_category_pages(self):
        """通过分类页面爬取"""
        print("\n通过分类页面爬取...")

        category_urls = [
            "https://book.kongfz.com/",
            "https://www.kongfz.com/",
        ]

        for url in category_urls:
            try:
                resp = self.fetch(url)
                if resp and resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, 'lxml')

                    book_links = set()
                    for link in soup.find_all('a', href=True):
                        href = link['href']
                        if '/product/' in href or '/book/' in href or '/item/' in href:
                            if not href.startswith('http'):
                                book_url = urljoin(self.base_url, href)
                            else:
                                book_url = href
                            if book_url not in self.seen_urls:
                                book_links.add(book_url)

                    print(f"在 {url} 找到 {len(book_links)} 个书籍链接")

                    for book_url in list(book_links)[:50]:
                        book = self.parse_book_detail(book_url)
                        if book and book['title']:
                            book['keyword'] = '分类'
                            self.books.append(book)
                            print(f"  [{len(self.books)}] {book['title'][:30]} - ¥{book['price']}")

                            if len(self.books) >= 1000:
                                return

            except Exception as e:
                print(f"访问分类页面失败 {url}: {e}")
                continue

    def crawl(self):
        """主爬虫流程"""
        print("=" * 60)
        print("开始爬取孔夫子旧书网...")
        print("=" * 60)

        # 方法1: 通过分类页面
        self.crawl_category_pages()

        if len(self.books) >= 1000:
            return self.books

        # 方法2: 通过搜索热门关键词
        keywords = [
            '红楼梦', '三国演义', '西游记', '水浒传', '鲁迅', '金庸',
            '古龙', '围城', '三体', '百年孤独', '中国通史', '资本论',
            '毛泽东选集', '史记', '资治通鉴', '二十四史', '金瓶梅', '论语',
            '道德经', '庄子', '孟子', '荀子', '韩非子', '墨子',
            '孙子兵法', '唐诗三百首', '宋词三百首', '元曲三百首',
            '民国', '清代', '明代', '古籍', '善本', '线装书', '影印本',
            '签名本', '初版本', '毛边本', '精装本', '平装本', '文集',
            '全集', '选集', '诗词', '小说', '散文', '哲学', '历史',
            '地理', '政治', '经济', '法律', '军事', '科技', '医学',
            '农业', '艺术', '文学', '语言', '文字', '文化', '教育',
            '体育', '娱乐', '生活', '百科', '年鉴', '手册', '字典',
            '词典', '图谱', '画册', '画报', '报纸', '期刊', '杂志',
        ]

        for keyword in keywords:
            if len(self.books) >= 1000:
                break

            self.crawl_search_page(keyword, max_pages=3)
            time.sleep(1)

        print(f"\n共获取 {len(self.books)} 本书籍信息")
        return self.books

    def save_to_excel(self, filename=None):
        """保存到Excel"""
        if not self.books:
            print("没有数据可保存")
            return None

        if not filename:
            filename = f"kongfz_books_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

        df = pd.DataFrame(self.books)

        # 按价格排序
        if 'price' in df.columns:
            df = df.sort_values('price', ascending=False)

        # 添加序号
        df.insert(0, '序号', range(1, len(df) + 1))

        # 重新排列列顺序
        columns_order = ['序号', 'title', 'author', 'publisher', 'price', 'isbn',
                        'publish_date', 'seller', 'condition', 'keyword',
                        'url', 'crawl_time', 'description']
        available_columns = [col for col in columns_order if col in df.columns]
        df = df[available_columns]

        # 重命名列
        column_names = {
            'title': '书名',
            'author': '作者',
            'publisher': '出版社',
            'price': '价格(元)',
            'isbn': 'ISBN',
            'publish_date': '出版时间',
            'seller': '卖家',
            'condition': '品相',
            'keyword': '搜索关键词',
            'url': '链接',
            'crawl_time': '爬取时间',
            'description': '描述',
        }
        df = df.rename(columns=column_names)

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
        if len(self.books) > 0:
            prices = [b.get('price', 0) for b in self.books if b.get('price', 0) > 0]
            if prices:
                print(f"平均价格: {sum(prices)/len(prices):.2f} 元")
                print(f"最高价格: {max(prices):.2f} 元")
                print(f"最低价格: {min(prices):.2f} 元")
        print("="*60)

        # 打印前20条
        print("\n前20条数据预览:")
        for i, book in enumerate(self.books[:20], 1):
            title = book.get('title', '')[:40]
            price = book.get('price', 0)
            author = book.get('author', '')[:15]
            print(f"{i:2d}. {title:<40} ¥{price:>8.2f}  {author}")

        return filename


def main():
    crawler = KongfzCrawler()

    try:
        crawler.crawl()
        crawler.save_to_excel()
    except KeyboardInterrupt:
        print("\n用户中断，保存已获取的数据...")
        if crawler.books:
            crawler.save_to_excel()
    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
        if crawler.books:
            crawler.save_to_excel()


if __name__ == "__main__":
    main()
