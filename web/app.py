"""
电商促销可视化网站 - Flask主应用
支持实时数据记录和动态可视化
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for
import pandas as pd
import numpy as np
import os
import json
from datetime import datetime, timedelta
import sqlite3

app = Flask(__name__)
app.config['SECRET_KEY'] = 'ecommerce_promotion_secret_key'
app.config['DATA_FILE'] = os.path.join(os.path.dirname(__file__), '..', 'data', 'recorded_data.json')

# 确保数据目录存在
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')
os.makedirs(DATA_DIR, exist_ok=True)


def init_database():
    """初始化SQLite数据库"""
    db_path = os.path.join(DATA_DIR, 'ecommerce.db')
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 创建数据记录表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            channel TEXT NOT NULL,
            gmv REAL,
            orders INTEGER,
            cost REAL,
            impressions INTEGER,
            clicks INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 创建渠道配置表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS channel_config (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_name TEXT UNIQUE NOT NULL,
            budget REAL DEFAULT 0,
            status TEXT DEFAULT 'active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 初始化默认渠道
    default_channels = ['搜索广告', '信息流广告', '社交媒体', '邮件营销', 'KOL合作', '自然流量', '联盟营销']
    for ch in default_channels:
        try:
            cursor.execute('INSERT OR IGNORE INTO channel_config (channel_name) VALUES (?)', (ch,))
        except:
            pass
    
    conn.commit()
    conn.close()
    return db_path


def load_recorded_data():
    """加载已记录的数据"""
    db_path = init_database()
    conn = sqlite3.connect(db_path)
    
    try:
        df = pd.read_sql('SELECT * FROM daily_data ORDER BY date DESC, channel', conn)
    except:
        df = pd.DataFrame()
    
    conn.close()
    return df


def save_recorded_data(date, channel, gmv, orders, cost, impressions, clicks):
    """保存单条数据记录"""
    db_path = init_database()
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO daily_data (date, channel, gmv, orders, cost, impressions, clicks)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (date, channel, gmv, orders, cost, impressions, clicks))
    
    conn.commit()
    conn.close()
    return True


def get_summary_stats():
    """获取汇总统计数据"""
    df = load_recorded_data()
    
    if df.empty:
        return {
            'total_gmv': 0,
            'total_orders': 0,
            'total_cost': 0,
            'total_impressions': 0,
            'total_clicks': 0,
            'avg_ctr': 0,
            'avg_cvr': 0,
            'overall_roi': 0,
            'record_count': 0
        }
    
    stats = {
        'total_gmv': round(df['gmv'].sum(), 2),
        'total_orders': int(df['orders'].sum()),
        'total_cost': round(df['cost'].sum(), 2),
        'total_impressions': int(df['impressions'].sum()),
        'total_clicks': int(df['clicks'].sum()),
        'avg_ctr': round(df['clicks'].sum() / df['impressions'].sum() * 100, 2) if df['impressions'].sum() > 0 else 0,
        'avg_cvr': round(df['orders'].sum() / df['clicks'].sum() * 100, 2) if df['clicks'].sum() > 0 else 0,
        'overall_roi': round((df['gmv'].sum() - df['cost'].sum()) / df['cost'].sum() * 100, 2) if df['cost'].sum() > 0 else 0,
        'record_count': len(df)
    }
    
    return stats


def get_channel_stats():
    """获取渠道统计数据"""
    df = load_recorded_data()
    
    if df.empty:
        return []
    
    channel_stats = df.groupby('channel').agg({
        'gmv': 'sum',
        'orders': 'sum',
        'cost': 'sum',
        'impressions': 'sum',
        'clicks': 'sum'
    }).reset_index()
    
    channel_stats['roi'] = ((channel_stats['gmv'] - channel_stats['cost']) / channel_stats['cost'].replace(0, np.nan) * 100).round(2)
    channel_stats['ctr'] = (channel_stats['clicks'] / channel_stats['impressions'].replace(0, np.nan) * 100).round(2)
    channel_stats['cvr'] = (channel_stats['orders'] / channel_stats['clicks'].replace(0, np.nan) * 100).round(2)
    
    return channel_stats.to_dict('records')


def get_daily_trend():
    """获取日度趋势数据"""
    df = load_recorded_data()
    
    if df.empty:
        return []
    
    daily = df.groupby('date').agg({
        'gmv': 'sum',
        'orders': 'sum',
        'cost': 'sum'
    }).reset_index()
    
    daily = daily.sort_values('date')
    return daily.to_dict('records')


def get_funnel_data():
    """获取漏斗数据"""
    df = load_recorded_data()
    
    if df.empty:
        return [
            {'stage': '曝光', 'count': 0},
            {'stage': '点击', 'count': 0},
            {'stage': '加购', 'count': 0},
            {'stage': '支付', 'count': 0}
        ]
    
    funnel = [
        {'stage': '曝光', 'count': int(df['impressions'].sum())},
        {'stage': '点击', 'count': int(df['clicks'].sum())},
        {'stage': '加购', 'count': int(df['clicks'].sum() * 0.6)},  # 估算
        {'stage': '支付', 'count': int(df['orders'].sum())}
    ]
    
    return funnel


@app.route('/')
def index():
    """主页"""
    stats = get_summary_stats()
    channels = get_channel_stats()
    return render_template('index.html', stats=stats, channels=channels)


@app.route('/data-entry')
def data_entry():
    """数据录入页面"""
    db_path = init_database()
    conn = sqlite3.connect(db_path)
    channel_list = pd.read_sql('SELECT channel_name FROM channel_config WHERE status = "active"', conn)
    conn.close()
    
    return render_template('data_entry.html', channels=channel_list['channel_name'].tolist())


@app.route('/trend')
def trend():
    """趋势分析页面"""
    daily_data = get_daily_trend()
    return render_template('trend.html', daily_data=daily_data)


@app.route('/funnel')
def funnel():
    """漏斗分析页面"""
    funnel_data = get_funnel_data()
    return render_template('funnel.html', funnel_data=funnel_data)


@app.route('/records')
def records():
    """数据记录历史"""
    df = load_recorded_data()
    return render_template('records.html', records=df.to_dict('records') if not df.empty else [])


# API接口
@app.route('/api/save', methods=['POST'])
def api_save():
    """保存数据记录"""
    data = request.get_json()
    
    try:
        save_recorded_data(
            date=data.get('date'),
            channel=data.get('channel'),
            gmv=float(data.get('gmv', 0)),
            orders=int(data.get('orders', 0)),
            cost=float(data.get('cost', 0)),
            impressions=int(data.get('impressions', 0)),
            clicks=int(data.get('clicks', 0))
        )
        return jsonify({'success': True, 'message': '数据保存成功'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/api/stats')
def api_stats():
    """获取统计数据API"""
    return jsonify(get_summary_stats())


@app.route('/api/channels')
def api_channels():
    """获取渠道统计API"""
    return jsonify(get_channel_stats())


@app.route('/api/daily')
def api_daily():
    """获取日度趋势API"""
    return jsonify(get_daily_trend())


@app.route('/api/funnel')
def api_funnel():
    """获取漏斗数据API"""
    return jsonify(get_funnel_data())


@app.route('/api/export')
def api_export():
    """导出数据API"""
    df = load_recorded_data()
    
    if df.empty:
        return jsonify({'success': False, 'message': '没有数据可导出'})
    
    export_path = os.path.join(DATA_DIR, 'export_data.csv')
    df.to_csv(export_path, index=False, encoding='utf-8-sig')
    
    return jsonify({'success': True, 'path': export_path})


@app.route('/api/generate-sample')
def api_generate_sample():
    """生成示例数据"""
    import random
    
    channels = ['搜索广告', '信息流广告', '社交媒体', '邮件营销', 'KOL合作', '自然流量', '联盟营销']
    base_date = datetime.now() - timedelta(days=30)
    
    # 生成30天数据
    for i in range(30):
        date = (base_date + timedelta(days=i)).strftime('%Y-%m-%d')
        
        for channel in channels:
            # 根据渠道特性生成数据
            if channel == '搜索广告':
                impressions = random.randint(8000, 15000)
                ctr = random.uniform(3, 6)
                cvr = random.uniform(5, 10)
            elif channel == '信息流广告':
                impressions = random.randint(10000, 20000)
                ctr = random.uniform(1, 3)
                cvr = random.uniform(3, 8)
            elif channel == '社交媒体':
                impressions = random.randint(5000, 12000)
                ctr = random.uniform(0.5, 2)
                cvr = random.uniform(2, 6)
            elif channel == '邮件营销':
                impressions = random.randint(2000, 5000)
                ctr = random.uniform(2, 5)
                cvr = random.uniform(3, 7)
            elif channel == 'KOL合作':
                impressions = random.randint(3000, 8000)
                ctr = random.uniform(1, 4)
                cvr = random.uniform(4, 9)
            elif channel == '自然流量':
                impressions = random.randint(5000, 10000)
                ctr = random.uniform(2, 5)
                cvr = random.uniform(2, 5)
            else:  # 联盟营销
                impressions = random.randint(2000, 6000)
                ctr = random.uniform(1, 3)
                cvr = random.uniform(2, 6)
            
            clicks = int(impressions * ctr / 100)
            orders = int(clicks * cvr / 100)
            gmv = orders * random.uniform(80, 200)
            cost = impressions * random.uniform(0.5, 2)
            
            save_recorded_data(date, channel, gmv, orders, cost, impressions, clicks)
    
    return jsonify({'success': True, 'message': '已生成30天示例数据'})


if __name__ == '__main__':
    print("=" * 60)
    print("  电商促销效果归因与预测系统 - 可视化网站")
    print("=" * 60)
    print("\n🌐 启动中...")
    print("   访问地址: http://localhost:5000")
    print("\n📋 功能页面:")
    print("   - /           : 首页(数据概览)")
    print("   - /data-entry : 数据录入")
    print("   - /trend      : 趋势分析")
    print("   - /funnel     : 漏斗分析")
    print("   - /records    : 数据记录")
    print("\n💡 提示: 首次使用建议先访问 /data-entry 或调用 /api/generate-sample 生成示例数据")
    print("=" * 60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)