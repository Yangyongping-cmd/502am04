import logging
import traceback
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
import json

from app.services.llm_client import (
    get_llm_client,
    LLMClient,
    LLMServiceError,
    LLMResponseParseError
)
from app.services.prompt_engine import (
    get_prompt_engine,
    PromptEngine,
    PromptResult
)
from app.services.code_executor import (
    get_code_executor,
    CodeExecutor,
    ExecutionResult,
    SyntaxCheckResult
)

logger = logging.getLogger(__name__)


@dataclass
class HealingAttempt:
    """一次修复尝试的记录"""
    attempt_number: int
    error_message: str
    stack_trace: str
    fix_analysis: Dict[str, Any]
    files_modified: List[Dict[str, Any]]
    execution_result: Optional[ExecutionResult] = None
    success: bool = False
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class HealingResult:
    """自愈合过程的最终结果"""
    success: bool
    original_error: Optional[str] = None
    original_stack_trace: Optional[str] = None
    attempts: List[HealingAttempt] = field(default_factory=list)
    max_attempts_reached: bool = False
    final_files: List[Dict[str, Any]] = field(default_factory=list)
    total_time_ms: float = 0.0
    summary: str = ""


@dataclass
class GenerationResult:
    """项目生成结果"""
    success: bool
    project_name: str
    files: List[Dict[str, Any]]
    dependencies: List[str]
    summary: str
    next_steps: List[str]
    env_vars: Dict[str, str] = field(default_factory=dict)
    framework: str = "fastapi"
    healing_attempts: int = 0
    healing_result: Optional[HealingResult] = None
    raw_llm_response: Optional[Dict[str, Any]] = None


class SelfHealingEngine:
    """
    自愈合引擎
    
    实现"生成-执行-反馈"的闭环系统：
    1. 调用 LLM 生成代码
    2. 执行代码，捕获错误
    3. 如果有错误，调用 LLM 分析并修复
    4. 循环直到成功或达到最大尝试次数
    """
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        prompt_engine: Optional[PromptEngine] = None,
        code_executor: Optional[CodeExecutor] = None,
        max_healing_attempts: int = 5,
        enable_self_healing: bool = True
    ):
        """
        初始化自愈合引擎
        
        Args:
            llm_client: LLM 客户端
            prompt_engine: Prompt 引擎
            code_executor: 代码执行器
            max_healing_attempts: 最大修复尝试次数
            enable_self_healing: 是否启用自愈合功能
        """
        self.llm_client = llm_client or get_llm_client()
        self.prompt_engine = prompt_engine or get_prompt_engine()
        self.code_executor = code_executor or get_code_executor()
        self.max_healing_attempts = max_healing_attempts
        self.enable_self_healing = enable_self_healing
        
        logger.info(f"自愈合引擎初始化完成，最大修复尝试次数: {max_healing_attempts}")
    
    async def generate_and_heal(
        self,
        user_description: str,
        project_name: str,
        framework: Optional[str] = None,
        enable_healing: Optional[bool] = None
    ) -> GenerationResult:
        """
        生成项目并自动修复错误
        
        Args:
            user_description: 用户的自然语言描述
            project_name: 项目名称
            framework: 指定框架
            enable_healing: 是否启用自愈合（覆盖实例设置）
        
        Returns:
            GenerationResult 对象
        """
        start_time = datetime.now()
        should_heal = enable_healing if enable_healing is not None else self.enable_self_healing
        
        logger.info(f"开始生成项目: {project_name}")
        logger.info(f"自愈合功能: {'启用' if should_heal else '禁用'}")
        
        try:
            # 第一步：调用 LLM 生成项目
            generation_result = await self._generate_project(
                user_description=user_description,
                project_name=project_name,
                framework=framework
            )
            
            if not generation_result.success:
                logger.error("项目生成失败")
                return generation_result
            
            # 第二步：如果启用自愈合，执行并修复
            if should_heal:
                healing_result = await self._heal_project(
                    files=generation_result.files,
                    project_name=project_name
                )
                
                generation_result.healing_result = healing_result
                generation_result.healing_attempts = len(healing_result.attempts)
                
                # 如果修复成功，使用修复后的文件
                if healing_result.success and healing_result.final_files:
                    generation_result.files = healing_result.final_files
                    generation_result.summary += f"\n\n✅ 自愈合成功：经过 {len(healing_result.attempts)} 次修复尝试"
            
            total_time = (datetime.now() - start_time).total_seconds() * 1000
            logger.info(f"项目生成完成，总耗时: {total_time:.2f}ms")
            
            return generation_result
            
        except Exception as e:
            logger.error(f"生成项目时发生错误: {str(e)}", exc_info=True)
            
            return GenerationResult(
                success=False,
                project_name=project_name,
                files=[],
                dependencies=[],
                summary=f"生成失败: {str(e)}",
                next_steps=["请检查错误信息并重试"]
            )
    
    async def _generate_project(
        self,
        user_description: str,
        project_name: str,
        framework: Optional[str] = None
    ) -> GenerationResult:
        """
        调用 LLM 生成项目
        
        Args:
            user_description: 用户描述
            project_name: 项目名称
            framework: 框架
        
        Returns:
            GenerationResult 对象
        """
        logger.info(f"调用 LLM 生成项目: {project_name}")
        
        # 构建 Prompt
        prompt_result = self.prompt_engine.build_project_generation_prompt(
            user_description=user_description,
            project_name=project_name,
            framework=framework
        )
        
        try:
            # 调用 LLM 生成 JSON 响应
            llm_response = await self.llm_client.generate_json(
                user_prompt=prompt_result.user_prompt,
                system_prompt=prompt_result.system_prompt,
                temperature=0.7,
                max_tokens=8000
            )
            
            logger.info("LLM 项目生成响应接收成功")
            
            # 解析响应
            return self._parse_generation_response(
                llm_response,
                project_name=project_name
            )
            
        except LLMResponseParseError as e:
            logger.error(f"LLM 响应解析失败: {str(e)}")
            return GenerationResult(
                success=False,
                project_name=project_name,
                files=[],
                dependencies=[],
                summary=f"LLM 响应解析失败: {str(e)}",
                next_steps=["请重试"]
            )
        except LLMServiceError as e:
            logger.error(f"LLM 服务错误: {str(e)}")
            return GenerationResult(
                success=False,
                project_name=project_name,
                files=[],
                dependencies=[],
                summary=f"LLM 服务错误: {str(e)}",
                next_steps=["请检查 API 配置并重试"]
            )
    
    def _parse_generation_response(
        self,
        response: Dict[str, Any],
        project_name: str
    ) -> GenerationResult:
        """
        解析 LLM 的生成响应
        
        Args:
            response: LLM 的 JSON 响应
            project_name: 项目名称
        
        Returns:
            GenerationResult 对象
        """
        try:
            # 提取文件列表
            files = response.get("files", [])
            if isinstance(files, list):
                # 确保每个文件都有必要的字段
                processed_files = []
                for file_info in files:
                    processed_file = {
                        "path": file_info.get("path", ""),
                        "content": file_info.get("content", ""),
                        "description": file_info.get("description", "")
                    }
                    processed_files.append(processed_file)
                files = processed_files
            else:
                files = []
            
            # 提取依赖
            dependencies = response.get("dependencies", [])
            if not isinstance(dependencies, list):
                dependencies = []
            
            # 提取环境变量
            env_vars = response.get("env_vars", {})
            if not isinstance(env_vars, dict):
                env_vars = {}
            
            # 提取摘要
            summary = response.get("summary", f"项目 {project_name} 已生成")
            
            # 提取后续步骤
            next_steps = response.get("next_steps", [
                "1. 创建虚拟环境",
                "2. 安装依赖",
                "3. 运行应用"
            ])
            if not isinstance(next_steps, list):
                next_steps = ["运行应用"]
            
            # 提取框架
            framework = response.get("framework", "fastapi")
            
            return GenerationResult(
                success=True,
                project_name=project_name,
                files=files,
                dependencies=dependencies,
                summary=summary,
                next_steps=next_steps,
                env_vars=env_vars,
                framework=framework,
                raw_llm_response=response
            )
            
        except Exception as e:
            logger.error(f"解析生成响应失败: {str(e)}", exc_info=True)
            return GenerationResult(
                success=False,
                project_name=project_name,
                files=[],
                dependencies=[],
                summary=f"解析响应失败: {str(e)}",
                next_steps=["请重试"]
            )
    
    async def _heal_project(
        self,
        files: List[Dict[str, Any]],
        project_name: str
    ) -> HealingResult:
        """
        执行自愈合循环
        
        Args:
            files: 项目文件列表
            project_name: 项目名称
        
        Returns:
            HealingResult 对象
        """
        logger.info(f"开始自愈合过程: {project_name}")
        start_time = datetime.now()
        
        current_files = files.copy()
        attempts: List[HealingAttempt] = []
        original_error = None
        original_stack_trace = None
        
        for attempt in range(1, self.max_healing_attempts + 1):
            logger.info(f"自愈合尝试 {attempt}/{self.max_healing_attempts}")
            
            # 第一步：语法检查
            syntax_results = self.code_executor.check_all_files_syntax(current_files)
            syntax_errors = []
            
            for path, result in syntax_results.items():
                if not result.is_valid:
                    for error in result.errors:
                        syntax_errors.append({
                            "file": path,
                            "error": error
                        })
            
            if syntax_errors:
                logger.warning(f"发现 {len(syntax_errors)} 个语法错误")
                
                # 构建语法错误信息
                error_message = "语法错误:\n" + "\n".join(
                    [f"{e['file']}: {e['error'].get('message', '未知错误')}" 
                     for e in syntax_errors]
                )
                
                # 调用 LLM 修复语法错误
                fix_result = await self._request_fix(
                    error_message=error_message,
                    stack_trace="",
                    files_context=current_files,
                    project_name=project_name,
                    attempt_count=attempt
                )
                
                if fix_result:
                    # 应用修复
                    current_files = self._apply_fix(current_files, fix_result)
                    
                    attempts.append(HealingAttempt(
                        attempt_number=attempt,
                        error_message=error_message,
                        stack_trace="",
                        fix_analysis=fix_result.get("analysis", {}),
                        files_modified=fix_result.get("files_to_modify", []),
                        success=False  # 还需要验证
                    ))
                    
                    # 继续下一次循环验证
                    continue
            
            # 第二步：尝试执行（如果有入口文件）
            execution_result = None
            main_file = self._find_main_file(current_files)
            
            if main_file:
                logger.info(f"尝试执行主文件: {main_file['path']}")
                
                # 写入文件到临时目录
                self.code_executor.write_files(current_files)
                
                # 执行文件
                file_path = self.code_executor.work_dir + "/" + main_file["path"]
                execution_result = await self.code_executor.execute_python_file(file_path)
                
                if execution_result.success:
                    logger.info("执行成功！自愈合完成")
                    
                    # 记录最后一次尝试为成功
                    if attempts:
                        attempts[-1].success = True
                        attempts[-1].execution_result = execution_result
                    
                    total_time = (datetime.now() - start_time).total_seconds() * 1000
                    
                    return HealingResult(
                        success=True,
                        original_error=original_error,
                        original_stack_trace=original_stack_trace,
                        attempts=attempts,
                        max_attempts_reached=False,
                        final_files=current_files,
                        total_time_ms=total_time,
                        summary=f"成功修复！经过 {len(attempts)} 次尝试"
                    )
                else:
                    # 执行失败，记录错误
                    error_message = execution_result.exception_message or execution_result.stderr
                    stack_trace = execution_result.stack_trace or execution_result.stderr
                    
                    if original_error is None:
                        original_error = error_message
                        original_stack_trace = stack_trace
                    
                    logger.warning(f"执行失败: {error_message[:100]}")
                    
                    # 收集相关文件
                    relevant_files = self.code_executor.collect_relevant_files(
                        stack_trace or "",
                        current_files
                    )
                    
                    # 调用 LLM 修复
                    fix_result = await self._request_fix(
                        error_message=error_message,
                        stack_trace=stack_trace,
                        files_context=relevant_files if relevant_files else current_files,
                        project_name=project_name,
                        attempt_count=attempt
                    )
                    
                    if fix_result:
                        # 应用修复
                        current_files = self._apply_fix(current_files, fix_result)
                        
                        attempts.append(HealingAttempt(
                            attempt_number=attempt,
                            error_message=error_message,
                            stack_trace=stack_trace,
                            fix_analysis=fix_result.get("analysis", {}),
                            files_modified=fix_result.get("files_to_modify", []),
                            execution_result=execution_result,
                            success=False
                        ))
                    else:
                        # 无法获取修复，记录失败
                        attempts.append(HealingAttempt(
                            attempt_number=attempt,
                            error_message=error_message,
                            stack_trace=stack_trace,
                            fix_analysis={},
                            files_modified=[],
                            execution_result=execution_result,
                            success=False
                        ))
                        break
            else:
                # 没有找到主文件，无法执行测试
                logger.warning("未找到主文件，跳过执行测试")
                break
        
        # 达到最大尝试次数或无法继续
        total_time = (datetime.now() - start_time).total_seconds() * 1000
        
        return HealingResult(
            success=False,
            original_error=original_error,
            original_stack_trace=original_stack_trace,
            attempts=attempts,
            max_attempts_reached=len(attempts) >= self.max_healing_attempts,
            final_files=current_files,
            total_time_ms=total_time,
            summary=f"自愈合未能完全成功。尝试了 {len(attempts)} 次修复。"
        )
    
    def _find_main_file(self, files: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        查找主入口文件
        
        Args:
            files: 文件列表
        
        Returns:
            主文件信息或 None
        """
        # 优先级：main.py > app.py > __init__.py > 其他 .py 文件
        priority_order = ["main.py", "app.py", "__init__.py"]
        
        for priority_name in priority_order:
            for file_info in files:
                path = file_info.get("path", "")
                if path == priority_name or path.endswith("/" + priority_name):
                    return file_info
        
        # 没找到优先级文件，返回第一个 .py 文件
        for file_info in files:
            path = file_info.get("path", "")
            if path.endswith(".py"):
                return file_info
        
        return None
    
    async def _request_fix(
        self,
        error_message: str,
        stack_trace: str,
        files_context: List[Dict[str, Any]],
        project_name: str,
        attempt_count: int
    ) -> Optional[Dict[str, Any]]:
        """
        请求 LLM 修复错误
        
        Args:
            error_message: 错误信息
            stack_trace: 堆栈跟踪
            files_context: 相关文件内容
            project_name: 项目名称
            attempt_count: 尝试次数
        
        Returns:
            修复方案或 None
        """
        logger.info(f"请求 LLM 修复错误 (尝试 {attempt_count})")
        
        # 构建修复 Prompt
        prompt_result = self.prompt_engine.build_error_fix_prompt(
            error_message=error_message,
            stack_trace=stack_trace,
            files_context=files_context,
            project_name=project_name,
            attempt_count=attempt_count
        )
        
        try:
            # 调用 LLM
            fix_response = await self.llm_client.generate_json(
                user_prompt=prompt_result.user_prompt,
                system_prompt=prompt_result.system_prompt,
                temperature=0.5,  # 修复时使用较低的温度
                max_tokens=4000
            )
            
            logger.info("LLM 修复响应接收成功")
            return fix_response
            
        except Exception as e:
            logger.error(f"请求修复失败: {str(e)}")
            return None
    
    def _apply_fix(
        self,
        current_files: List[Dict[str, Any]],
        fix_result: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        应用修复方案到文件
        
        Args:
            current_files: 当前文件列表
            fix_result: LLM 返回的修复结果
        
        Returns:
            更新后的文件列表
        """
        updated_files = current_files.copy()
        
        # 优先使用 complete_files（完整文件）
        complete_files = fix_result.get("complete_files", [])
        for complete_file in complete_files:
            path = complete_file.get("path", "")
            content = complete_file.get("content", "")
            
            if path and content:
                # 查找并替换现有文件
                found = False
                for i, file_info in enumerate(updated_files):
                    if file_info.get("path") == path:
                        updated_files[i] = {
                            "path": path,
                            "content": content,
                            "description": file_info.get("description", "")
                        }
                        found = True
                        logger.info(f"已更新文件: {path}")
                        break
                
                if not found:
                    # 添加新文件
                    updated_files.append({
                        "path": path,
                        "content": content,
                        "description": ""
                    })
                    logger.info(f"已添加新文件: {path}")
        
        # 如果没有 complete_files，尝试使用 files_to_modify（补丁方式）
        if not complete_files:
            files_to_modify = fix_result.get("files_to_modify", [])
            for modification in files_to_modify:
                path = modification.get("path", "")
                fixed_code = modification.get("fixed_code", "")
                original_code = modification.get("original_code", "")
                
                if path and fixed_code:
                    # 查找文件
                    for i, file_info in enumerate(updated_files):
                        if file_info.get("path") == path:
                            current_content = file_info.get("content", "")
                            
                            # 尝试替换原始代码片段
                            if original_code and original_code in current_content:
                                new_content = current_content.replace(original_code, fixed_code)
                                updated_files[i] = {
                                    "path": path,
                                    "content": new_content,
                                    "description": file_info.get("description", "")
                                }
                                logger.info(f"已修补文件: {path}")
                            else:
                                # 如果找不到原始代码，使用完整的 fixed_code（如果它看起来是完整文件）
                                if len(fixed_code) > 500 and "\n" in fixed_code:
                                    updated_files[i] = {
                                        "path": path,
                                        "content": fixed_code,
                                        "description": file_info.get("description", "")
                                    }
                                    logger.info(f"已替换文件内容: {path}")
                            break
        
        return updated_files


# 创建全局实例
_self_healing_engine: Optional[SelfHealingEngine] = None


def get_self_healing_engine() -> SelfHealingEngine:
    """获取全局自愈合引擎实例"""
    global _self_healing_engine
    
    if _self_healing_engine is None:
        _self_healing_engine = SelfHealingEngine()
    
    return _self_healing_engine


def set_self_healing_engine(engine: SelfHealingEngine):
    """设置全局自愈合引擎（用于测试）"""
    global _self_healing_engine
    _self_healing_engine = engine
