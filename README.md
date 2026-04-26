# 电商促销效果归因与预测系统
# E-commerce Promotion Effect Attribution and Prediction System

## 项目简介
AI驱动的电商促销效果归因与预测系统，通过数据整合、归因分析、时序预测和因果推断，帮助电商企业优化促销预算分配，提升ROI。

## 技术栈
- Python 3.8+
- pandas - 数据处理
- scikit-learn - 机器学习
- Prophet - 时序预测
- XGBoost/LightGBM - Uplift建模
- SQL (SQLite) - 数据存储
- **Flask** - Web可视化网站
- **ECharts** - 数据可视化

## 项目结构
```
├── data/
│   ├── raw/           # 原始数据
│   └── processed/     # 处理后数据
├── src/
│   ├── data/          # 数据生成模块
│   ├── analysis/      # 归因分析模块
│   ├── models/        # 预测模型
│   └── visualization/ # 可视化
├── web/               # Web可视化网站
│   ├── app.py         # Flask主应用
│   ├── templates/     # HTML模板
│   └── static/        # 静态资源
├── output/
│   ├── reports/       # 分析报告
│   └── charts/        # 图表输出
└── main.py           # 主程序
```

## 功能模块
1. **数据整合** - 生成模拟电商数据，构建用户-订单-渠道宽表
2. **归因分析** - 4层漏斗分析（曝光→点击→加购→支付），计算ROI
3. **时序预测** - Prophet预测未来30天GMV与订单量
4. **因果推断** - Uplift建模预测优惠券提升购买概率
5. **策略输出** - 促销预算分配建议
6. **可视化网站** - 实时数据记录与动态看板

## 快速开始
```bash
# 安装依赖
pip install -r requirements.txt

# 方式1: 运行数据分析主程序
python main.py

# 方式2: 启动可视化网站
python web/app.py
# 访问 http://localhost:5000
```

## Web可视化功能
- 📊 实时数据录入面板
- 📈 GMV趋势折线图
- 🍕 渠道占比饼图
- 📉 转化漏斗图
- 📋 数据记录历史表
- 🔄 数据导出功能