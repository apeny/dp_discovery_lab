
# DP Discovery Lab - Model Builder V0.1

## 功能

1. 动态规划模型构建
2. AI 自然语言建模对话
3. 状态变量、决策变量、随机变量管理
4. 状态转移和 Bellman 方程管理
5. 假设和约束管理
6. SQLite 数据持久化
7. 模型版本管理
8. JSON 数据导出

## 技术栈

- Python
- Streamlit
- Pydantic
- SQLite
- Requests

## 安装

```bash
python -m venv .venv
pip install -r requirements.txt
```

## 启动

```bash
streamlit run app.py
```

## 数据存储

data/dp_lab.sqlite3

## AI 配置

在界面侧边栏配置：

- API Base URL
- Model Name
- API Key

支持 OpenAI-compatible Chat Completions 接口。
