"""
电商数据生成模块
生成模拟电商交易数据：订单、用户、广告点击、库存
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import os

# 设置随机种子保证可复现
np.random.seed(42)
random.seed(42)

# 渠道配置
CHANNELS = {
    '搜索广告': {'cost': 50000, 'conversion_rate': 0.08, 'arpu': 150},
    '信息流广告': {'cost': 40000, 'conversion_rate': 0.06, 'arpu': 120},
    '社交媒体': {'cost': 30000, 'conversion_rate': 0.05, 'arpu': 100},
    '邮件营销': {'cost': 10000, 'conversion_rate': 0.04, 'arpu': 80},
    'KOL合作': {'cost': 35000, 'conversion_rate': 0.07, 'arpu': 180},
    '自然流量': {'cost': 0, 'conversion_rate': 0.03, 'arpu': 60},
    '联盟营销': {'cost': 15000, 'conversion_rate': 0.05, 'arpu': 90}
}

# 产品类别
PRODUCTS = [
    ('电子产品', 500, 2000),
    ('服装鞋帽', 100, 800),
    ('美妆护肤', 80, 600),
    ('家居用品', 50, 500),
    ('食品饮料', 20, 200),
    ('运动户外', 150, 1200),
    ('母婴用品', 100, 800),
    ('图书音像', 30, 150)
]

# 用户群体
USER_SEGMENTS = {
    '高价值用户': {'ratio': 0.15, 'avg_orders': 8, 'avg_order_value': 800},
    '活跃用户': {'ratio': 0.25, 'avg_orders': 4, 'avg_order_value': 400},
    '普通用户': {'ratio': 0.35, 'avg_orders': 2, 'avg_order_value': 200},
    '沉睡用户': {'ratio': 0.15, 'avg_orders': 1, 'avg_order_value': 100},
    '新用户': {'ratio': 0.10, 'avg_orders': 1, 'avg_order_value': 150}
}


def generate_users(n=10000):
    """生成用户数据"""
    print("生成用户数据...")
    
    user_ids = [f'U{str(i).zfill(8)}' for i in range(1, n + 1)]
    
    # 按群体分配
    users_list = []
    for segment, config in USER_SEGMENTS.items():
        count = int(n * config['ratio'])
        for _ in range(count):
            users_list.append({
                'user_id': user_ids.pop(0),
                'segment': segment,
                'registration_date': datetime.now() - timedelta(days=random.randint(30, 365)),
                'age': random.randint(18, 65),
                'gender': random.choice(['男', '女']),
                'city_level': random.choice(['一线', '二线', '三线', '四线']),
                'total_orders': config['avg_orders'] + random.randint(-2, 2),
                'avg_order_value': config['avg_order_value'] + random.randint(-50, 50)
            })
    
    df = pd.DataFrame(users_list)
    df['registration_date'] = pd.to_datetime(df['registration_date'])
    df['last_purchase_date'] = df['registration_date'] + pd.to_timedelta(
        [random.randint(1, 180) for _ in range(len(df))], unit='D'
    )
    
    print(f"  生成 {len(df)} 条用户记录")
    return df


def generate_orders(users_df, start_date, end_date):
    """生成订单数据"""
    print("生成订单数据...")
    
    orders = []
    order_id = 1
    
    # 促销活动的日期范围
    promo_dates = [
        (start_date + timedelta(days=i), start_date + timedelta(days=i+7))
        for i in range(0, (end_date - start_date).days, 14)
    ]
    
    for _, user in users_df.iterrows():
        # 根据用户群体决定订单数量
        num_orders = max(0, user['total_orders'] + random.randint(-1, 2))
        
        for _ in range(num_orders):
            # 订单日期分布
            order_date = start_date + timedelta(
                days=random.randint(0, (end_date - start_date).days)
            )
            
            # 检查是否在促销期间
            is_promo = any(s <= order_date <= e for s, e in promo_dates)
            
            # 选择渠道
            channel = random.choices(
                list(CHANNELS.keys()),
                weights=[0.25, 0.20, 0.15, 0.10, 0.15, 0.10, 0.05]
            )[0]
            
            # 选择产品
            product, min_price, max_price = random.choice(PRODUCTS)
            base_price = random.uniform(min_price, max_price)
            
            # 促销折扣
            discount = random.uniform(0.7, 1.0) if is_promo else random.uniform(0.85, 1.0)
            final_price = base_price * discount
            
            # 优惠券
            coupon_discount = random.uniform(0, 50) if random.random() > 0.7 else 0
            
            orders.append({
                'order_id': f'ORD{str(order_id).zfill(10)}',
                'user_id': user['user_id'],
                'order_date': order_date,
                'channel': channel,
                'product_category': product,
                'original_price': round(base_price, 2),
                'sale_price': round(final_price, 2),
                'coupon_discount': round(coupon_discount, 2),
                'final_amount': round(final_price - coupon_discount, 2),
                'quantity': random.randint(1, 3),
                'payment_method': random.choice(['微信支付', '支付宝', '银行卡', '货到付款']),
                'order_status': random.choices(
                    ['已完成', '已完成', '已完成', '待支付', '已取消'],
                    weights=[0.75, 0.75, 0.75, 0.15, 0.10]
                )[0],
                'is_promo_period': is_promo
            })
            order_id += 1
    
    df = pd.DataFrame(orders)
    df['order_date'] = pd.to_datetime(df['order_date'])
    
    print(f"  生成 {len(df)} 条订单记录")
    return df


def generate_ad_exposure(orders_df, channels):
    """生成广告曝光和点击数据"""
    print("生成广告曝光和点击数据...")
    
    exposures = []
    
    for channel, config in channels.items():
        # 根据渠道配置和订单推算曝光量
        base_exposures = int(len(orders_df[orders_df['channel'] == channel]) / config['conversion_rate'])
        
        for _ in range(base_exposures):
            date = orders_df['order_date'].min() + timedelta(
                days=random.randint(0, (orders_df['order_date'].max() - orders_df['order_date'].min()).days)
            )
            
            # 曝光->点击转化
            click = random.random() < config['conversion_rate'] * 5
            
            exposures.append({
                'exposure_id': f'EXP{len(exposures)+1:010d}',
                'date': date,
                'channel': channel,
                'impression': 1,
                'click': 1 if click else 0,
                'cost': config['cost'] / base_exposures if base_exposures > 0 else 0
            })
    
    df = pd.DataFrame(exposures)
    df['date'] = pd.to_datetime(df['date'])
    
    print(f"  生成 {len(df)} 条曝光记录")
    return df


def generate_cart_data(orders_df):
    """生成加购数据"""
    print("生成加购数据...")
    
    # 从订单反推加购行为
    carts = []
    cart_id = 1
    
    completed_orders = orders_df[orders_df['order_status'] == '已完成']
    
    for _, order in completed_orders.iterrows():
        # 加购到支付有一定转化率
        if random.random() < 0.85:
            carts.append({
                'cart_id': f'CART{str(cart_id).zfill(10)}',
                'user_id': order['user_id'],
                'product_category': order['product_category'],
                'add_to_cart_date': order['order_date'] - timedelta(hours=random.randint(1, 72)),
                'order_id': order['order_id'],
                'cart_to_order_conversion': 1
            })
            cart_id += 1
        else:
            # 未转化的加购
            carts.append({
                'cart_id': f'CART{str(cart_id).zfill(10)}',
                'user_id': order['user_id'],
                'product_category': order['product_category'],
                'add_to_cart_date': order['order_date'] - timedelta(hours=random.randint(1, 72)),
                'order_id': None,
                'cart_to_order_conversion': 0
            })
            cart_id += 1
    
    df = pd.DataFrame(carts)
    df['add_to_cart_date'] = pd.to_datetime(df['add_to_cart_date'])
    
    print(f"  生成 {len(df)} 条加购记录")
    return df


def generate_inventory(products):
    """生成库存数据"""
    print("生成库存数据...")
    
    inventory = []
    for product, min_price, max_price in products:
        for _ in range(50):  # 每个类别50个SKU
            inventory.append({
                'sku_id': f'SKU{len(inventory)+1:06d}',
                'product_name': f'{product}_{len(inventory)+1}',
                'category': product,
                'cost': round(random.uniform(min_price * 0.5, min_price), 2),
                'retail_price': round(random.uniform(min_price, max_price), 2),
                'stock_quantity': random.randint(0, 1000),
                'reorder_point': random.randint(50, 200),
                'last_restock_date': datetime.now() - timedelta(days=random.randint(1, 30))
            })
    
    df = pd.DataFrame(inventory)
    print(f"  生成 {len(df)} 条库存记录")
    return df


def generate_all_data(output_dir):
    """生成所有数据并保存"""
    print("\n" + "="*50)
    print("开始生成电商模拟数据")
    print("="*50 + "\n")
    
    # 时间范围：过去180天
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)
    
    # 生成各类数据
    users_df = generate_users(n=10000)
    orders_df = generate_orders(users_df, start_date, end_date)
    ad_exposure_df = generate_ad_exposure(orders_df, CHANNELS)
    cart_df = generate_cart_data(orders_df)
    inventory_df = generate_inventory(PRODUCTS)
    
    # 保存原始数据
    raw_dir = os.path.join(output_dir, 'data', 'raw')
    os.makedirs(raw_dir, exist_ok=True)
    
    users_df.to_csv(os.path.join(raw_dir, 'users.csv'), index=False, encoding='utf-8-sig')
    orders_df.to_csv(os.path.join(raw_dir, 'orders.csv'), index=False, encoding='utf-8-sig')
    ad_exposure_df.to_csv(os.path.join(raw_dir, 'ad_exposure.csv'), index=False, encoding='utf-8-sig')
    cart_df.to_csv(os.path.join(raw_dir, 'cart.csv'), index=False, encoding='utf-8-sig')
    inventory_df.to_csv(os.path.join(raw_dir, 'inventory.csv'), index=False, encoding='utf-8-sig')
    
    print("\n" + "="*50)
    print("数据生成完成！")
    print("="*50)
    print(f"\n数据文件保存在: {raw_dir}")
    print(f"  - users.csv: {len(users_df)} 条")
    print(f"  - orders.csv: {len(orders_df)} 条")
    print(f"  - ad_exposure.csv: {len(ad_exposure_df)} 条")
    print(f"  - cart.csv: {len(cart_df)} 条")
    print(f"  - inventory.csv: {len(inventory_df)} 条")
    
    return {
        'users': users_df,
        'orders': orders_df,
        'ad_exposure': ad_exposure_df,
        'cart': cart_df,
        'inventory': inventory_df
    }


if __name__ == '__main__':
    # 测试数据生成
    output_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = generate_all_data(output_dir)