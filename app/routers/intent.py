from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging

from app.models import IntentRequest, ProjectResponse, FileStructure
from app.services import project_generator

logger = logging.getLogger(__name__)
router = APIRouter()

class IntentRequest(BaseModel):
    description: str
    project_name: Optional[str] = "my_project"
    framework: Optional[str] = None
    features: Optional[List[str]] = None

class FileItem(BaseModel):
    path: str
    content: str
    description: Optional[str] = None

class ProjectResponse(BaseModel):
    success: bool
    project_name: str
    files: List[FileItem]
    dependencies: List[str]
    summary: str
    next_steps: List[str]
    warnings: Optional[List[str]] = None

@router.post("/parse", response_model=ProjectResponse)
async def parse_intent(request: IntentRequest):
    """
    解析用户意图，生成项目结构和代码
    
    这是 PyMorph 的核心端点，接收自然语言描述，
    分析用户需求，然后生成完整的项目结构。
    """
    try:
        logger.info(f"解析意图: {request.description[:50]}...")
        
        result = await project_generator.generate_project(
            description=request.description,
            project_name=request.project_name,
            framework=request.framework,
            features=request.features
        )
        
        logger.info(f"项目生成成功: {result.project_name}")
        return result
        
    except Exception as e:
        logger.error(f"意图解析失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"意图解析失败: {str(e)}")

@router.get("/test")
async def test_endpoint():
    """测试端点，用于检查服务是否正常运行"""
    return {"message": "PyMorph 意图解析服务运行正常"}
