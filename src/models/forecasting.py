"""
时序预测模块
Prophet预测未来30天GMV与订单量
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from prophet import Prophet
import warnings
import os
from datetime import datetime, timedelta

warnings.filterwarnings('ignore')


class GMVForecaster:
    """GMV时序预测器"""
    
    def __init__(self):
        self.model = None
        self.forecast = None
        self.history = None
    
    def prepare_data(self, orders_df):
        """准备Prophet格式数据"""
        print("\n准备时序数据...")
        
        # 按日期聚合GMV和订单量
        daily_data = orders_df[orders_df['order_status'] == '已完成'].groupby(
            orders_df['order_date'].dt.date
        ).agg({
            'order_id': 'count',
            'final_amount': 'sum'
        }).reset_index()
        
        daily_data.columns = ['ds', 'y', 'orders']
        daily_data['ds'] = pd.to_datetime(daily_data['ds'])
        
        # 添加额外特征
        daily_data['dayofweek'] = daily_data['ds'].dt.dayofweek
        daily_data['is_weekend'] = daily_data['dayofweek'].isin([5, 6]).astype(int)
        daily_data['is_month_start'] = daily_data['ds'].dt.is_month_start.astype(int)
        daily_data['is_month_end'] = daily_data['ds'].dt.is_month_end.astype(int)
        
        self.history = daily_data.copy()
        
        print(f"  历史数据: {len(daily_data)} 天")
        print(f"  GMV范围: ¥{daily_data['y'].min():,.0f} - ¥{daily_data['y'].max():,.0f}")
        
        return daily_data
    
    def train(self, daily_data, forecast_days=30):
        """训练Prophet模型"""
        print(f"\n训练Prophet模型 (预测未来{forecast_days}天)...")
        
        # 准备Prophet输入
        prophet_df = daily_data[['ds', 'y']].copy()
        
        # 创建并训练模型
        self.model = Prophet(
            yearly_seasonality=True,
            weekly_seasonality=True,
            daily_seasonality=False,
            seasonality_mode='multiplicative',
            changepoint_prior_scale=0.05,
            interval_width=0.95
        )
        
        # 添加节假日效应（中国电商促销节）
        self.model.add_country_holidays(country_name='CN')
        
        # 训练模型
        self.model.fit(prophet_df)
        
        # 创建未来日期
        future = self.model.make_future_dataframe(periods=forecast_days)
        
        # 预测
        self.forecast = self.model.predict(future)
        
        print(f"  模型训练完成")
        print(f"  预测期间: {self.forecast['ds'].min().date()} - {self.forecast['ds'].max().date()}")
        
        return self.forecast
    
    def get_forecast_summary(self, forecast_days=30):
        """获取预测摘要"""
        # 只取未来预测部分
        future_forecast = self.forecast.tail(forecast_days)
        
        summary = {
            'forecast_period': {
                'start': str(future_forecast['ds'].min().date()),
                'end': str(future_forecast['ds'].max().date())
            },
            'gmv_forecast': {
                'total': round(future_forecast['yhat'].sum(), 2),
                'daily_avg': round(future_forecast['yhat'].mean(), 2),
                'lower_bound': round(future_forecast['yhat_lower'].sum(), 2),
                'upper_bound': round(future_forecast['yhat_upper'].sum(), 2)
            },
            'orders_forecast': {
                'total': int(future_forecast['yhat'].sum() / self.history['y'].sum() * 
                            len(self.history)),
                'daily_avg': int(future_forecast['yhat'].mean() / self.history['y'].mean() * 
                               len(self.history) / len(self.history))
            },
            'trend': '上升' if future_forecast['yhat'].iloc[-1] > future_forecast['yhat'].iloc[0] else '下降',
            'growth_rate': round(
                (future_forecast['yhat'].iloc[-1] - future_forecast['yhat'].iloc[0]) / 
                future_forecast['yhat'].iloc[0] * 100, 2
            )
        }
        
        return summary
    
    def forecast_by_channel(self, orders_df, forecast_days=30):
        """按渠道进行预测"""
        print("\n按渠道进行GMV预测...")
        
        channels = orders_df['channel'].unique()
        channel_forecasts = {}
        
        for channel in channels:
            channel_data = orders_df[
                (orders_df['channel'] == channel) & 
                (orders_df['order_status'] == '已完成')
            ].groupby(
                orders_df['order_date'].dt.date
            )['final_amount'].sum().reset_index()
            
            if len(channel_data) < 10:  # 数据太少跳过
                continue
            
            channel_data.columns = ['ds', 'y']
            channel_data['ds'] = pd.to_datetime(channel_data['ds'])
            
            # 训练模型
            model = Prophet(
                yearly_seasonality=False,
                weekly_seasonality=True,
                daily_seasonality=False,
                seasonality_mode='multiplicative'
            )
            model.fit(channel_data)
            
            # 预测
            future = model.make_future_dataframe(periods=forecast_days)
            forecast = model.predict(future)
            
            future_forecast = forecast.tail(forecast_days)
            
            channel_forecasts[channel] = {
                'forecast_gmv': round(future_forecast['yhat'].sum(), 2),
                'lower_bound': round(future_forecast['yhat_lower'].sum(), 2),
                'upper_bound': round(future_forecast['yhat_upper'].sum(), 2),
                'trend': '上升' if future_forecast['yhat'].iloc[-1] > future_forecast['yhat'].iloc[0] else '下降'
            }
        
        return pd.DataFrame(channel_forecasts).T
    
    def visualize_forecast(self, output_dir):
        """可视化预测结果"""
        print("\n生成预测可视化...")
        
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
        plt.rcParams['axes.unicode_minus'] = False
        
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        
        # 1. GMV历史和预测
        ax1 = axes[0, 0]
        ax1.plot(self.history['ds'], self.history['y'], 'b-', label='历史GMV', alpha=0.7)
        ax1.plot(self.forecast['ds'], self.forecast['yhat'], 'r-', label='预测GMV')
        ax1.fill_between(self.forecast['ds'], 
                        self.forecast['yhat_lower'], 
                        self.forecast['yhat_upper'],
                        color='red', alpha=0.2, label='95%置信区间')
        ax1.set_xlabel('日期')
        ax1.set_ylabel('GMV (¥)')
        ax1.set_title('GMV时序预测', fontsize=12, fontweight='bold')
        ax1.legend()
        ax1.tick_params(axis='x', rotation=45)
        
        # 2. 趋势分解
        ax2 = axes[0, 1]
        ax2.plot(self.forecast['ds'], self.forecast['trend'], 'g-', label='趋势')
        ax2.set_xlabel('日期')
        ax2.set_ylabel('趋势值')
        ax2.set_title('趋势分解', fontsize=12, fontweight='bold')
        ax2.legend()
        ax2.tick_params(axis='x', rotation=45)
        
        # 3. 周内效应
        ax3 = axes[1, 0]
        weekly = self.model.plot_weekly(ax=ax3)
        ax3.set_title('周内效应', fontsize=12, fontweight='bold')
        
        # 4. 年度效应
        ax4 = axes[1, 1]
        yearly = self.model.plot_yearly(ax=ax4)
        ax4.set_title('年度效应', fontsize=12, fontweight='bold')
        
        plt.tight_layout()
        
        # 保存图表
        chart_path = os.path.join(output_dir, 'gmv_forecast.png')
        plt.savefig(chart_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"  预测图表已保存: {chart_path}")
        return chart_path
    
    def export_forecast_results(self, output_dir, forecast_days=30):
        """导出预测结果"""
        print("\n导出预测结果...")
        
        # 未来30天预测
        future_forecast = self.forecast.tail(forecast_days)[
            ['ds', 'yhat', 'yhat_lower', 'yhat_upper', 'trend', 'weekly']
        ].copy()
        
        future_forecast.columns = ['date', 'gmv_forecast', 'gmv_lower', 'gmv_upper', 'trend', 'weekly_effect']
        future_forecast['date'] = future_forecast['date'].dt.strftime('%Y-%m-%d')
        
        # 保存
        output_path = os.path.join(output_dir, 'forecasting_results.csv')
        future_forecast.to_csv(output_path, index=False, encoding='utf-8-sig')
        
        print(f"  预测结果已导出: {output_path}")
        
        return future_forecast


def run_forecasting(orders_df, output_dir, forecast_days=30):
    """运行时序预测的便捷函数"""
    
    forecaster = GMVForecaster()
    
    # 准备数据
    daily_data = forecaster.prepare_data(orders_df)
    
    # 训练模型
    forecast = forecaster.train(daily_data, forecast_days)
    
    # 获取摘要
    summary = forecaster.get_forecast_summary(forecast_days)
    
    # 按渠道预测
    channel_forecast = forecaster.forecast_by_channel(orders_df, forecast_days)
    
    # 可视化
    chart_path = forecaster.visualize_forecast(output_dir)
    
    # 导出结果
    forecast_df = forecaster.export_forecast_results(output_dir, forecast_days)
    
    return {
        'summary': summary,
        'channel_forecast': channel_forecast,
        'forecast_df': forecast_df,
        'chart_path': chart_path
    }


if __name__ == '__main__':
    # 测试
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))
    
    from data.data_generator import generate_all_data
    
    output_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = generate_all_data(output_dir)
    
    result = run_forecasting(
        data['orders'],
        os.path.join(output_dir, 'output'),
        forecast_days=30
    )
    
    print("\n=== 预测摘要 ===")
    for k, v in result['summary'].items():
        print(f"{k}: {v}")
    
    print("\n=== 渠道预测 ===")
    print(result['channel_forecast'])