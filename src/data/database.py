"""
SQL数据库模块
构建用户-订单-渠道关联宽表
"""

import pandas as pd
import sqlite3
import os
from datetime import datetime


class EcommerceDB:
    """电商数据库类"""
    
    def __init__(self, db_path=':memory:'):
        """初始化数据库连接"""
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
    
    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
    
    def create_tables(self):
        """创建数据库表"""
        print("创建数据库表...")
        
        # 用户表
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                segment TEXT,
                registration_date DATETIME,
                age INTEGER,
                gender TEXT,
                city_level TEXT,
                total_orders INTEGER,
                avg_order_value REAL
            )
        ''')
        
        # 订单表
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                user_id TEXT,
                order_date DATETIME,
                channel TEXT,
                product_category TEXT,
                original_price REAL,
                sale_price REAL,
                coupon_discount REAL,
                final_amount REAL,
                quantity INTEGER,
                payment_method TEXT,
                order_status TEXT,
                is_promo_period INTEGER,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        # 广告曝光表
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS ad_exposure (
                exposure_id TEXT PRIMARY KEY,
                date DATETIME,
                channel TEXT,
                impression INTEGER,
                click INTEGER,
                cost REAL
            )
        ''')
        
        # 加购表
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS cart (
                cart_id TEXT PRIMARY KEY,
                user_id TEXT,
                product_category TEXT,
                add_to_cart_date DATETIME,
                order_id TEXT,
                cart_to_order_conversion INTEGER,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        # 库存表
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS inventory (
                sku_id TEXT PRIMARY KEY,
                product_name TEXT,
                category TEXT,
                cost REAL,
                retail_price REAL,
                stock_quantity INTEGER,
                reorder_point INTEGER,
                last_restock_date DATETIME
            )
        ''')
        
        self.conn.commit()
        print("  数据库表创建完成")
    
    def load_data(self, data_dict):
        """加载数据到数据库"""
        print("加载数据到数据库...")
        
        for table_name, df in data_dict.items():
            df.to_sql(table_name, self.conn, if_exists='replace', index=False)
            print(f"  加载 {table_name}: {len(df)} 条记录")
        
        self.conn.commit()
    
    def create_wide_table(self):
        """构建用户-订单-渠道关联宽表"""
        print("\n构建用户-订单-渠道关联宽表...")
        
        wide_table_sql = '''
            SELECT 
                u.user_id,
                u.segment,
                u.registration_date,
                u.age,
                u.gender,
                u.city_level,
                u.total_orders as user_total_orders,
                u.avg_order_value as user_avg_order_value,
                o.order_id,
                o.order_date,
                o.channel,
                o.product_category,
                o.original_price,
                o.sale_price,
                o.coupon_discount,
                o.final_amount,
                o.quantity,
                o.payment_method,
                o.order_status,
                o.is_promo_period,
                c.cart_to_order_conversion,
                ae.channel_cost,
                ae.channel_impressions,
                ae.channel_clicks
            FROM users u
            LEFT JOIN orders o ON u.user_id = o.user_id
            LEFT JOIN (
                SELECT 
                    user_id,
                    MAX(cart_to_order_conversion) as cart_to_order_conversion
                FROM cart
                GROUP BY user_id
            ) c ON u.user_id = c.user_id
            LEFT JOIN (
                SELECT 
                    channel,
                    SUM(cost) as channel_cost,
                    SUM(impression) as channel_impressions,
                    SUM(click) as channel_clicks
                FROM ad_exposure
                GROUP BY channel
            ) ae ON o.channel = ae.channel
            WHERE o.order_status = '已完成'
        '''
        
        wide_df = pd.read_sql(wide_table_sql, self.conn)
        wide_df.to_sql('user_order_channel_wide', self.conn, if_exists='replace', index=False)
        
        print(f"  宽表构建完成: {len(wide_df)} 条记录")
        return wide_df
    
    def run_analytics_queries(self):
        """运行分析查询"""
        print("\n执行分析查询...")
        
        queries = {
            # 1. 各渠道GMV统计
            'channel_gmv': '''
                SELECT 
                    channel,
                    COUNT(*) as order_count,
                    SUM(final_amount) as gmv,
                    AVG(final_amount) as avg_order_value
                FROM orders
                WHERE order_status = '已完成'
                GROUP BY channel
                ORDER BY gmv DESC
            ''',
            
            # 2. 用户群体分析
            'segment_analysis': '''
                SELECT 
                    u.segment,
                    COUNT(DISTINCT u.user_id) as user_count,
                    COUNT(o.order_id) as order_count,
                    SUM(o.final_amount) as gmv,
                    AVG(o.final_amount) as avg_order_value
                FROM users u
                LEFT JOIN orders o ON u.user_id = o.user_id AND o.order_status = '已完成'
                GROUP BY u.segment
                ORDER BY gmv DESC
            ''',
            
            # 3. 促销期vs非促销期
            'promo_comparison': '''
                SELECT 
                    is_promo_period,
                    COUNT(*) as order_count,
                    SUM(final_amount) as gmv,
                    AVG(final_amount) as avg_order_value
                FROM orders
                WHERE order_status = '已完成'
                GROUP BY is_promo_period
            ''',
            
            # 4. 转化漏斗
            'funnel_stats': '''
                SELECT 
                    '曝光' as stage,
                    SUM(impression) as count
                FROM ad_exposure
                UNION ALL
                SELECT 
                    '点击' as stage,
                    SUM(click) as count
                FROM ad_exposure
                UNION ALL
                SELECT 
                    '加购' as stage,
                    COUNT(*) as count
                FROM cart
                UNION ALL
                SELECT 
                    '支付' as stage,
                    COUNT(*) as count
                FROM orders
                WHERE order_status = '已完成'
            ''',
            
            # 5. 日度GMV趋势
            'daily_gmv': '''
                SELECT 
                    DATE(order_date) as date,
                    COUNT(*) as order_count,
                    SUM(final_amount) as gmv
                FROM orders
                WHERE order_status = '已完成'
                GROUP BY DATE(order_date)
                ORDER BY date
            '''
        }
        
        results = {}
        for name, query in queries.items():
            df = pd.read_sql(query, self.conn)
            results[name] = df
            print(f"  查询 {name}: {len(df)} 条结果")
        
        return results
    
    def export_for_tableau(self, output_path):
        """导出Tableau数据源"""
        print("\n导出Tableau数据源...")
        
        # 导出宽表
        wide_df = pd.read_sql('SELECT * FROM user_order_channel_wide', self.conn)
        wide_df.to_csv(output_path, index=False, encoding='utf-8-sig')
        
        print(f"  Tableau数据源已导出: {output_path}")
        return wide_df


def build_database(data_dict, db_path=None, tableau_path=None):
    """构建数据库的便捷函数"""
    if db_path is None:
        db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 
                               'data', 'ecommerce.db')
    
    # 确保目录存在
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    # 创建数据库
    db = EcommerceDB(db_path)
    db.create_tables()
    db.load_data(data_dict)
    wide_df = db.create_wide_table()
    results = db.run_analytics_queries()
    
    # 导出Tableau数据
    if tableau_path is None:
        tableau_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 
                                    'output', 'tableau_data.csv')
    
    os.makedirs(os.path.dirname(tableau_path), exist_ok=True)
    db.export_for_tableau(tableau_path)
    
    db.close()
    
    return wide_df, results


if __name__ == '__main__':
    # 测试
    from data_generator import generate_all_data
    
    output_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = generate_all_data(output_dir)
    wide_df, results = build_database(data)
    
    print("\n=== 渠道GMV ===")
    print(results['channel_gmv'])
    
    print("\n=== 用户群体分析 ===")
    print(results['segment_analysis'])