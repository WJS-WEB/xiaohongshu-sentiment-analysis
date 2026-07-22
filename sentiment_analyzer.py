#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
舆情分析模块
对爬取的评论数据进行情感分析和统计
"""

import re

import jieba
import jieba.analyse
import pandas as pd


class SentimentAnalyzer:
    REQUIRED_COLUMNS = ('用户名', '评论内容', '发布时间', '点赞数')

    def __init__(self, csv_file=None, dataframe=None):
        """初始化分析器"""
        self.csv_file = csv_file
        self.df = dataframe.copy() if dataframe is not None else None
        self.analysis_result = {}
        self.last_error = None

    def load_data(self):
        """加载CSV数据"""
        try:
            if self.df is None:
                if not self.csv_file:
                    raise ValueError('未提供 CSV 文件或 DataFrame')
                self.df = pd.read_csv(self.csv_file, encoding='utf-8-sig')
            missing_columns = [column for column in self.REQUIRED_COLUMNS if column not in self.df.columns]
            if missing_columns:
                raise ValueError(f"缺少必要字段: {', '.join(missing_columns)}")
            if self.df.empty:
                raise ValueError('CSV 中没有评论数据')
            self.df = self.df.copy()
            self.df['用户名'] = self.df['用户名'].fillna('').astype(str).str.strip()
            self.df['评论内容'] = self.df['评论内容'].fillna('').astype(str).str.strip()
            self.df['发布时间'] = self.df['发布时间'].fillna('').astype(str).str.strip()
            self.df['点赞数'] = self.df['点赞数'].fillna('赞')
            self.df = self.df[self.df['评论内容'] != ''].reset_index(drop=True)
            if self.df.empty:
                raise ValueError('CSV 中没有有效评论内容')
            print(f"成功加载 {len(self.df)} 条评论数据")
            return True
        except Exception as e:
            self.last_error = str(e)
            print(f"加载数据失败: {e}")
            return False

    def basic_statistics(self):
        """基础统计分析"""
        if self.df is None:
            return None

        lengths = self.df['评论内容'].str.len()
        likes = self.df['点赞数'].apply(self._parse_likes)
        stats = {
            '总评论数': int(len(self.df)),
            '用户数': int(self.df.loc[self.df['用户名'] != '', '用户名'].nunique()),
            '平均评论长度': float(lengths.mean()),
            '最长评论长度': int(lengths.max()),
            '最短评论长度': int(lengths.min()),
            '总点赞数': int(likes.sum()),
            '平均点赞数': float(likes.mean()),
            '最高点赞数': int(likes.max()),
        }

        self.analysis_result['基础统计'] = stats
        return stats

    def _parse_likes(self, like_str):
        """解析点赞数"""
        if pd.isna(like_str):
            return 0
        text = str(like_str).strip().lower().replace(',', '')
        if not text or text == '赞':
            return 0
        match = re.search(r'(\d+(?:\.\d+)?)\s*(万|千|w|k)?', text)
        if not match:
            return 0
        value = float(match.group(1))
        multiplier = {'万': 10000, 'w': 10000, '千': 1000, 'k': 1000}.get(match.group(2), 1)
        return max(0, int(value * multiplier))

    def sentiment_analysis(self):
        """情感分析"""
        if self.df is None:
            return None

        positive_words = ['好', '棒', '赞', '喜欢', '支持', '优秀', '厉害', '不错', '感谢', '有用', '推荐']
        negative_words = ['差', '烂', '垃圾', '骗', '假', '坑', '失望', '后悔', '不行', '问题', '难用']

        sentiments = []
        for content in self.df['评论内容']:
            content_str = content.lower()

            pos_count = sum(1 for word in positive_words if word in content_str)
            neg_count = sum(1 for word in negative_words if word in content_str)

            if pos_count > neg_count:
                sentiments.append('正面')
            elif neg_count > pos_count:
                sentiments.append('负面')
            else:
                sentiments.append('中性')

        self.df['情感倾向'] = sentiments

        total = len(sentiments)
        positive_count = sentiments.count('正面')
        negative_count = sentiments.count('负面')
        neutral_count = sentiments.count('中性')
        sentiment_stats = {
            '正面评论数': positive_count,
            '负面评论数': negative_count,
            '中性评论数': neutral_count,
            '正面占比': f"{positive_count / total * 100:.1f}%",
            '负面占比': f"{negative_count / total * 100:.1f}%",
            '中性占比': f"{neutral_count / total * 100:.1f}%",
        }

        self.analysis_result['情感分析'] = sentiment_stats
        return sentiment_stats

    def keyword_extraction(self, top_n=20):
        """关键词提取"""
        if self.df is None:
            return None

        all_text = ' '.join(self.df['评论内容'].astype(str))
        keywords = jieba.analyse.extract_tags(all_text, topK=top_n, withWeight=True)
        keyword_list = [{'关键词': word, '权重': float(weight)} for word, weight in keywords]

        self.analysis_result['关键词'] = keyword_list
        return keyword_list

    def hot_comments(self, top_n=10):
        """热门评论分析"""
        if self.df is None:
            return None

        self.df['点赞数值'] = self.df['点赞数'].apply(self._parse_likes)
        hot_df = self.df.nlargest(top_n, '点赞数值')

        hot_comments = []
        for _, row in hot_df.iterrows():
            content = str(row['评论内容'])
            hot_comments.append({
                '用户名': str(row['用户名']),
                '评论内容': content[:100] + '...' if len(content) > 100 else content,
                '点赞数': int(row['点赞数值']),
                '发布时间': str(row['发布时间'])
            })

        self.analysis_result['热门评论'] = hot_comments
        return hot_comments

    def user_activity(self, top_n=10):
        """用户活跃度分析"""
        if self.df is None:
            return None

        user_counts = self.df['用户名'].value_counts().head(top_n)

        active_users = [{'用户名': str(user), '评论数': int(count)} for user, count in user_counts.items()]

        self.analysis_result['活跃用户'] = active_users
        return active_users

    def time_distribution(self):
        """时间分布分析"""
        if self.df is None:
            return None

        time_dist = {'小时内': 0, '天内': 0, '其他': 0}

        for time_str in self.df['发布时间']:
            time_str = str(time_str)
            if '小时' in time_str or '分钟' in time_str:
                time_dist['小时内'] += 1
            elif '天' in time_str or '昨天' in time_str:
                time_dist['天内'] += 1
            else:
                time_dist['其他'] += 1

        self.analysis_result['时间分布'] = time_dist
        return time_dist

    def run_full_analysis(self):
        """运行完整分析"""
        print("开始舆情分析...")

        if not self.load_data():
            return None

        print("1. 基础统计分析...")
        self.basic_statistics()

        print("2. 情感分析...")
        self.sentiment_analysis()

        print("3. 关键词提取...")
        self.keyword_extraction()

        print("4. 热门评论分析...")
        self.hot_comments()

        print("5. 用户活跃度分析...")
        self.user_activity()

        print("6. 时间分布分析...")
        self.time_distribution()

        print("分析完成！")
        return self.analysis_result

    def get_summary(self):
        """生成分析摘要"""
        if not self.analysis_result:
            return "暂无分析结果"

        stats = self.analysis_result.get('基础统计', {})
        sentiment = self.analysis_result.get('情感分析', {})

        summary = f"""
舆情分析摘要：
- 共收集 {stats.get('总评论数', 0)} 条评论，来自 {stats.get('用户数', 0)} 位用户
- 总点赞数 {stats.get('总点赞数', 0)}，平均每条评论获得 {stats.get('平均点赞数', 0):.1f} 个赞
- 情感倾向：正面 {sentiment.get('正面占比', '0%')}，负面 {sentiment.get('负面占比', '0%')}，中性 {sentiment.get('中性占比', '0%')}
"""
        return summary.strip()
