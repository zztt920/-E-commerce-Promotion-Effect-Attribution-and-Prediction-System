"""
Uplift因果推断模块
使用T-learner预测优惠券对购买概率的提升效果
"""

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import GradientBoostingClassifier
import matplotlib.pyplot as plt
import warnings
import os

warnings.filterwarnings('ignore')


class UpliftModeler:
    """Uplift建模器"""
    
    def __init__(self):
        self.treatment_model = None
        self.control_model = None
        self.scaler = None
        self.feature_cols = None
    
    def prepare_uplift_data(self, orders_df, users_df):
        """准备Uplift建模数据"""
        print("\n准备Uplift建模数据...")
        
        # 合并用户和订单数据
        merged = orders_df.merge(users_df, on='user_id', how='left')
        
        # 创建处理标志：是否使用优惠券
        merged['treatment'] = (merged['coupon_discount'] > 0).astype(int)
        
        # 创建结果变量：是否完成购买
        merged['outcome'] = (merged['order_status'] == '已完成').astype(int)
        
        # 特征工程
        uplift_df = merged.groupby('user_id').agg({
            'treatment': 'max',  # 是否使用过优惠券
            'outcome': 'max',    # 是否有购买
            'order_id': 'count', # 订单数
            'final_amount': 'sum', # 总消费
            'age': 'first',
            'gender': 'first',
            'city_level': 'first',
            'segment': 'first',
            'total_orders': 'first',
            'avg_order_value': 'first'
        }).reset_index()
        
        uplift_df.columns = ['user_id', 'treatment', 'outcome', 'order_count', 
                           'total_spend', 'age', 'gender', 'city_level', 
                           'segment', 'user_total_orders', 'user_avg_order_value']
        
        # 添加渠道特征
        channel_dummies = pd.get_dummies(merged.groupby('user_id')['channel'].first())
        uplift_df = pd.concat([uplift_df, channel_dummies], axis=1)
        
        # 添加促销期特征
        promo_dummies = pd.get_dummies(merged.groupby('user_id')['is_promo_period'].first(), prefix='promo')
        uplift_df = pd.concat([uplift_df, promo_dummies], axis=1)
        
        # 编码分类变量
        le_gender = LabelEncoder()
        uplift_df['gender_encoded'] = le_gender.fit_transform(uplift_df['gender'].fillna('未知'))
        
        le_city = LabelEncoder()
        uplift_df['city_level_encoded'] = le_city.fit_transform(uplift_df['city_level'].fillna('未知'))
        
        le_segment = LabelEncoder()
        uplift_df['segment_encoded'] = le_segment.fit_transform(uplift_df['segment'].fillna('普通用户'))
        
        # 选择特征
        self.feature_cols = [
            'order_count', 'total_spend', 'age', 'gender_encoded',
            'city_level_encoded', 'segment_encoded', 'user_total_orders',
            'user_avg_order_value'
        ] + list(channel_dummies.columns) + list(promo_dummies.columns)
        
        print(f"  样本数: {len(uplift_df)}")
        print(f"  处理组(使用优惠券): {uplift_df['treatment'].sum()}")
        print(f"  对照组(未使用优惠券): {len(uplift_df) - uplift_df['treatment'].sum()}")
        
        return uplift_df
    
    def train_t_learner(self, uplift_df):
        """训练T-Learner模型"""
        print("\n训练T-Learner uplift模型...")
        
        X = uplift_df[self.feature_cols].fillna(0)
        treatment = uplift_df['treatment']
        outcome = uplift_df['outcome']
        
        # 分割处理组和对照组
        treatment_mask = treatment == 1
        control_mask = treatment == 0
        
        X_treatment = X[treatment_mask]
        y_treatment = outcome[treatment_mask]
        
        X_control = X[control_mask]
        y_control = outcome[control_mask]
        
        # 训练处理组模型 (E[Y|X,T=1])
        print("  训练处理组模型...")
        self.treatment_model = GradientBoostingClassifier(
            n_estimators=100,
            max_depth=4,
            learning_rate=0.1,
            random_state=42
        )
        self.treatment_model.fit(X_treatment, y_treatment)
        
        # 训练对照组模型 (E[Y|X,T=0])
        print("  训练对照组模型...")
        self.control_model = GradientBoostingClassifier(
            n_estimators=100,
            max_depth=4,
            learning_rate=0.1,
            random_state=42
        )
        self.control_model.fit(X_control, y_control)
        
        # 标准化特征
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)
        
        print("  T-Learner模型训练完成")
        
        return X, treatment, outcome
    
    def predict_uplift(self, X):
        """预测Uplift分数"""
        print("\n预测Uplift分数...")
        
        # 预测购买概率
        prob_treatment = self.treatment_model.predict_proba(X)[:, 1]
        prob_control = self.control_model.predict_proba(X)[:, 1]
        
        # Uplift = E[Y|X,T=1] - E[Y|X,T=0]
        uplift = prob_treatment - prob_control
        
        print(f"  Uplift范围: {uplift.min():.3f} - {uplift.max():.3f}")
        print(f"  平均Uplift: {uplift.mean():.3f}")
        
        return uplift, prob_treatment, prob_control
    
    def segment_users(self, uplift_df, uplift):
        """用户分层"""
        print("\n进行用户分层...")
        
        uplift_df = uplift_df.copy()
        uplift_df['uplift'] = uplift
        
        # 按Uplift分层
        uplift_df['uplift_segment'] = pd.cut(
            uplift_df['uplift'],
            bins=[-float('inf'), -0.1, 0, 0.1, 0.3, float('inf')],
            labels=['流失风险', '无影响', '低敏感', '高敏感', '核心目标']
        )
        
        # 统计各层用户数
        segment_stats = uplift_df.groupby('uplift_segment', observed=True).agg({
            'user_id': 'count',
            'uplift': 'mean',
            'total_spend': 'mean'
        }).round(3)
        
        segment_stats.columns = ['用户数', '平均Uplift', '平均消费']
        
        return uplift_df, segment_stats
    
    def calculate_coupon_roi(self, uplift_df):
        """计算优惠券投资回报"""
        print("\n计算优惠券ROI...")
        
        # 按Uplift分组计算
        roi_analysis = []
        
        for segment in uplift_df['uplift_segment'].unique():
            if pd.isna(segment):
                continue
            
            segment_data = uplift_df[uplift_df['uplift_segment'] == segment]
            
            # 处理组
            treatment_group = segment_data[segment_data['treatment'] == 1]
            # 对照组
            control_group = segment_data[segment_data['treatment'] == 0]
            
            if len(treatment_group) > 0 and len(control_group) > 0:
                # 计算各组的转化率
                treatment_cvr = treatment_group['outcome'].mean()
                control_cvr = control_group['outcome'].mean()
                
                # 计算增量收益
                incremental_conversion = treatment_cvr - control_cvr
                incremental_revenue = incremental_conversion * segment_data['total_spend'].mean()
                
                # 假设优惠券成本
                coupon_cost = 30  # 平均优惠券面额
                
                roi = (incremental_revenue - coupon_cost) / coupon_cost * 100 if coupon_cost > 0 else 0
                
                roi_analysis.append({
                    'segment': segment,
                    'user_count': len(segment_data),
                    'treatment_cvr': round(treatment_cvr * 100, 2),
                    'control_cvr': round(control_cvr * 100, 2),
                    'incremental_conversion': round(incremental_conversion * 100, 2),
                    'avg_spend': round(segment_data['total_spend'].mean(), 2),
                    'coupon_roi': round(roi, 2)
                })
        
        return pd.DataFrame(roi_analysis)
    
    def visualize_uplift(self, uplift_df, segment_stats, output_dir):
        """可视化Uplift结果"""
        print("\n生成Uplift可视化...")
        
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
        plt.rcParams['axes.unicode_minus'] = False
        
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        
        # 1. Uplift分布
        ax1 = axes[0, 0]
        ax1.hist(uplift_df['uplift'], bins=50, color='#3498db', edgecolor='white', alpha=0.7)
        ax1.axvline(x=0, color='red', linestyle='--', label='零基准线')
        ax1.axvline(x=uplift_df['uplift'].mean(), color='green', linestyle='--', 
                   label=f'平均值: {uplift_df["uplift"].mean():.3f}')
        ax1.set_xlabel('Uplift分数')
        ax1.set_ylabel('用户数')
        ax1.set_title('Uplift分数分布', fontsize=12, fontweight='bold')
        ax1.legend()
        
        # 2. 用户分层
        ax2 = axes[0, 1]
        segment_counts = uplift_df['uplift_segment'].value_counts()
        colors = ['#e74c3c', '#95a5a6', '#f39c12', '#27ae60', '#3498db']
        ax2.pie(segment_counts, labels=segment_counts.index, autopct='%1.1f%%', 
               colors=colors[:len(segment_counts)])
        ax2.set_title('用户Uplift分层', fontsize=12, fontweight='bold')
        
        # 3. 各层转化率对比
        ax3 = axes[1, 0]
        segment_cvr = uplift_df.groupby('uplift_segment', observed=True).agg({
            'treatment': 'mean',
            'outcome': 'mean'
        })
        x = range(len(segment_cvr))
        width = 0.35
        ax3.bar([i - width/2 for i in x], segment_cvr['treatment'] * 100, 
               width, label='处理组', color='#3498db')
        ax3.bar([i + width/2 for i in x], segment_cvr['outcome'] * 100, 
               width, label='对照组', color='#e74c3c')
        ax3.set_xticks(x)
        ax3.set_xticklabels(segment_cvr.index, rotation=45, ha='right')
        ax3.set_ylabel('转化率 (%)')
        ax3.set_title('各层转化率对比', fontsize=12, fontweight='bold')
        ax3.legend()
        
        # 4. 特征重要性
        ax4 = axes[1, 1]
        # 合并两个模型的特征重要性
        treatment_importance = pd.Series(
            self.treatment_model.feature_importances_,
            index=self.feature_cols
        )
        control_importance = pd.Series(
            self.control_model.feature_importances_,
            index=self.feature_cols
        )
        importance = (treatment_importance + control_importance) / 2
        importance = importance.sort_values(ascending=True).tail(10)
        ax4.barh(importance.index, importance.values, color='#9b59b6')
        ax4.set_xlabel('特征重要性')
        ax4.set_title('Top 10 重要特征', fontsize=12, fontweight='bold')
        
        plt.tight_layout()
        
        # 保存图表
        chart_path = os.path.join(output_dir, 'uplift_analysis.png')
        plt.savefig(chart_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"  Uplift图表已保存: {chart_path}")
        return chart_path
    
    def generate_recommendations(self, uplift_df, segment_stats, coupon_roi):
        """生成优惠券投放建议"""
        print("\n生成策略建议...")
        
        recommendations = []
        
        for _, row in coupon_roi.iterrows():
            segment = row['segment']
            roi = row['coupon_roi']
            
            if segment == '核心目标':
                recommendations.append({
                    'segment': segment,
                    'strategy': '优先投放',
                    'action': '发放高面额优惠券，确保转化',
                    'priority': '高'
                })
            elif segment == '高敏感':
                recommendations.append({
                    'segment': segment,
                    'strategy': '积极投放',
                    'action': '发放中等面额优惠券，促进转化',
                    'priority': '高'
                })
            elif segment == '低敏感':
                recommendations.append({
                    'segment': segment,
                    'strategy': '测试投放',
                    'action': '发放低面额优惠券测试效果',
                    'priority': '中'
                })
            elif segment == '无影响':
                recommendations.append({
                    'segment': segment,
                    'strategy': '暂停投放',
                    'action': '暂停优惠券投放，节省成本',
                    'priority': '低'
                })
            elif segment == '流失风险':
                recommendations.append({
                    'segment': segment,
                    'strategy': '差异化策略',
                    'action': '使用非优惠券促销方式召回',
                    'priority': '中'
                })
        
        return pd.DataFrame(recommendations)


def run_uplift_modeling(orders_df, users_df, output_dir):
    """运行Uplift建模的便捷函数"""
    
    modeler = UpliftModeler()
    
    # 准备数据
    uplift_df = modeler.prepare_uplift_data(orders_df, users_df)
    
    # 训练模型
    X, treatment, outcome = modeler.train_t_learner(uplift_df)
    
    # 预测Uplift
    uplift, prob_treatment, prob_control = modeler.predict_uplift(X)
    
    # 用户分层
    uplift_df, segment_stats = modeler.segment_users(uplift_df, uplift)
    
    # 计算优惠券ROI
    coupon_roi = modeler.calculate_coupon_roi(uplift_df)
    
    # 生成建议
    recommendations = modeler.generate_recommendations(uplift_df, segment_stats, coupon_roi)
    
    # 可视化
    chart_path = modeler.visualize_uplift(uplift_df, segment_stats, output_dir)
    
    return {
        'uplift_df': uplift_df,
        'segment_stats': segment_stats,
        'coupon_roi': coupon_roi,
        'recommendations': recommendations,
        'chart_path': chart_path
    }


if __name__ == '__main__':
    # 测试
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))
    
    from data.data_generator import generate_all_data
    
    output_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = generate_all_data(output_dir)
    
    result = run_uplift_modeling(
        data['orders'],
        data['users'],
        os.path.join(output_dir, 'output')
    )
    
    print("\n=== 用户分层 ===")
    print(result['segment_stats'])
    
    print("\n=== 优惠券ROI ===")
    print(result['coupon_roi'])
    
    print("\n=== 投放建议 ===")
    print(result['recommendations'])