#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
孔夫子旧书网爬虫 - 最终优化版
爬取书籍信息：书名、书号、出版社、作者、价格等
"""

import time
import random
import re
import json
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlencode, quote
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import pandas as pd


class KongfzCrawlerFinal:
    def __init__(self):
        self.ua = UserAgent()
        self.session = requests.Session()
        self.base_url = "https://www.kongfz.com"
        self.books = []
        self.seen_urls = set()
        self.seen_titles = set()

    def get_headers(self):
        return {
            "User-Agent": self.ua.random,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }

    def fetch(self, url, timeout=20):
        """请求页面"""
        try:
            time.sleep(random.uniform(0.3, 1.2))
            response = self.session.get(url, headers=self.get_headers(), timeout=timeout)
            response.encoding = 'utf-8'
            return response
        except Exception as e:
            print(f"请求失败 {url[:60]}: {e}")
            return None

    def extract_book_info(self, soup, url=''):
        """从soup中提取书籍信息"""
        book = {
            'url': url,
            'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'title': '',
            'author': '',
            'publisher': '',
            'price': 0.0,
            'isbn': '',
            'publish_date': '',
            'seller': '',
            'condition': '',
            'binding': '',
            'pages': '',
            'source': '',
        }

        # 获取标题
        title_elem = soup.find(['h1', 'h2'], class_=re.compile(r'title|name', re.I))
        if title_elem:
            book['title'] = title_elem.get_text(strip=True)
        else:
            title_tag = soup.title
            if title_tag:
                title_text = title_tag.get_text(strip=True)
                book['title'] = title_text.split(' - ')[0].split('|')[0].split('【')[0].strip()

        # 获取页面所有文本
        all_text = soup.get_text(separator='\n', strip=True)

        # 提取价格
        price_matches = re.findall(r'[¥￥]\s*(\d+(?:\.\d{1,2})?)', all_text)
        if price_matches:
            prices = [float(p) for p in price_matches if 0 < float(p) < 1000000]
            if prices:
                book['price'] = min(prices)

        # 提取ISBN
        isbn_match = re.search(r'ISBN[：:\s]*([\dX\-]{10,20})', all_text, re.I)
        if isbn_match:
            book['isbn'] = isbn_match.group(1).strip()

        # 提取作者
        author_patterns = [
            r'作者[：:\s]*([^\n\r]{1,50}?)(?:\s{2,}|\n|出版社|出版|ISBN|开本|装帧)',
            r'作\s*者[：:\s]*([^\n\r]{1,40})',
        ]
        for pattern in author_patterns:
            author_match = re.search(pattern, all_text)
            if author_match and len(author_match.group(1).strip()) < 50:
                book['author'] = author_match.group(1).strip()
                break

        # 提取出版社
        pub_patterns = [
            r'出版社[：:\s]*([^\n\r]{1,50}?)(?:\s{2,}|\n|出版时间|ISBN|作者|开本|装帧)',
            r'出版\s*社[：:\s]*([^\n\r]{1,40})',
        ]
        for pattern in pub_patterns:
            pub_match = re.search(pattern, all_text)
            if pub_match and len(pub_match.group(1).strip()) < 60:
                book['publisher'] = pub_match.group(1).strip()
                break

        # 提取出版时间
        date_patterns = [
            r'(?:出版时间|出版日期|出版年)[：:\s]*([^\n\r]{1,20}?)(?:\s{2,}|\n|出版社|ISBN|作者|开本|装帧)',
            r'(?:版次|版本)[：:\s]*([^\n\r]{1,20})',
        ]
        for pattern in date_patterns:
            date_match = re.search(pattern, all_text)
            if date_match:
                book['publish_date'] = date_match.group(1).strip()
                break

        # 提取品相
        condition_match = re.search(r'(?:品相|品相描述)[：:\s]*([^\n\r]{1,30})', all_text)
        if condition_match:
            book['condition'] = condition_match.group(1).strip()

        # 提取装帧
        binding_match = re.search(r'(?:装帧|装订)[：:\s]*([^\n\r]{1,20})', all_text)
        if binding_match:
            book['binding'] = binding_match.group(1).strip()

        # 提取卖家
        seller_match = re.search(r'(?:店铺|卖家|书店|店主)[：:\s]*([^\n\r]{1,30})', all_text)
        if seller_match:
            book['seller'] = seller_match.group(1).strip()

        # 从表格中提取信息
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
                    elif '品相' in key and not book['condition']:
                        book['condition'] = value
                    elif '装帧' in key and not book['binding']:
                        book['binding'] = value

        return book

    def crawl_book_detail(self, book_url, source=''):
        """爬取单本书详情"""
        try:
            if book_url in self.seen_urls:
                return None

            resp = self.fetch(book_url)
            if not resp or resp.status_code != 200:
                return None

            soup = BeautifulSoup(resp.text, 'lxml')
            book = self.extract_book_info(soup, book_url)
            book['source'] = source

            if book['title']:
                # 去重
                title_key = book['title'][:30].lower()
                if title_key in self.seen_titles:
                    return None
                self.seen_titles.add(title_key)
                self.seen_urls.add(book_url)
                return book

            return None

        except Exception as e:
            return None

    def crawl_search_page(self, keyword, page=1, max_books=20):
        """爬取搜索页面"""
        books = []
        try:
            params = {'key': keyword, 'page': page}
            url = f"https://search.kongfz.com/productResult?{urlencode(params)}"
            resp = self.fetch(url)
            if not resp or resp.status_code != 200:
                return books

            soup = BeautifulSoup(resp.text, 'lxml')

            # 收集书籍链接
            book_links = []
            for link in soup.find_all('a', href=True):
                href = link['href']
                if '/product/' in href or '/book/' in href:
                    if not href.startswith('http'):
                        book_url = urljoin(self.base_url, href)
                    else:
                        book_url = href
                    if book_url not in self.seen_urls:
                        book_links.append(book_url)

            book_links = list(set(book_links))[:max_books]

            for book_url in book_links:
                book = self.crawl_book_detail(book_url, source=f"搜索:{keyword}")
                if book:
                    books.append(book)
                    self.books.append(book)
                    print(f"[{len(self.books)}] {book['title'][:35]:<35} ¥{book['price']:>8.2f}")

                    if len(self.books) >= 1000:
                        break

        except Exception as e:
            print(f"搜索页面出错: {e}")

        return books

    def crawl_home_and_category(self):
        """从首页和分类页爬取"""
        print("\n从首页和分类页获取书籍...")

        urls = [
            "https://www.kongfz.com/",
            "https://book.kongfz.com/",
        ]

        for url in urls:
            try:
                resp = self.fetch(url)
                if resp and resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, 'lxml')

                    book_links = []
                    for link in soup.find_all('a', href=True):
                        href = link['href']
                        if '/product/' in href or '/book/' in href:
                            if not href.startswith('http'):
                                book_url = urljoin(self.base_url, href)
                            else:
                                book_url = href
                            if book_url not in self.seen_urls:
                                book_links.append(book_url)

                    book_links = list(set(book_links))[:50]
                    print(f"在 {url} 找到 {len(book_links)} 个书籍链接")

                    for book_url in book_links:
                        book = self.crawl_book_detail(book_url, source="分类页")
                        if book:
                            print(f"[{len(self.books)}] {book['title'][:35]:<35} ¥{book['price']:>8.2f}")

                            if len(self.books) >= 1000:
                                return

            except Exception as e:
                print(f"访问出错: {e}")
                continue

    def crawl(self):
        """主爬取流程"""
        print("=" * 70)
        print("孔夫子旧书网爬虫")
        print("=" * 70)

        # 1. 从首页和分类页开始
        self.crawl_home_and_category()

        if len(self.books) >= 1000:
            return self.books

        # 2. 搜索热门关键词
        keywords = [
            # 古典文学
            '红楼梦', '三国演义', '西游记', '水浒传', '金瓶梅', '儒林外史',
            '聊斋志异', '封神演义', '东周列国志', '镜花缘',
            # 现当代文学
            '鲁迅', '茅盾', '巴金', '老舍', '曹禺', '沈从文', '钱钟书',
            '围城', '边城', '家春秋', '骆驼祥子', '雷雨',
            # 武侠小说
            '金庸', '古龙', '梁羽生', '射雕英雄传', '天龙八部', '鹿鼎记',
            '神雕侠侣', '笑傲江湖', '倚天屠龙记', '楚留香', '陆小凤',
            # 历史
            '史记', '资治通鉴', '汉书', '后汉书', '三国志',
            '中国通史', '二十四史', '春秋', '左传', '战国策',
            # 哲学思想
            '论语', '孟子', '老子', '庄子', '荀子', '韩非子', '墨子',
            '道德经', '周易', '四书五经',
            # 诗词
            '唐诗三百首', '宋词三百首', '元曲三百首', '全唐诗', '全宋词',
            '李白', '杜甫', '苏轼', '辛弃疾', '李清照',
            # 民国/古籍
            '民国', '清代', '明代', '宋元', '线装书', '古籍', '善本',
            '刻本', '抄本', '稿本', '影印本', '套印本',
            # 收藏
            '签名本', '初版本', '毛边本', '精装本', '平装本',
            '创刊号', '号外', '报纸', '期刊', '杂志',
            # 其他
            '毛泽东选集', '资本论', '三体', '百年孤独', '诺贝尔文学奖',
        ]

        for keyword in keywords:
            if len(self.books) >= 1000:
                break

            print(f"\n--- 搜索: {keyword} ---")
            for page in range(1, 3):
                if len(self.books) >= 1000:
                    break
                self.crawl_search_page(keyword, page=page, max_books=15)

        print(f"\n{'='*70}")
        print(f"爬取完成！共获取 {len(self.books)} 本书籍")
        print(f"{'='*70}")

        return self.books

    def save(self, filename=None):
        """保存数据"""
        if not self.books:
            print("没有数据可保存")
            return None

        if not filename:
            filename = f"kongfz_books_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

        df = pd.DataFrame(self.books)

        # 按价格从高到低排序
        if 'price' in df.columns:
            df = df.sort_values('price', ascending=False)

        # 添加序号
        df.insert(0, '序号', range(1, len(df) + 1))

        # 重新排列列并命名
        column_map = {
            '序号': '序号',
            'title': '书名',
            'author': '作者',
            'publisher': '出版社',
            'price': '价格(元)',
            'isbn': 'ISBN',
            'publish_date': '出版时间',
            'seller': '卖家',
            'condition': '品相',
            'binding': '装帧',
            'source': '来源',
            'url': '链接',
            'crawl_time': '爬取时间',
        }

        # 只保留存在的列
        existing_columns = [col for col in column_map.keys() if col in df.columns or col == '序号']
        df = df[[col for col in column_map.keys() if col in df.columns]]
        df = df.rename(columns=column_map)

        # 保存Excel
        df.to_excel(filename, index=False, engine='openpyxl')
        print(f"\nExcel已保存: {filename}")

        # 保存JSON
        json_file = filename.replace('.xlsx', '.json')
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(self.books, f, ensure_ascii=False, indent=2)
        print(f"JSON已保存: {json_file}")

        # 打印统计
        print("\n" + "="*70)
        print("数据统计")
        print("="*70)
        print(f"总书籍数: {len(self.books)}")
        prices = [b['price'] for b in self.books if b['price'] > 0]
        if prices:
            print(f"平均价格: {sum(prices)/len(prices):.2f} 元")
            print(f"最高价格: {max(prices):.2f} 元")
            print(f"最低价格: {min(prices):.2f} 元")
        print("="*70)

        # 打印前30条
        print("\n前30条数据:")
        print("-"*70)
        for i, book in enumerate(self.books[:30], 1):
            title = book.get('title', '')[:40]
            price = book.get('price', 0)
            author = book.get('author', '')[:12]
            publisher = book.get('publisher', '')[:15]
            print(f"{i:2d}. {title:<40} ¥{price:>8.2f} | {author:<12} | {publisher}")

        return filename


def main():
    crawler = KongfzCrawlerFinal()

    try:
        crawler.crawl()
        crawler.save()
    except KeyboardInterrupt:
        print("\n\n用户中断，正在保存已获取的数据...")
        if crawler.books:
            crawler.save()
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
        if crawler.books:
            print("\n正在保存已获取的数据...")
            crawler.save()


if __name__ == "__main__":
    main()
