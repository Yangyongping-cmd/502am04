import logging
from typing import Optional, List, Dict, Any
import re

from app.models import ProjectResponse, FileStructure
from app.services.self_healing_engine import (
    get_self_healing_engine,
    SelfHealingEngine,
    GenerationResult as HealingGenerationResult
)
from app.config import settings

logger = logging.getLogger(__name__)


class ProjectGenerator:
    """
    项目生成器（重构版）
    
    支持两种生成模式：
    1. LLM 驱动模式（推荐）- 使用大语言模型智能生成代码
    2. 模板模式（备用）- 使用硬编码模板
    
    同时集成自愈合功能，自动修复生成的代码错误。
    """
    
    def __init__(
        self,
        self_healing_engine: Optional[SelfHealingEngine] = None,
        use_llm: Optional[bool] = None,
        enable_self_healing: bool = True
    ):
        """
        初始化项目生成器
        
        Args:
            self_healing_engine: 自愈合引擎实例
            use_llm: 是否使用 LLM 模式（None 表示自动检测）
            enable_self_healing: 是否启用自愈合功能
        """
        self.self_healing_engine = self_healing_engine or get_self_healing_engine()
        self.enable_self_healing = enable_self_healing
        
        # 自动检测是否使用 LLM 模式
        if use_llm is None:
            # 检查是否有 API Key
            has_api_key = bool(settings.API_KEY or settings.OPENAI_API_KEY)
            self.use_llm = has_api_key
            logger.info(f"自动检测 LLM 模式: {'启用' if self.use_llm else '禁用'}（API Key 存在: {has_api_key}）")
        else:
            self.use_llm = use_llm
            logger.info(f"LLM 模式: {'启用' if self.use_llm else '禁用'}")
        
        # 旧模板系统的模板映射
        self.templates = {
            "fastapi": self._generate_fastapi_project_template,
            "flask": self._generate_flask_project_template,
            "django": self._generate_django_project_template,
        }
        
        logger.info("项目生成器初始化完成")
    
    async def generate_project(
        self,
        description: str,
        project_name: str,
        framework: Optional[str] = None,
        features: Optional[List[str]] = None,
        enable_healing: Optional[bool] = None
    ) -> ProjectResponse:
        """
        核心项目生成函数
        
        根据配置选择使用 LLM 模式或模板模式。
        
        Args:
            description: 用户的自然语言描述
            project_name: 项目名称
            framework: 指定的框架
            features: 功能列表（模板模式使用）
            enable_healing: 是否启用自愈合（覆盖实例设置）
        
        Returns:
            ProjectResponse 对象
        """
        logger.info(f"开始生成项目: {project_name}")
        logger.info(f"描述: {description[:100]}...")
        
        # 决定是否使用自愈合
        should_heal = enable_healing if enable_healing is not None else self.enable_self_healing
        
        if self.use_llm:
            # 使用 LLM 驱动模式
            return await self._generate_with_llm(
                description=description,
                project_name=project_name,
                framework=framework,
                enable_healing=should_heal
            )
        else:
            # 使用模板模式（备用）
            logger.warning("使用模板模式（备用），建议配置 API Key 以启用 LLM 模式")
            return await self._generate_with_template(
                description=description,
                project_name=project_name,
                framework=framework,
                features=features
            )
    
    async def _generate_with_llm(
        self,
        description: str,
        project_name: str,
        framework: Optional[str] = None,
        enable_healing: bool = True
    ) -> ProjectResponse:
        """
        使用 LLM 生成项目
        
        Args:
            description: 用户描述
            project_name: 项目名称
            framework: 框架
            enable_healing: 是否启用自愈合
        
        Returns:
            ProjectResponse 对象
        """
        logger.info(f"使用 LLM 模式生成项目: {project_name}")
        
        try:
            # 调用自愈合引擎的生成和修复功能
            result: HealingGenerationResult = await self.self_healing_engine.generate_and_heal(
                user_description=description,
                project_name=project_name,
                framework=framework,
                enable_healing=enable_healing
            )
            
            # 转换为旧的响应格式
            return self._convert_healing_result_to_response(result)
            
        except Exception as e:
            logger.error(f"LLM 模式生成失败: {str(e)}", exc_info=True)
            
            # 如果 LLM 失败，回退到模板模式
            logger.info("回退到模板模式...")
            return await self._generate_with_template(
                description=description,
                project_name=project_name,
                framework=framework
            )
    
    def _convert_healing_result_to_response(
        self,
        result: HealingGenerationResult
    ) -> ProjectResponse:
        """
        将自愈合引擎的结果转换为旧的响应格式
        
        Args:
            result: HealingGenerationResult 对象
        
        Returns:
            ProjectResponse 对象
        """
        # 转换文件列表
        files = []
        for file_info in result.files:
            files.append(FileStructure(
                path=file_info.get("path", ""),
                content=file_info.get("content", ""),
                description=file_info.get("description", "")
            ))
        
        # 构建摘要
        summary_parts = [result.summary]
        
        if result.healing_result:
            healing = result.healing_result
            if healing.success:
                summary_parts.append(f"\n\n✅ 自愈合成功！")
                summary_parts.append(f"修复尝试次数: {len(healing.attempts)}")
                summary_parts.append(f"总耗时: {healing.total_time_ms:.0f}ms")
            elif healing.attempts:
                summary_parts.append(f"\n\n⚠️ 自愈合完成但存在问题")
                summary_parts.append(f"尝试了 {len(healing.attempts)} 次修复")
                if healing.original_error:
                    summary_parts.append(f"原始错误: {healing.original_error[:100]}")
        
        summary = "\n".join(summary_parts)
        
        # 构建后续步骤
        next_steps = result.next_steps.copy()
        
        if result.healing_attempts > 0:
            next_steps.insert(0, f"💡 代码已通过 {result.healing_attempts} 次自愈合修复")
        
        return ProjectResponse(
            success=result.success,
            project_name=result.project_name,
            files=files,
            dependencies=result.dependencies,
            summary=summary,
            next_steps=next_steps
        )
    
    async def _generate_with_template(
        self,
        description: str,
        project_name: str,
        framework: Optional[str] = None,
        features: Optional[List[str]] = None
    ) -> ProjectResponse:
        """
        使用模板模式生成项目（备用方案）
        
        Args:
            description: 用户描述
            project_name: 项目名称
            framework: 框架
            features: 功能列表
        
        Returns:
            ProjectResponse 对象
        """
        logger.info(f"使用模板模式生成项目: {project_name}")
        
        # 分析用户描述，推断使用的框架和功能
        detected_framework = framework or self._detect_framework(description)
        detected_features = features or self._detect_features(description)
        
        logger.info(f"检测到框架: {detected_framework}")
        logger.info(f"检测到功能: {detected_features}")
        
        # 根据检测到的框架生成项目
        if detected_framework in self.templates:
            generator_func = self.templates[detected_framework]
            result = generator_func(project_name, detected_features, description)
        else:
            # 默认使用 FastAPI 模板
            result = self._generate_fastapi_project_template(project_name, detected_features, description)
        
        # 添加提示信息
        result.summary += "\n\n⚠️ 提示：当前使用模板模式（备用）"
        result.summary += "\n建议配置 OpenAI API Key 以启用智能 LLM 模式，获得更好的代码生成效果。"
        
        return result
    
    def _detect_framework(self, description: str) -> str:
        """根据用户描述检测使用的框架"""
        description_lower = description.lower()
        
        if "fastapi" in description_lower:
            return "fastapi"
        elif "flask" in description_lower:
            return "flask"
        elif "django" in description_lower:
            return "django"
        # 默认使用 FastAPI
        return "fastapi"
    
    def _detect_features(self, description: str) -> List[str]:
        """根据用户描述检测需要的功能"""
        features = []
        description_lower = description.lower()
        
        if any(word in description_lower for word in ["认证", "登录", "jwt", "用户认证", "auth"]):
            features.append("authentication")
        
        if any(word in description_lower for word in ["s3", "aws s3", "存储图片", "文件存储", "文件上传"]):
            features.append("s3_storage")
        
        if any(word in description_lower for word in ["数据库", "database", "sql", "postgresql", "mysql", "sqlite"]):
            features.append("database")
        
        if any(word in description_lower for word in ["api", "rest", "接口"]):
            features.append("api")
        
        if any(word in description_lower for word in ["测试", "test", "单元测试", "unittest"]):
            features.append("testing")
        
        return features
    
    def _generate_fastapi_project_template(
        self, 
        project_name: str, 
        features: List[str], 
        description: str
    ) -> ProjectResponse:
        """生成 FastAPI 项目结构（模板版本）"""
        files = []
        dependencies = ["fastapi", "uvicorn", "pydantic", "python-dotenv"]
        
        # 基础项目文件
        files.append(FileStructure(
            path="main.py",
            content=self._generate_fastapi_main_template(features),
            description="FastAPI 应用主入口文件"
        ))
        
        files.append(FileStructure(
            path="requirements.txt",
            content="\n".join(dependencies + self._get_additional_dependencies_template(features)),
            description="项目依赖文件"
        ))
        
        files.append(FileStructure(
            path=".env.example",
            content=self._generate_env_example_template(features),
            description="环境变量示例文件"
        ))
        
        # 根据功能添加更多文件
        if "authentication" in features:
            files.append(FileStructure(
                path="app/auth.py",
                content=self._generate_auth_module_template(),
                description="用户认证模块"
            ))
        
        if "s3_storage" in features:
            files.append(FileStructure(
                path="app/s3_service.py",
                content=self._generate_s3_module_template(),
                description="AWS S3 存储服务"
            ))
        
        if "database" in features:
            files.append(FileStructure(
                path="app/database.py",
                content=self._generate_database_module_template(),
                description="数据库连接和配置"
            ))
            
            files.append(FileStructure(
                path="app/models.py",
                content=self._generate_models_module_template(),
                description="数据模型定义"
            ))
        
        if "testing" in features:
            files.append(FileStructure(
                path="tests/test_main.py",
                content=self._generate_test_file_template(),
                description="单元测试文件"
            ))
        
        # 生成项目摘要
        summary = self._generate_summary_template(project_name, "FastAPI", features, description)
        next_steps = self._generate_next_steps_template(features)
        
        return ProjectResponse(
            success=True,
            project_name=project_name,
            files=files,
            dependencies=dependencies + self._get_additional_dependencies_template(features),
            summary=summary,
            next_steps=next_steps
        )
    
    def _generate_fastapi_main_template(self, features: List[str]) -> str:
        """生成 FastAPI 主应用代码"""
        imports = [
            "from fastapi import FastAPI",
            "from fastapi.middleware.cors import CORSMiddleware",
            "import uvicorn",
        ]
        
        if "authentication" in features:
            imports.append("from app.auth import router as auth_router")
        
        if "s3_storage" in features:
            imports.append("from app.s3_service import router as s3_router")
        
        app_code = [
            "",
            "app = FastAPI(title=\"PyMorph Generated API\")",
            "",
            "# 配置 CORS",
            "app.add_middleware(",
            "    CORSMiddleware,",
            "    allow_origins=[\"*\"],",
            "    allow_credentials=True,",
            "    allow_methods=[\"*\"],",
            "    allow_headers=[\"*\"],",
            ")",
            "",
        ]
        
        if "authentication" in features:
            app_code.append("app.include_router(auth_router, prefix=\"/auth\", tags=[\"认证\"])")
        
        if "s3_storage" in features:
            app_code.append("app.include_router(s3_router, prefix=\"/s3\", tags=[\"文件存储\"])")
        
        app_code.extend([
            "",
            "@app.get(\"/\")",
            "async def root():",
            "    return {\"message\": \"欢迎使用 PyMorph 生成的 API\"}",
            "",
            "@app.get(\"/health\")",
            "async def health_check():",
            "    return {\"status\": \"healthy\"}",
            "",
            "if __name__ == \"__main__\":",
            "    uvicorn.run(app, host=\"0.0.0.0\", port=8000)",
            "",
        ])
        
        return "\n".join(imports + app_code)
    
    def _generate_auth_module_template(self) -> str:
        """生成用户认证模块"""
        return '''from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext

router = APIRouter()

SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

fake_users_db = {}

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class User(BaseModel):
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    disabled: Optional[bool] = None

class UserInDB(User):
    hashed_password: str

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

@router.post("/token", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    user = fake_users_db.get(form_data.username)
    if not user or not verify_password(form_data.password, user.get("hashed_password", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": form_data.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/register")
async def register(username: str, password: str, email: Optional[str] = None):
    if username in fake_users_db:
        raise HTTPException(status_code=400, detail="用户名已存在")
    
    hashed_password = get_password_hash(password)
    fake_users_db[username] = {
        "username": username,
        "email": email,
        "hashed_password": hashed_password,
        "disabled": False
    }
    
    return {"message": "用户注册成功", "username": username}
'''
    
    def _generate_s3_module_template(self) -> str:
        """生成 S3 存储服务模块"""
        return '''from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, List
import os
import uuid
from datetime import datetime

router = APIRouter()

class S3Config(BaseModel):
    aws_access_key_id: str
    aws_secret_access_key: str
    aws_region: str = "us-east-1"
    bucket_name: str

class MockS3Service:
    def __init__(self):
        self.storage = {}
    
    async def upload_file(self, file: UploadFile, bucket: str) -> dict:
        file_id = str(uuid.uuid4())
        file_extension = os.path.splitext(file.filename)[1] if file.filename else ""
        key = f"{datetime.now().strftime('%Y/%m/%d')}/{file_id}{file_extension}"
        
        content = await file.read()
        
        if bucket not in self.storage:
            self.storage[bucket] = {}
        
        self.storage[bucket][key] = {
            "content": content,
            "filename": file.filename,
            "content_type": file.content_type,
            "size": len(content),
            "upload_time": datetime.now().isoformat()
        }
        
        return {
            "bucket": bucket,
            "key": key,
            "filename": file.filename,
            "url": f"https://{bucket}.s3.amazonaws.com/{key}",
            "size": len(content)
        }
    
    async def get_file(self, bucket: str, key: str) -> Optional[dict]:
        if bucket not in self.storage or key not in self.storage[bucket]:
            return None
        return self.storage[bucket][key]
    
    async def delete_file(self, bucket: str, key: str) -> bool:
        if bucket in self.storage and key in self.storage[bucket]:
            del self.storage[bucket][key]
            return True
        return False

s3_service = MockS3Service()

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    bucket: str = "default-bucket"
):
    try:
        result = await s3_service.upload_file(file, bucket)
        return JSONResponse(
            status_code=200,
            content={
                "success": True,
                "message": "文件上传成功",
                "data": result
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件上传失败: {str(e)}")

@router.get("/files/{bucket}/{key:path}")
async def get_file_info(bucket: str, key: str):
    file_info = await s3_service.get_file(bucket, key)
    if not file_info:
        raise HTTPException(status_code=404, detail="文件不存在")
    
    return {
        "success": True,
        "data": {
            "bucket": bucket,
            "key": key,
            "filename": file_info["filename"],
            "content_type": file_info["content_type"],
            "size": file_info["size"],
            "upload_time": file_info["upload_time"]
        }
    }

@router.delete("/files/{bucket}/{key:path}")
async def delete_file(bucket: str, key: str):
    deleted = await s3_service.delete_file(bucket, key)
    if not deleted:
        raise HTTPException(status_code=404, detail="文件不存在")
    
    return {"success": True, "message": "文件删除成功"}
'''
    
    def _generate_database_module_template(self) -> str:
        """生成数据库模块"""
        return '''from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./test.db"
)

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    Base.metadata.create_all(bind=engine)
    print("数据库初始化完成")
'''
    
    def _generate_models_module_template(self) -> str:
        """生成数据模型模块"""
        return '''from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
from app.database import Base

class User(Base):
    """用户模型"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(100))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<User {self.username}>"

class FileStorage(Base):
    """文件存储模型"""
    __tablename__ = "file_storage"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    original_name = Column(String(255))
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer)
    content_type = Column(String(100))
    bucket_name = Column(String(100))
    s3_key = Column(String(500))
    s3_url = Column(String(500))
    uploaded_by = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<FileStorage {self.filename}>"
'''
    
    def _generate_test_file_template(self) -> str:
        """生成测试文件"""
        return '''import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

class TestHealthCheck:
    """健康检查测试"""
    
    def test_health_check_endpoint(self):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
    
    def test_root_endpoint(self):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data

def test_api_structure():
    endpoints_to_test = [
        ("/", "GET"),
        ("/health", "GET"),
    ]
    
    for endpoint, method in endpoints_to_test:
        if method == "GET":
            response = client.get(endpoint)
        else:
            response = client.post(endpoint)
        
        assert response.status_code != 404
'''
    
    def _generate_env_example_template(self, features: List[str]) -> str:
        """生成环境变量示例文件"""
        lines = [
            "# PyMorph 项目环境变量配置",
            "# 复制此文件为 .env 并填写实际值",
            "",
            "# 应用配置",
            "APP_NAME=PyMorph Generated Project",
            "DEBUG=true",
            "SECRET_KEY=your-secret-key-here-change-in-production",
            "",
        ]
        
        if "database" in features:
            lines.extend([
                "# 数据库配置",
                "DATABASE_URL=sqlite:///./app.db",
                "# PostgreSQL 示例: postgresql://user:pass@localhost/dbname",
                "",
            ])
        
        if "s3_storage" in features:
            lines.extend([
                "# AWS S3 配置",
                "AWS_ACCESS_KEY_ID=your-access-key-id",
                "AWS_SECRET_ACCESS_KEY=your-secret-access-key",
                "AWS_REGION=us-east-1",
                "S3_BUCKET_NAME=your-bucket-name",
                "",
            ])
        
        if "authentication" in features:
            lines.extend([
                "# JWT 配置",
                "JWT_SECRET=your-jwt-secret-key",
                "JWT_ALGORITHM=HS256",
                "ACCESS_TOKEN_EXPIRE_MINUTES=30",
                "",
            ])
        
        return "\n".join(lines)
    
    def _generate_flask_project_template(
        self, 
        project_name: str, 
        features: List[str], 
        description: str
    ) -> ProjectResponse:
        """生成 Flask 项目结构"""
        files = [
            FileStructure(
                path="app.py",
                content="from flask import Flask, jsonify\n\napp = Flask(__name__)\n\n@app.route('/')\ndef index():\n    return jsonify({'message': 'Hello from PyMorph!'})\n\n@app.route('/health')\ndef health():\n    return jsonify({'status': 'healthy'})\n\nif __name__ == '__main__':\n    app.run(debug=True, host='0.0.0.0', port=5000)\n",
                description="Flask 应用主入口"
            ),
            FileStructure(
                path="requirements.txt",
                content="flask==3.0.0\npython-dotenv\n",
                description="项目依赖"
            )
        ]
        
        return ProjectResponse(
            success=True,
            project_name=project_name,
            files=files,
            dependencies=["flask"],
            summary=f"已为您生成 Flask 项目: {project_name}",
            next_steps=[
                "1. 创建虚拟环境: python -m venv venv",
                "2. 激活虚拟环境",
                "3. 安装依赖: pip install -r requirements.txt",
                "4. 运行应用: python app.py"
            ]
        )
    
    def _generate_django_project_template(
        self, 
        project_name: str, 
        features: List[str], 
        description: str
    ) -> ProjectResponse:
        """生成 Django 项目结构"""
        files = [
            FileStructure(
                path="manage.py",
                content="#!/usr/bin/env python\n\"\"\"Django's command-line utility for administrative tasks.\"\"\"\nimport os\nimport sys\n\ndef main():\n    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')\n    try:\n        from django.core.management import execute_from_command_line\n    except ImportError as exc:\n        raise ImportError(\n            \"Couldn't import Django. Are you sure it's installed?\"\n        ) from exc\n    execute_from_command_line(sys.argv)\n\nif __name__ == '__main__':\n    main()\n",
                description="Django 管理脚本"
            ),
            FileStructure(
                path="requirements.txt",
                content="Django==4.2.7\ndjango-rest-framework\npython-dotenv\n",
                description="项目依赖"
            )
        ]
        
        return ProjectResponse(
            success=True,
            project_name=project_name,
            files=files,
            dependencies=["Django"],
            summary=f"已为您生成 Django 项目: {project_name}",
            next_steps=[
                "1. 创建虚拟环境: python -m venv venv",
                "2. 激活虚拟环境",
                "3. 安装依赖: pip install -r requirements.txt",
                "4. 运行迁移: python manage.py migrate",
                "5. 启动开发服务器: python manage.py runserver"
            ]
        )
    
    def _get_additional_dependencies_template(self, features: List[str]) -> List[str]:
        """根据功能获取额外的依赖"""
        deps = []
        
        if "authentication" in features:
            deps.extend(["python-jose[cryptography]", "passlib[bcrypt]", "python-multipart"])
        
        if "s3_storage" in features:
            deps.extend(["boto3", "botocore", "python-multipart"])
        
        if "database" in features:
            deps.extend(["sqlalchemy", "alembic", "pymysql", "psycopg2-binary"])
        
        if "testing" in features:
            deps.extend(["pytest", "pytest-asyncio", "httpx"])
        
        return deps
    
    def _generate_summary_template(
        self, 
        project_name: str, 
        framework: str, 
        features: List[str], 
        description: str
    ) -> str:
        """生成项目摘要"""
        feature_map = {
            "authentication": "用户认证",
            "s3_storage": "AWS S3 文件存储",
            "database": "数据库集成",
            "api": "RESTful API",
            "testing": "单元测试"
        }
        
        detected_features = [feature_map.get(f, f) for f in features]
        
        summary_parts = [
            f"项目名称: {project_name}",
            f"使用框架: {framework}",
        ]
        
        if detected_features:
            summary_parts.append(f"包含功能: {', '.join(detected_features)}")
        
        summary_parts.append(f"")
        summary_parts.append(f"根据您的描述: {description[:100]}...")
        
        return "\n".join(summary_parts)
    
    def _generate_next_steps_template(self, features: List[str]) -> List[str]:
        """生成后续步骤"""
        steps = [
            "1. 创建并激活虚拟环境",
            "2. 安装依赖: pip install -r requirements.txt",
            "3. 复制 .env.example 为 .env 并配置环境变量",
        ]
        
        if "database" in features:
            steps.append("4. 配置数据库连接并运行迁移")
        
        steps.extend([
            "5. 运行开发服务器",
            "6. 根据实际需求修改和扩展代码"
        ])
        
        if "testing" in features:
            steps.append("7. 运行测试: pytest")
        
        return steps


# 创建全局实例
project_generator: Optional[ProjectGenerator] = None


def get_project_generator() -> ProjectGenerator:
    """获取全局项目生成器实例"""
    global project_generator
    
    if project_generator is None:
        project_generator = ProjectGenerator()
    
    return project_generator


def set_project_generator(generator: ProjectGenerator):
    """设置全局项目生成器（用于测试）"""
    global project_generator
    project_generator = generator


# 导出核心函数（保持向后兼容）
async def generate_project(
    description: str,
    project_name: str,
    framework: Optional[str] = None,
    features: Optional[List[str]] = None
) -> ProjectResponse:
    return await get_project_generator().generate_project(
        description, project_name, framework, features
    )
