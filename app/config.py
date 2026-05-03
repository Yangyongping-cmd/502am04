from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    APP_NAME: str = "PyMorph IDE"
    DEBUG: bool = True
    API_KEY: Optional[str] = None
    MODEL_NAME: str = "gpt-4"
    PROJECT_OUTPUT_DIR: str = "generated_projects"
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
