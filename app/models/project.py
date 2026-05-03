from pydantic import BaseModel
from typing import Optional, Dict, Any, List

class IntentRequest(BaseModel):
    description: str
    project_name: Optional[str] = "my_project"
    framework: Optional[str] = None
    features: Optional[List[str]] = None

class FileStructure(BaseModel):
    path: str
    content: str
    description: Optional[str] = None

class ProjectResponse(BaseModel):
    success: bool
    project_name: str
    files: List[FileStructure]
    dependencies: List[str]
    summary: str
    next_steps: List[str]
    warnings: Optional[List[str]] = None
