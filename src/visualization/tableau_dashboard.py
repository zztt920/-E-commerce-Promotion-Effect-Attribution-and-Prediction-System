"""
可视化模块
Tableau交互式看板数据输出
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os
from datetime import datetime, timedelta


class TableauVisualizer:
    """Tableau可视化数据生成器"""
    
    def __init__(self, orders_df, users_df, ad_exposure_df, cart_df):
        self.orders = orders_df
        self.users = users_df
        self.ad_exposure = ad_exposure_df
        self.cart = cart_df
    
    def prepare_dashboard_data(self):
        """准备看板数据"""
        print("\n准备Tableau看板数据...")
        
        # 1. 时间维度表
        dates = pd.date_range(
            start=self.orders['order_date'].min(),
            end=self.orders['order_date'].max(),
            freq='D'
        )
        time_dim = pd.DataFrame({
            'date': dates,
            'year': dates.year,
            'month': dates.month,
            'week': dates.isocalendar().week,
            'dayofweek': dates.dayofweek,
            'day_name': dates.strftime('%A'),
            'is_weekend': dates.dayofweek.isin([5, 6]),
            'is_month_start': dates.is_month_start,
            'is_month_end': dates.is_month_end,
            'quarter': dates.quarter
        })
        
        # 2. 渠道绩效表
        channel_perf = self.orders[self.orders['order_status'] == '已完成'].groupby('channel').agg({
            'order_id': 'count',
            'final_amount': ['sum', 'mean'],
            'quantity': 'sum',
            'coupon_discount': 'sum'
        }).reset_index()
        channel_perf.columns = ['channel', 'order_count', 'gmv', 'avg_order_value', 
                               'total_quantity', 'coupon_discount']
        
        # 获取广告成本
        ad_cost = self.ad_exposure.groupby('channel')['cost'].sum().reset_index()
        ad_cost.columns = ['channel', 'ad_cost']
        
        channel_perf = channel_perf.merge(ad_cost, on='channel', how='left')
        channel_perf['ad_cost'] = channel_perf['ad_cost'].fillna(0)
        channel_perf['roi'] = ((channel_perf['gmv'] - channel_perf['ad_cost']) / 
                              channel_perf['ad_cost'].replace(0, np.nan) * 100).round(2)
        
        # 3. 用户群体表
        user_segment = self.users.groupby('segment').agg({
            'user_id': 'count',
            'total_orders': 'mean',
            'avg_order_value': 'mean'
        }).reset_index()
        user_segment.columns = ['segment', 'user_count', 'avg_orders', 'avg_order_value']
        
        # 4. 产品类别表
        product_perf = self.orders[self.orders['order_status'] == '已完成'].groupby('product_category').agg({
            'order_id': 'count',
            'final_amount': ['sum', 'mean'],
            'quantity': 'sum'
        }).reset_index()
        product_perf.columns = ['product_category', 'order_count', 'gmv', 
                               'avg_order_value', 'total_quantity']
        
        # 5. 日度趋势表
        daily_trend = self.orders[self.orders['order_status'] == '已完成'].groupby(
            self.orders['order_date'].dt.date
        ).agg({
            'order_id': 'count',
            'final_amount': 'sum',
            'quantity': 'sum'
        }).reset_index()
        daily_trend.columns = ['date', 'order_count', 'gmv', 'quantity']
        daily_trend['date'] = pd.to_datetime(daily_trend['date'])
        
        # 6. 促销期vs非促销期
        promo_compare = self.orders.groupby('is_promo_period').agg({
            'order_id': 'count',
            'final_amount': ['sum', 'mean'],
            'coupon_discount': 'sum'
        }).reset_index()
        promo_compare.columns = ['is_promo_period', 'order_count', 'gmv', 'avg_order_value', 'coupon_discount']
        promo_compare['is_promo_period'] = promo_compare['is_promo_period'].map({True: '促销期', False: '普通期'})
        
        # 7. 漏斗数据
        funnel_data = pd.DataFrame({
            'stage': ['曝光', '点击', '加购', '支付'],
            'count': [
                self.ad_exposure['impression'].sum(),
                self.ad_exposure['click'].sum(),
                len(self.cart),
                len(self.orders[self.orders['order_status'] == '已完成'])
            ]
        })
        funnel_data['conversion_rate'] = (funnel_data['count'] / funnel_data['count'].shift(1) * 100).round(2)
        
        return {
            'time_dim': time_dim,
            'channel_perf': channel_perf,
            'user_segment': user_segment,
            'product_perf': product_perf,
            'daily_trend': daily_trend,
            'promo_compare': promo_compare,
            'funnel_data': funnel_data
        }
    
    def export_tableau_data(self, dashboard_data, output_dir):
        """导出Tableau数据源"""
        print("\n导出Tableau数据源...")
        
        # 合并所有数据为一个宽表
        tableau_data = self.orders.copy()
        tableau_data = tableau_data.merge(self.users, on='user_id', how='left')
        
        # 添加日期特征
        tableau_data['order_year'] = tableau_data['order_date'].dt.year
        tableau_data['order_month'] = tableau_data['order_date'].dt.month
        tableau_data['order_week'] = tableau_data['order_date'].dt.isocalendar().week
        tableau_data['order_dayofweek'] = tableau_data['order_date'].dt.dayofweek
        tableau_data['order_quarter'] = tableau_data['order_date'].dt.quarter
        
        # 添加渠道成本
        ad_cost = self.ad_exposure.groupby('channel')['cost'].sum().reset_index()
        ad_cost.columns = ['channel', 'channel_cost']
        tableau_data = tableau_data.merge(ad_cost, on='channel', how='left')
        
        # 保存主数据源
        main_path = os.path.join(output_dir, 'tableau_datasource.csv')
        tableau_data.to_csv(main_path, index=False, encoding='utf-8-sig')
        print(f"  主数据源: {main_path}")
        
        # 保存各维度表
        for name, df in dashboard_data.items():
            path = os.path.join(output_dir, f'tableau_{name}.csv')
            df.to_csv(path, index=False, encoding='utf-8-sig')
            print(f"  {name}: {path}")
        
        return main_path
    
    def create_dashboard_charts(self, dashboard_data, output_dir):
        """创建看板图表"""
        print("\n生成看板图表...")
        
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
        plt.rcParams['axes.unicode_minus'] = False
        
        # 1. GMV趋势图
        fig, ax = plt.subplots(figsize=(12, 6))
        daily = dashboard_data['daily_trend']
        ax.plot(daily['date'], daily['gmv'], 'b-', linewidth=1.5)
        ax.fill_between(daily['date'], daily['gmv'], alpha=0.3)
        ax.set_xlabel('日期')
        ax.set_ylabel('GMV (¥)')
        ax.set_title('日度GMV趋势', fontsize=14, fontweight='bold')
        ax.tick_params(axis='x', rotation=45)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, 'chart_daily_gmv.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # 2. 渠道对比图
        fig, ax = plt.subplots(figsize=(12, 6))
        channel = dashboard_data['channel_perf'].sort_values('gmv', ascending=True)
        colors = plt.cm.viridis(np.linspace(0.2, 0.8, len(channel)))
        ax.barh(channel['channel'], channel['gmv'], color=colors)
        ax.set_xlabel('GMV (¥)')
        ax.set_title('各渠道GMV对比', fontsize=14, fontweight='bold')
        for i, v in enumerate(channel['gmv']):
            ax.text(v + 1000, i, f'¥{v:,.0f}', va='center', fontsize=9)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, 'chart_channel_gmv.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # 3. 用户群体分布
        fig, ax = plt.subplots(figsize=(10, 10))
        user_seg = dashboard_data['user_segment']
        colors = ['#e74c3c', '#3498db', '#2ecc71', '#f39c12', '#9b59b6']
        wedges, texts, autotexts = ax.pie(
            user_seg['user_count'], 
            labels=user_seg['segment'],
            autopct='%1.1f%%',
            colors=colors[:len(user_seg)],
            explode=[0.05] * len(user_seg)
        )
        ax.set_title('用户群体分布', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, 'chart_user_segment.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # 4. 产品类别表现
        fig, ax = plt.subplots(figsize=(12, 6))
        product = dashboard_data['product_perf'].sort_values('gmv', ascending=True)
        ax.barh(product['product_category'], product['gmv'], color='#3498db')
        ax.set_xlabel('GMV (¥)')
        ax.set_title('产品类别GMV', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, 'chart_product_category.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # 5. 促销期对比
        fig, ax = plt.subplots(figsize=(8, 6))
        promo = dashboard_data['promo_compare']
        x = range(len(promo))
        ax.bar(x, promo['gmv'], color=['#e74c3c', '#3498db'])
        ax.set_xticks(x)
        ax.set_xticklabels(promo['is_promo_period'])
        ax.set_ylabel('GMV (¥)')
        ax.set_title('促销期vs普通期', fontsize=14, fontweight='bold')
        for i, v in enumerate(promo['gmv']):
            ax.text(i, v + 5000, f'¥{v:,.0f}', ha='center', fontsize=10)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, 'chart_promo_compare.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # 6. 转化漏斗
        fig, ax = plt.subplots(figsize=(10, 8))
        funnel = dashboard_data['funnel_data']
        colors = ['#3498db', '#9b59b6', '#e67e22', '#2ecc71']
        bars = ax.bar(funnel['stage'], funnel['count'], color=colors)
        ax.set_ylabel('数量')
        ax.set_title('转化漏斗', fontsize=14, fontweight='bold')
        for bar, count in zip(bars, funnel['count']):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1000,
                   f'{count:,}', ha='center', fontsize=10)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, 'chart_funnel.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"  看板图表已保存到: {output_dir}")


def prepare_tableau_data(orders_df, users_df, ad_exposure_df, cart_df, output_dir):
    """准备Tableau数据的便捷函数"""
    
    visualizer = TableauVisualizer(orders_df, users_df, ad_exposure_df, cart_df)
    
    # 准备数据
    dashboard_data = visualizer.prepare_dashboard_data()
    
    # 导出数据
    main_path = visualizer.export_tableau_data(dashboard_data, output_dir)
    
    # 生成图表
    visualizer.create_dashboard_charts(dashboard_data, output_dir)
    
    return dashboard_data


if __name__ == '__main__':
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))
    
    from data.data_generator import generate_all_data
    
    output_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = generate_all_data(output_dir)
    
    dashboard_data = prepare_tableau_data(
        data['orders'],
        data['users'],
        data['ad_exposure'],
        data['cart'],
        os.path.join(output_dir, 'output')
    )
    
    print("\n=== 渠道绩效 ===")
    print(dashboard_data['channel_perf'][['channel', 'gmv', 'roi']])
    
    print("\n=== 用户群体 ===")
    print(dashboard_data['user_segment'])
    
    print("\n=== 漏斗数据 ===")
    print(dashboard_data['funnel_data'])