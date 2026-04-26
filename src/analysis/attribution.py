"""
归因分析模块
4层漏斗分析（曝光→点击→加购→支付）
计算各渠道ROI，识别高价值渠道与转化瓶颈
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, timedelta
import os


class FunnelAnalyzer:
    """漏斗分析器"""
    
    def __init__(self, orders_df, ad_exposure_df, cart_df):
        self.orders = orders_df
        self.ad_exposure = ad_exposure_df
        self.cart = cart_df
    
    def build_funnel(self):
        """构建4层漏斗"""
        print("\n构建转化漏斗...")
        
        # 第一层：曝光
        exposure = self.ad_exposure.groupby('channel').agg({
            'impression': 'sum',
            'click': 'sum',
            'cost': 'sum'
        }).reset_index()
        exposure.columns = ['channel', 'impressions', 'clicks', 'ad_cost']
        
        # 第二层：点击
        clicks = self.ad_exposure.groupby('channel')['click'].sum().reset_index()
        clicks.columns = ['channel', 'clicks']
        
        # 第三层：加购
        cart = self.cart.groupby('user_id').size().reset_index()
        cart.columns = ['user_id', 'cart_count']
        cart_adds = len(self.cart)
        
        # 第四层：支付
        paid = self.orders[self.orders['order_status'] == '已完成']
        payments = paid.groupby('channel').agg({
            'order_id': 'count',
            'final_amount': 'sum'
        }).reset_index()
        payments.columns = ['channel', 'orders', 'gmv']
        
        # 合并漏斗数据
        funnel = exposure.merge(clicks, on='channel', how='left')
        funnel = funnel.merge(payments, on='channel', how='left')
        funnel = funnel.fillna(0)
        
        # 计算转化率
        funnel['ctr'] = (funnel['clicks'] / funnel['impressions'] * 100).round(2)
        funnel['cvr_click_to_order'] = (funnel['orders'] / funnel['clicks'] * 100).round(2)
        funnel['orders'] = funnel['orders'].astype(int)
        
        # 计算ROI
        funnel['roi'] = (funnel['gmv'] / funnel['ad_cost'].replace(0, np.nan) * 100).round(2)
        funnel['cpa'] = (funnel['ad_cost'] / funnel['orders'].replace(0, np.nan)).round(2)
        funnel['cpc'] = (funnel['ad_cost'] / funnel['clicks'].replace(0, np.nan)).round(2)
        
        # 排序
        funnel = funnel.sort_values('gmv', ascending=False)
        
        print(f"  漏斗构建完成: {len(funnel)} 个渠道")
        return funnel
    
    def calculate_channel_attribution(self):
        """计算渠道归因"""
        print("\n计算渠道归因...")
        
        # 按渠道汇总
        attribution = self.orders[self.orders['order_status'] == '已完成'].groupby('channel').agg({
            'order_id': 'count',
            'final_amount': 'sum',
            'original_price': 'sum',
            'coupon_discount': 'sum',
            'quantity': 'sum'
        }).reset_index()
        
        attribution.columns = ['channel', 'orders', 'gmv', 'gross_sales', 'coupon_usage']
        
        # 获取广告成本
        ad_cost = self.ad_exposure.groupby('channel')['cost'].sum().reset_index()
        ad_cost.columns = ['channel', 'ad_cost']
        
        attribution = attribution.merge(ad_cost, on='channel', how='left')
        attribution['ad_cost'] = attribution['ad_cost'].fillna(0)
        
        # 计算关键指标
        attribution['arpu'] = (attribution['gmv'] / attribution['orders']).round(2)
        attribution['roi'] = ((attribution['gmv'] - attribution['ad_cost']) / attribution['ad_cost'] * 100).round(2)
        attribution['roas'] = (attribution['gmv'] / attribution['ad_cost'].replace(0, np.nan)).round(2)
        attribution['cpa'] = (attribution['ad_cost'] / attribution['orders']).round(2)
        attribution['conversion_rate'] = (attribution['orders'] / 
            self.ad_exposure.groupby('channel')['impression'].sum().reindex(attribution['channel']).values * 100).round(2)
        
        # 排序
        attribution = attribution.sort_values('gmv', ascending=False)
        
        return attribution
    
    def identify_bottlenecks(self, funnel):
        """识别转化瓶颈"""
        print("\n识别转化瓶颈...")
        
        bottlenecks = []
        
        # 检查各层转化率
        for _, row in funnel.iterrows():
            channel = row['channel']
            
            # 曝光->点击 转化率低
            if row['ctr'] < 2:
                bottlenecks.append({
                    'channel': channel,
                    'stage': '曝光→点击',
                    'issue': f'点击率过低 ({row["ctr"]}%)',
                    'severity': '高' if row['ctr'] < 1 else '中',
                    'recommendation': '优化广告创意和定向人群'
                })
            
            # 点击->订单 转化率低
            if row['cvr_click_to_order'] < 5:
                bottlenecks.append({
                    'channel': channel,
                    'stage': '点击→支付',
                    'issue': f'转化率过低 ({row["cvr_click_to_order"]}%)',
                    'severity': '高' if row['cvr_click_to_order'] < 2 else '中',
                    'recommendation': '优化落地页和促销策略'
                })
            
            # ROI为负
            if row['roi'] < 0:
                bottlenecks.append({
                    'channel': channel,
                    'stage': '整体',
                    'issue': f'ROI为负 ({row["roi"]}%)',
                    'severity': '高',
                    'recommendation': '立即优化投放策略或暂停投放'
                })
            
            # CPA过高
            if row['cpa'] > 200:
                bottlenecks.append({
                    'channel': channel,
                    'stage': '整体',
                    'issue': f'获客成本过高 (¥{row["cpa"]})',
                    'severity': '中',
                    'recommendation': '优化投放人群和出价策略'
                })
        
        return pd.DataFrame(bottlenecks)
    
    def generate_funnel_report(self, funnel, attribution, bottlenecks):
        """生成漏斗分析报告"""
        print("\n生成漏斗分析报告...")
        
        report = {
            'funnel': funnel,
            'attribution': attribution,
            'bottlenecks': bottlenecks,
            'summary': {
                'total_impressions': int(funnel['impressions'].sum()),
                'total_clicks': int(funnel['clicks'].sum()),
                'total_orders': int(funnel['orders'].sum()),
                'total_gmv': round(funnel['gmv'].sum(), 2),
                'total_ad_cost': round(funnel['ad_cost'].sum(), 2),
                'overall_ctr': round(funnel['clicks'].sum() / funnel['impressions'].sum() * 100, 2),
                'overall_cvr': round(funnel['orders'].sum() / funnel['clicks'].sum() * 100, 2),
                'overall_roi': round((funnel['gmv'].sum() - funnel['ad_cost'].sum()) / 
                                     funnel['ad_cost'].sum() * 100, 2)
            }
        }
        
        return report
    
    def visualize_funnel(self, funnel, output_dir):
        """可视化漏斗"""
        print("\n生成漏斗可视化...")
        
        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
        plt.rcParams['axes.unicode_minus'] = False
        
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        
        # 1. 渠道GMV对比
        ax1 = axes[0, 0]
        funnel_sorted = funnel.sort_values('gmv', ascending=True)
        colors = plt.cm.RdYlGn(np.linspace(0.3, 0.9, len(funnel_sorted)))
        ax1.barh(funnel_sorted['channel'], funnel_sorted['gmv'], color=colors)
        ax1.set_xlabel('GMV (¥)')
        ax1.set_title('各渠道GMV对比', fontsize=12, fontweight='bold')
        for i, v in enumerate(funnel_sorted['gmv']):
            ax1.text(v + 1000, i, f'¥{v:,.0f}', va='center', fontsize=9)
        
        # 2. ROI对比
        ax2 = axes[0, 1]
        funnel_roi = funnel[funnel['ad_cost'] > 0].sort_values('roi', ascending=True)
        colors = ['#e74c3c' if x < 0 else '#2ecc71' for x in funnel_roi['roi']]
        ax2.barh(funnel_roi['channel'], funnel_roi['roi'], color=colors)
        ax2.set_xlabel('ROI (%)')
        ax2.set_title('各渠道ROI对比', fontsize=12, fontweight='bold')
        ax2.axvline(x=0, color='black', linestyle='--', alpha=0.5)
        
        # 3. 转化漏斗
        ax3 = axes[1, 0]
        stages = ['曝光', '点击', '加购', '支付']
        counts = [
            funnel['impressions'].sum(),
            funnel['clicks'].sum(),
            len(self.cart),
            funnel['orders'].sum()
        ]
        colors = ['#3498db', '#9b59b6', '#e67e22', '#2ecc71']
        bars = ax3.bar(stages, counts, color=colors)
        ax3.set_ylabel('数量')
        ax3.set_title('整体转化漏斗', fontsize=12, fontweight='bold')
        for bar, count in zip(bars, counts):
            ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1000,
                    f'{count:,}', ha='center', fontsize=10)
        
        # 4. 转化率趋势
        ax4 = axes[1, 1]
        conversion_rates = []
        stage_names = ['曝光→点击', '点击→加购', '加购→支付']
        rates = [
            counts[1] / counts[0] * 100,
            counts[2] / counts[1] * 100,
            counts[3] / counts[2] * 100
        ]
        ax4.bar(stage_names, rates, color=['#3498db', '#e67e22', '#2ecc71'])
        ax4.set_ylabel('转化率 (%)')
        ax4.set_title('各阶段转化率', fontsize=12, fontweight='bold')
        for i, rate in enumerate(rates):
            ax4.text(i, rate + 0.5, f'{rate:.1f}%', ha='center', fontsize=10)
        
        plt.tight_layout()
        
        # 保存图表
        chart_path = os.path.join(output_dir, 'funnel_analysis.png')
        plt.savefig(chart_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"  漏斗图表已保存: {chart_path}")
        return chart_path


def run_attribution_analysis(orders_df, ad_exposure_df, cart_df, output_dir):
    """运行归因分析的便捷函数"""
    
    analyzer = FunnelAnalyzer(orders_df, ad_exposure_df, cart_df)
    
    # 构建漏斗
    funnel = analyzer.build_funnel()
    
    # 计算渠道归因
    attribution = analyzer.calculate_channel_attribution()
    
    # 识别瓶颈
    bottlenecks = analyzer.identify_bottlenecks(funnel)
    
    # 生成报告
    report = analyzer.generate_funnel_report(funnel, attribution, bottlenecks)
    
    # 可视化
    chart_path = analyzer.visualize_funnel(funnel, output_dir)
    
    return report, chart_path


if __name__ == '__main__':
    # 测试
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))
    
    from data.data_generator import generate_all_data
    from data.database import build_database
    
    output_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = generate_all_data(output_dir)
    
    report, chart_path = run_attribution_analysis(
        data['orders'],
        data['ad_exposure'],
        data['cart'],
        os.path.join(output_dir, 'output')
    )
    
    print("\n=== 漏斗摘要 ===")
    print(report['summary'])
    
    print("\n=== 渠道归因 ===")
    print(report['attribution'][['channel', 'gmv', 'roi', 'cpa']])
    
    print("\n=== 转化瓶颈 ===")
    print(report['bottlenecks'])