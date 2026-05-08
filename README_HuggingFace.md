# Hugging Face Spaces 部署说明

Hugging Face 现在推荐用 Docker SDK 部署 Streamlit 应用。

## 步骤
1. 新建 Space。
2. SDK 选择：Docker。
3. 把本文件夹所有文件上传。
4. 等待自动构建。
5. 打开 Space 链接即可使用。

## 注意
AkShare 免费数据源在云端可能会因为网络策略失败。失败时程序会使用 `data/fallback_data.json` 备用数据。
