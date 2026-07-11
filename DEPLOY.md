# 一键部署指南

## Windows 用户

### 首次部署
1. 解压项目到任意目录
2. 双击 **`一键部署.bat`**
3. 脚本会自动：
   - 检查 Python 3.10+
   - 创建虚拟环境（`.venv/`）
   - 安装所有依赖
   - 启动服务器并打开浏览器

### 日常启动
- 双击 **`启动剧情查看器.bat`**（使用已创建的虚拟环境）

---

## Linux / macOS 用户

### 首次部署
```bash
# 解压后进入项目目录
cd final_complete

# 赋予执行权限（如果需要）
chmod +x deploy.sh

# 一键部署
bash deploy.sh
```

### 日常启动
```bash
# 方式 1: 使用部署脚本
bash deploy.sh

# 方式 2: 手动激活虚拟环境后启动
source .venv/bin/activate
python -m uvicorn web.server:app --host 0.0.0.0 --port 8615
```

---

## 环境要求

- **Python**: 3.10 或更高版本
- **操作系统**: Windows 10+ / macOS 11+ / Ubuntu 20.04+
- **磁盘空间**: ~200MB（含虚拟环境）
- **网络**: 首次部署需要联网安装依赖

## 依赖清单

| 包 | 用途 | 版本 |
|----|------|------|
| fastapi | Web 框架 | ≥0.110.0 |
| uvicorn[standard] | ASGI 服务器 | ≥0.27.0 |
| jinja2 | 模板引擎 | ≥3.1.0 |
| requests | HTTP 客户端（更新器） | ≥2.31.0 |
| beautifulsoup4 | HTML 解析（更新器） | ≥4.12.0 |
| lxml | XML 解析（更新器） | ≥5.0.0 |

---

## 端口配置

默认端口 `8615`，可通过环境变量修改：

**Windows:**
```bat
set STAR_RAIL_PORT=9000
启动剧情查看器.bat
```

**Linux/macOS:**
```bash
export STAR_RAIL_PORT=9000
bash deploy.sh
```

---

## 常见问题

### Q: Python 未找到？
**A:** 安装 Python 3.10+ from https://www.python.org/downloads/  
Windows 安装时务必勾选 **"Add Python to PATH"**

### Q: 依赖安装失败？
**A:** 
1. 检查网络连接
2. 尝试使用国内镜像源：
   ```bash
   pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
   ```

### Q: 端口被占用？
**A:** 修改端口（见上方"端口配置"），或关闭占用 8615 端口的程序

### Q: 浏览器没有自动打开？
**A:** 手动访问 `http://localhost:8615`

### Q: 数据需要更新吗？
**A:** 项目已附带完整数据（585 任务），无需更新即可使用。  
如需更新，运行 `启动更新器(GUI).bat`

---

## 项目结构

```
final_complete/
├── 一键部署.bat              ← Windows 首次部署
├── deploy.sh                 ← Linux/macOS 首次部署
├── 启动剧情查看器.bat         ← Windows 日常启动
├── 启动更新器(GUI).bat        ← 数据更新器
├── 启动更新器(正式更新).bat
├── 启动更新器(测试模式).bat
├── requirements.txt          ← Python 依赖
├── web/                      ← Web 应用
├── data/                     ← 剧情数据（已附带）
├── updater/                  ← 数据更新器
└── ...
```

---

## 卸载

删除项目目录即可。虚拟环境（`.venv/`）包含在内，不会污染系统 Python。
