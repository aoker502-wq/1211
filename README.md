# 固收量化分析终端：云端网站部署版

这是一个可以上传到云端直接访问的 Streamlit 网站版。

## 推荐部署平台

### 方案一：Streamlit Community Cloud
适合最简单部署。官方要求项目里放 `app.py` 和 `requirements.txt`，依赖会从 `requirements.txt` 安装。

步骤：
1. 新建 GitHub 仓库。
2. 上传本文件夹全部文件。
3. 打开 Streamlit Community Cloud。
4. New app。
5. 选择你的 GitHub 仓库。
6. Main file path 填：
   app.py
7. Deploy。

### 方案二：Render
适合不想用 Streamlit Cloud 的情况。

步骤：
1. 新建 GitHub 仓库并上传本文件夹。
2. 打开 Render。
3. New Web Service。
4. 连接 GitHub 仓库。
5. Build Command：
   pip install -r requirements.txt
6. Start Command：
   streamlit run app.py --server.port=$PORT --server.address=0.0.0.0

本项目已经内置：
- Procfile
- render.yaml

### 方案三：Hugging Face Spaces
适合直接做公开/私有 Web App。

步骤：
1. 新建 Hugging Face Space。
2. SDK 选择 Docker。
3. 上传本文件夹全部文件。
4. Space 自动构建。
5. 打开链接即可使用。

## 重要说明

1. Netlify 不适合直接运行这个 Python/Streamlit 版本。
2. AkShare 免费源在云端可能因为网络环境失败。
3. 如果某个数据源失败，程序会使用 `data/fallback_data.json` 里的备用值，不会崩溃。
4. 社融、M2、贷款、社零、固投、工业增加值、工业利润、房地产销售面积等月度数据，建议每月公布后手动在页面里修正并保存备用值。
5. 如果要稳定生产使用，建议后续接 Wind / Choice / iFinD / Tushare Token。

## 文件说明

- `app.py`：主程序
- `requirements.txt`：Python 依赖
- `.streamlit/config.toml`：Streamlit 配置
- `Procfile`：Render/Heroku 类平台启动文件
- `render.yaml`：Render Blueprint 配置
- `Dockerfile`：Hugging Face Spaces Docker 部署
- `data/fallback_data.json`：备用数据
