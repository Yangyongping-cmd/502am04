from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    """应用配置"""
    
    # 基础配置
    APP_NAME: str = "PyMorph IDE"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    
    # LLM 配置 (OpenAI 兼容)
    API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    MODEL_NAME: str = "gpt-4"
    OPENAI_BASE_URL: Optional[str] = None
    
    # LLM 高级配置
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 8000
    LLM_TIMEOUT: int = 120
    
    # 自愈合配置
    SELF_HEALING_ENABLED: bool = True
    MAX_HEALING_ATTEMPTS: int = 5
    EXECUTION_TIMEOUT: int = 30
    
    # 项目配置
    PROJECT_OUTPUT_DIR: str = "generated_projects"
    TEMP_DIR: Optional[str] = None
    
    # 安全配置
    SANDBOX_ENABLED: bool = True
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"
    
    def get_openai_api_key(self) -> Optional[str]:
        """获取 OpenAI API Key（优先使用 OPENAI_API_KEY）"""
        return self.OPENAI_API_KEY or self.API_KEY
    
    def is_llm_available(self) -> bool:
        """检查 LLM 是否可用"""
        return bool(self.get_openai_api_key())


settings = Settings()
