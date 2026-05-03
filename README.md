# PyMorph IDE

PyMorph 是一款突破性的集成开发环境，它彻底摒弃了传统的"代码补全"模式，转而采用"意图驱动开发"。

## 核心特性

- 🎯 **意图驱动开发**：只需输入自然语言描述，PyMorph 会自动生成完整的项目结构
- 🛠️ **多框架支持**：支持 FastAPI、Flask、Django 等主流 Python Web 框架
- 🔐 **智能功能检测**：自动识别用户认证、数据库、AWS S3 存储等需求
- 📦 **模块化代码生成**：生成结构清晰、可维护的代码模板
- 🌐 **现代化 Web 界面**：美观的用户界面，直观的操作体验

## 快速开始

### 1. 环境准备

确保您的系统已安装 Python 3.8+。

### 2. 克隆项目

```bash
cd 502am04
```

### 3. 创建虚拟环境

```bash
python -m venv venv
```

### 4. 激活虚拟环境

**Windows:**
```bash
venv\Scripts\activate
```

**Linux/Mac:**
```bash
source venv/bin/activate
```

### 5. 安装依赖

```bash
pip install -r requirements.txt
```

### 6. 配置环境变量

复制 `.env.example` 为 `.env` 并根据需要修改配置：

```bash
copy .env.example .env
```

### 7. 运行应用

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

或者使用 Python 直接运行：

```bash
python -m uvicorn app.main:app --reload
```

### 8. 访问应用

打开浏览器访问：http://localhost:8000

## 使用方法

1. 在"项目名称"字段中输入您的项目名称
2. （可选）从下拉菜单中选择目标框架（或让系统自动检测）
3. 在"项目描述"中用自然语言描述您的需求
4. 点击"生成项目"按钮
5. 查看生成的项目结构、文件内容和依赖

### 示例输入

**中文示例：**
```
写一个基于 FastAPI 的后端，需要用户认证，并连接到 AWS S3 存储图片
```

**英文示例：**
```
Create a FastAPI backend with user authentication and AWS S3 integration for image storage
```

## 项目结构

```
502am04/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 主应用入口
│   ├── config.py            # 应用配置
│   ├── models/              # 数据模型
│   │   ├── __init__.py
│   │   └── project.py       # 项目相关模型
│   ├── routers/             # API 路由
│   │   ├── __init__.py
│   │   └── intent.py        # 意图解析路由
│   └── services/            # 业务逻辑
│       ├── __init__.py
│       └── project_generator.py  # 项目生成服务
├── static/                  # 前端静态文件
│   ├── index.html           # 主页面
│   ├── style.css            # 样式文件
│   └── app.js               # 前端逻辑
├── .env.example             # 环境变量示例
├── requirements.txt         # Python 依赖
└── README.md               # 本文件
```

## API 文档

启动应用后，可以访问以下地址查看 API 文档：

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 主要 API 端点

#### POST /api/intent/parse

解析用户意图并生成项目结构。

**请求体：**
```json
{
  "description": "写一个基于 FastAPI 的后端，需要用户认证",
  "project_name": "my_project",
  "framework": "fastapi"
}
```

**响应：**
```json
{
  "success": true,
  "project_name": "my_project",
  "files": [
    {
      "path": "main.py",
      "content": "...代码内容...",
      "description": "FastAPI 应用主入口文件"
    }
  ],
  "dependencies": ["fastapi", "uvicorn"],
  "summary": "项目摘要...",
  "next_steps": ["步骤1", "步骤2"]
}
```

## 支持的功能

PyMorph 可以检测并生成以下功能的代码：

| 功能 | 关键词示例 | 生成内容 |
|------|-----------|---------|
| 用户认证 | 认证、登录、JWT、auth | JWT 认证、用户注册/登录 API |
| AWS S3 | S3、文件存储、文件上传 | S3 上传/下载/删除 API |
| 数据库 | database、SQL、postgresql | SQLAlchemy 配置、数据模型 |
| 单元测试 | 测试、test、unittest | pytest 测试用例 |
| REST API | API、接口、REST | RESTful API 端点 |

## 扩展开发

### 添加新的框架支持

在 `app/services/project_generator.py` 中：

1. 在 `__init__` 方法的 `self.templates` 字典中添加新框架
2. 实现对应的生成方法（如 `_generate_new_framework_project`）

### 添加新的功能检测

在 `app/services/project_generator.py` 的 `_detect_features` 方法中：

1. 添加新的关键词检测逻辑
2. 在 `_get_additional_dependencies` 中添加相应依赖
3. 在 `_generate_fastapi_project` 等方法中添加相应代码生成逻辑

## 未来规划

- [ ] 集成 AI 模型（如 OpenAI GPT）进行智能代码生成
- [ ] 实现项目文件的直接下载功能
- [ ] 添加"自愈合"功能 - 自动检测并修复代码错误
- [ ] 支持更多编程语言和框架
- [ ] 添加实时协作功能
- [ ] 实现可视化项目结构编辑

## 技术栈

- **后端**: Python 3.8+, FastAPI, Uvicorn
- **前端**: 原生 HTML, CSS, JavaScript
- **数据验证**: Pydantic
- **配置管理**: python-dotenv

## 许可证

MIT License - 详见 LICENSE 文件

## 贡献

欢迎提交 Issue 和 Pull Request 来改进这个项目！

---

**让开发更简单，让创意更自由 - PyMorph IDE**
