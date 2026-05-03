"""
PyMorph 服务模块

包含以下核心服务：
- llm_client: 大语言模型客户端
- prompt_engine: 智能 Prompt 模板引擎
- code_executor: 代码执行引擎
- self_healing_engine: 自愈合引擎
- project_generator: 项目生成器（统一入口）
"""

# 导入各个服务模块
from app.services.llm_client import (
    LLMClient,
    LLMResponse,
    LLMServiceError,
    LLMResponseParseError,
    get_llm_client,
    set_llm_client
)

from app.services.prompt_engine import (
    PromptEngine,
    PromptResult,
    get_prompt_engine,
    set_prompt_engine
)

from app.services.code_executor import (
    CodeExecutor,
    ExecutionResult,
    SyntaxCheckResult,
    get_code_executor,
    set_code_executor
)

from app.services.self_healing_engine import (
    SelfHealingEngine,
    HealingAttempt,
    HealingResult,
    GenerationResult,
    get_self_healing_engine,
    set_self_healing_engine
)

from app.services.project_generator import (
    ProjectGenerator,
    get_project_generator,
    set_project_generator,
    generate_project
)

__all__ = [
    # LLM 客户端
    "LLMClient",
    "LLMResponse",
    "LLMServiceError",
    "LLMResponseParseError",
    "get_llm_client",
    "set_llm_client",
    
    # Prompt 引擎
    "PromptEngine",
    "PromptResult",
    "get_prompt_engine",
    "set_prompt_engine",
    
    # 代码执行器
    "CodeExecutor",
    "ExecutionResult",
    "SyntaxCheckResult",
    "get_code_executor",
    "set_code_executor",
    
    # 自愈合引擎
    "SelfHealingEngine",
    "HealingAttempt",
    "HealingResult",
    "GenerationResult",
    "get_self_healing_engine",
    "set_self_healing_engine",
    
    # 项目生成器
    "ProjectGenerator",
    "get_project_generator",
    "set_project_generator",
    "generate_project",
]
