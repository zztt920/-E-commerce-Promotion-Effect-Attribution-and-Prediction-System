"""
电商促销效果归因与预测系统 - 主程序
整合数据生成、归因分析、时序预测、Uplift建模和策略输出
"""

import os
import sys
from datetime import datetime
import warnings

warnings.filterwarnings('ignore')

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from src.data.data_generator import generate_all_data
from src.data.database import build_database
from src.analysis.attribution import run_attribution_analysis
from src.models.forecasting import run_forecasting
from src.models.uplift_model import run_uplift_modeling
from src.visualization.tableau_dashboard import prepare_tableau_data


def print_header(title):
    """打印标题"""
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)


def print_section(title):
    """打印章节标题"""
    print(f"\n▶ {title}")
    print("-" * 50)


def generate_strategy_report(attribution_result, forecast_result, uplift_result, output_dir):
    """生成策略建议报告"""
    print_section("生成策略建议报告")
    
    report_lines = []
    report_lines.append("=" * 80)
    report_lines.append("电商促销效果归因与预测系统 - 策略建议报告")
    report_lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report_lines.append("=" * 80)
    
    # 1. 归因分析总结
    report_lines.append("\n" + "="*40)
    report_lines.append("一、归因分析总结")
    report_lines.append("="*40)
    
    summary = attribution_result['summary']
    report_lines.append(f"\n整体转化漏斗:")
    report_lines.append(f"  - 总曝光量: {summary['total_impressions']:,}")
    report_lines.append(f"  - 总点击量: {summary['total_clicks']:,}")
    report_lines.append(f"  - 总订单量: {summary['total_orders']:,}")
    report_lines.append(f"  - 总GMV: ¥{summary['total_gmv']:,.2f}")
    report_lines.append(f"  - 总广告成本: ¥{summary['total_ad_cost']:,.2f}")
    report_lines.append(f"  - 整体CTR: {summary['overall_ctr']}%")
    report_lines.append(f"  - 整体CVR: {summary['overall_cvr']}%")
    report_lines.append(f"  - 整体ROI: {summary['overall_roi']}%")
    
    # 渠道排名
    report_lines.append("\n渠道绩效排名 (按GMV):")
    attribution = attribution_result['attribution']
    for i, row in attribution.head(5).iterrows():
        report_lines.append(f"  {i+1}. {row['channel']}: GMV ¥{row['gmv']:,.0f}, ROI {row['roi']:.1f}%, CPA ¥{row['cpa']:.0f}")
    
    # 瓶颈分析
    bottlenecks = attribution_result['bottlenecks']
    if len(bottlenecks) > 0:
        report_lines.append("\n识别到的转化瓶颈:")
        for _, row in bottlenecks.iterrows():
            report_lines.append(f"  - [{row['severity']}] {row['channel']} {row['stage']}: {row['issue']}")
            report_lines.append(f"    建议: {row['recommendation']}")
    
    # 2. 预测分析总结
    report_lines.append("\n" + "="*40)
    report_lines.append("二、时序预测总结")
    report_lines.append("="*40)
    
    forecast_summary = forecast_result['summary']
    report_lines.append(f"\n预测期间: {forecast_summary['forecast_period']['start']} ~ {forecast_summary['forecast_period']['end']}")
    report_lines.append(f"预测GMV: ¥{forecast_summary['gmv_forecast']['total']:,.2f}")
    report_lines.append(f"  - 置信区间: ¥{forecast_summary['gmv_forecast']['lower_bound']:,.2f} ~ ¥{forecast_summary['gmv_forecast']['upper_bound']:,.2f}")
    report_lines.append(f"日均GMV: ¥{forecast_summary['gmv_forecast']['daily_avg']:,.2f}")
    report_lines.append(f"趋势: {forecast_summary['trend']}, 增长率: {forecast_summary['growth_rate']}%")
    
    # 渠道预测
    channel_forecast = forecast_result['channel_forecast']
    report_lines.append("\n各渠道未来30天预测:")
    for channel, row in channel_forecast.iterrows():
        report_lines.append(f"  - {channel}: 预测GMV ¥{row['forecast_gmv']:,.0f} ({row['trend']})")
    
    # 3. Uplift分析总结
    report_lines.append("\n" + "="*40)
    report_lines.append("三、Uplift因果推断总结")
    report_lines.append("="*40)
    
    segment_stats = uplift_result['segment_stats']
    report_lines.append("\n用户Uplift分层:")
    for segment, row in segment_stats.iterrows():
        report_lines.append(f"  - {segment}: {int(row['用户数'])}人, 平均Uplift {row['平均Uplift']:.3f}")
    
    coupon_roi = uplift_result['coupon_roi']
    report_lines.append("\n优惠券投资回报:")
    for _, row in coupon_roi.iterrows():
        report_lines.append(f"  - {row['segment']}: ROI {row['coupon_roi']:.1f}%, 增量转化 {row['incremental_conversion']:.1f}%")
    
    # 投放建议
    recommendations = uplift_result['recommendations']
    report_lines.append("\n优惠券投放建议:")
    for _, row in recommendations.iterrows():
        report_lines.append(f"  - [{row['priority']}] {row['segment']}: {row['action']}")
    
    # 4. 综合策略建议
    report_lines.append("\n" + "="*40)
    report_lines.append("四、综合策略建议")
    report_lines.append("="*40)
    
    # 基于归因分析的渠道策略
    top_channel = attribution.iloc[0]['channel'] if len(attribution) > 0 else 'N/A'
    report_lines.append(f"\n1. 渠道预算分配:")
    report_lines.append(f"   - 加大投入: 搜索广告、信息流广告 (高ROI)")
    report_lines.append(f"   - 维持投入: KOL合作、社交媒体 (中等ROI)")
    report_lines.append(f"   - 优化投入: 联盟营销、邮件营销 (需优化转化)")
    
    # 基于预测的促销策略
    report_lines.append(f"\n2. 促销时机建议:")
    report_lines.append(f"   - 预测未来30天整体趋势{forecast_summary['trend']}")
    report_lines.append(f"   - 建议在大促节点前加大广告投放")
    report_lines.append(f"   - 关注周末和月末的转化高峰")
    
    # 基于Uplift的用户策略
    report_lines.append(f"\n3. 用户精细化运营:")
    report_lines.append(f"   - 核心目标用户: 精准投放高面额优惠券")
    report_lines.append(f"   - 高敏感用户: 中等面额优惠券促进转化")
    report_lines.append(f"   - 无影响用户: 暂停优惠券，避免无效补贴")
    report_lines.append(f"   - 流失风险用户: 使用非优惠券方式召回")
    
    # 5. 执行优先级
    report_lines.append("\n" + "="*40)
    report_lines.append("五、执行优先级")
    report_lines.append("="*40)
    
    report_lines.append("\n立即执行 (本周):")
    report_lines.append("  1. 暂停ROI为负的渠道投放")
    report_lines.append("  2. 对核心目标用户发送高面额优惠券")
    report_lines.append("  3. 优化点击率低于2%的广告创意")
    
    report_lines.append("\n短期优化 (本月):")
    report_lines.append("  1. 增加搜索广告预算至总预算的30%")
    report_lines.append("  2. 落地页转化率优化")
    report_lines.append("  3. 建立用户分层营销机制")
    
    report_lines.append("\n长期建设 (季度):")
    report_lines.append("  1. 搭建完整的归因分析体系")
    report_lines.append("  2. 建立动态预算分配模型")
    report_lines.append("  3. 完善用户生命周期管理")
    
    report_lines.append("\n" + "="*80)
    report_lines.append("报告结束")
    report_lines.append("="*80)
    
    # 保存报告
    report_path = os.path.join(output_dir, 'reports', 'strategy_report.txt')
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(report_lines))
    
    print(f"  策略报告已保存: {report_path}")
    
    return '\n'.join(report_lines)


def main():
    """主函数"""
    print_header("电商促销效果归因与预测系统")
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 设置输出目录
    output_dir = os.path.join(PROJECT_ROOT, 'output')
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(os.path.join(output_dir, 'reports'), exist_ok=True)
    os.makedirs(os.path.join(output_dir, 'charts'), exist_ok=True)
    
    # Step 1: 生成数据
    print_section("Step 1: 生成模拟电商数据")
    data = generate_all_data(PROJECT_ROOT)
    
    # Step 2: 构建数据库
    print_section("Step 2: 构建SQL数据库和宽表")
    wide_df, db_results = build_database(data)
    
    # Step 3: 归因分析
    print_section("Step 3: 执行归因分析")
    attribution_result, attr_chart = run_attribution_analysis(
        data['orders'],
        data['ad_exposure'],
        data['cart'],
        output_dir
    )
    print(f"  归因分析图表: {attr_chart}")
    
    # Step 4: 时序预测
    print_section("Step 4: 执行时序预测")
    forecast_result = run_forecasting(
        data['orders'],
        output_dir,
        forecast_days=30
    )
    print(f"  预测图表: {forecast_result['chart_path']}")
    
    # Step 5: Uplift建模
    print_section("Step 5: 执行Uplift因果推断")
    uplift_result = run_uplift_modeling(
        data['orders'],
        data['users'],
        output_dir
    )
    print(f"  Uplift图表: {uplift_result['chart_path']}")
    
    # Step 6: Tableau数据准备
    print_section("Step 6: 准备Tableau看板数据")
    dashboard_data = prepare_tableau_data(
        data['orders'],
        data['users'],
        data['ad_exposure'],
        data['cart'],
        output_dir
    )
    
    # Step 7: 生成策略报告
    print_section("Step 7: 生成策略建议报告")
    strategy_report = generate_strategy_report(
        attribution_result,
        forecast_result,
        uplift_result,
        output_dir
    )
    
    # 完成
    print_header("系统运行完成")
    print(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\n输出文件:")
    print(f"  - 归因分析图表: {attr_chart}")
    print(f"  - 时序预测图表: {forecast_result['chart_path']}")
    print(f"  - Uplift分析图表: {uplift_result['chart_path']}")
    print(f"  - 预测数据: {os.path.join(output_dir, 'forecasting_results.csv')}")
    print(f"  - Tableau数据源: {os.path.join(output_dir, 'tableau_datasource.csv')}")
    print(f"  - 策略报告: {os.path.join(output_dir, 'reports', 'strategy_report.txt')}")
    
    return {
        'attribution': attribution_result,
        'forecast': forecast_result,
        'uplift': uplift_result,
        'dashboard': dashboard_data
    }


if __name__ == '__main__':
    results = main()
    
    # 打印简要结果
    print("\n" + "="*60)
    print("关键指标摘要")
    print("="*60)
    
    print(f"\n归因分析:")
    print(f"  - 总GMV: ¥{results['attribution']['summary']['total_gmv']:,.0f}")
    print(f"  - 整体ROI: {results['attribution']['summary']['overall_roi']}%")
    
    print(f"\n时序预测 (未来30天):")
    print(f"  - 预测GMV: ¥{results['forecast']['summary']['gmv_forecast']['total']:,.0f}")
    print(f"  - 趋势: {results['forecast']['summary']['trend']}")
    
    print(f"\nUplift分析:")
    print(f"  - 核心目标用户: {results['uplift']['segment_stats'].loc['核心目标', '用户数'] if '核心目标' in results['uplift']['segment_stats'].index else 0}人")
    print(f"  - 高敏感用户: {results['uplift']['segment_stats'].loc['高敏感', '用户数'] if '高敏感' in results['uplift']['segment_stats'].index else 0}人")