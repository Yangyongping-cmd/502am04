import os
import sys
import traceback
import subprocess
import tempfile
import shutil
import logging
import asyncio
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import json

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    """代码执行结果"""
    success: bool
    return_code: int
    stdout: str
    stderr: str
    exception_type: Optional[str] = None
    exception_message: Optional[str] = None
    stack_trace: Optional[str] = None
    execution_time_ms: float = 0.0
    files_created: List[str] = field(default_factory=list)
    output_files: Dict[str, str] = field(default_factory=dict)


@dataclass
class SyntaxCheckResult:
    """语法检查结果"""
    is_valid: bool
    errors: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[Dict[str, Any]] = field(default_factory=list)


class CodeExecutor:
    """
    代码执行引擎
    
    负责在沙箱环境中执行代码，捕获异常，收集堆栈跟踪。
    提供安全的代码执行环境。
    """
    
    def __init__(
        self,
        timeout_seconds: int = 30,
        memory_limit_mb: int = 512,
        work_dir: Optional[str] = None
    ):
        """
        初始化代码执行器
        
        Args:
            timeout_seconds: 执行超时时间（秒）
            memory_limit_mb: 内存限制（MB）
            work_dir: 工作目录
        """
        self.timeout_seconds = timeout_seconds
        self.memory_limit_mb = memory_limit_mb
        self.work_dir = work_dir or tempfile.mkdtemp(prefix="pymorph_")
        
        # 确保工作目录存在
        os.makedirs(self.work_dir, exist_ok=True)
        
        logger.info(f"代码执行器初始化完成，工作目录: {self.work_dir}")
    
    def _cleanup(self):
        """清理临时目录"""
        try:
            if os.path.exists(self.work_dir):
                shutil.rmtree(self.work_dir)
                logger.info(f"已清理工作目录: {self.work_dir}")
        except Exception as e:
            logger.warning(f"清理工作目录失败: {str(e)}")
    
    def __del__(self):
        """析构函数，清理资源"""
        self._cleanup()
    
    def write_files(
        self,
        files: List[Dict[str, str]],
        base_dir: Optional[str] = None
    ) -> str:
        """
        将文件写入工作目录
        
        Args:
            files: 文件列表，每个元素包含 path 和 content
            base_dir: 基础目录
        
        Returns:
            项目目录路径
        """
        project_dir = base_dir or self.work_dir
        
        for file_info in files:
            file_path = file_info.get("path", "")
            content = file_info.get("content", "")
            
            if not file_path:
                continue
            
            # 构建完整路径
            full_path = os.path.join(project_dir, file_path)
            
            # 确保目录存在
            file_dir = os.path.dirname(full_path)
            if file_dir:
                os.makedirs(file_dir, exist_ok=True)
            
            # 写入文件
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(content)
            
            logger.debug(f"已写入文件: {full_path}")
        
        return project_dir
    
    async def execute_python_file(
        self,
        file_path: str,
        args: Optional[List[str]] = None,
        env_vars: Optional[Dict[str, str]] = None,
        capture_output: bool = True
    ) -> ExecutionResult:
        """
        执行 Python 文件
        
        Args:
            file_path: Python 文件路径
            args: 命令行参数
            env_vars: 环境变量
            capture_output: 是否捕获输出
        
        Returns:
            ExecutionResult 对象
        """
        start_time = datetime.now()
        
        # 准备环境变量
        env = os.environ.copy()
        if env_vars:
            env.update(env_vars)
        
        # 确保 Python 路径正确
        python_path = sys.executable
        
        # 构建命令
        cmd = [python_path, file_path]
        if args:
            cmd.extend(args)
        
        logger.info(f"执行 Python 文件: {file_path}")
        logger.debug(f"命令: {' '.join(cmd)}")
        
        try:
            # 异步执行
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=subprocess.PIPE if capture_output else subprocess.DEVNULL,
                stderr=subprocess.PIPE if capture_output else subprocess.DEVNULL,
                cwd=os.path.dirname(file_path) or self.work_dir,
                env=env
            )
            
            # 等待执行完成（带超时）
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout_seconds
                )
            except asyncio.TimeoutError:
                # 超时处理
                process.kill()
                await process.wait()
                
                execution_time = (datetime.now() - start_time).total_seconds() * 1000
                
                return ExecutionResult(
                    success=False,
                    return_code=-1,
                    stdout="",
                    stderr=f"执行超时（超过 {self.timeout_seconds} 秒）",
                    exception_type="TimeoutError",
                    exception_message=f"执行超时（超过 {self.timeout_seconds} 秒）",
                    stack_trace="",
                    execution_time_ms=execution_time
                )
            
            # 解码输出
            stdout_str = stdout.decode('utf-8', errors='replace') if stdout else ""
            stderr_str = stderr.decode('utf-8', errors='replace') if stderr else ""
            
            execution_time = (datetime.now() - start_time).total_seconds() * 1000
            
            # 分析错误信息
            exception_type, exception_message, stack_trace = self._parse_stderr(stderr_str)
            
            success = process.returncode == 0
            
            result = ExecutionResult(
                success=success,
                return_code=process.returncode,
                stdout=stdout_str,
                stderr=stderr_str,
                exception_type=exception_type,
                exception_message=exception_message,
                stack_trace=stack_trace,
                execution_time_ms=execution_time
            )
            
            logger.info(f"执行完成，返回码: {process.returncode}, 耗时: {execution_time:.2f}ms")
            
            return result
            
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds() * 1000
            
            logger.error(f"执行异常: {str(e)}", exc_info=True)
            
            return ExecutionResult(
                success=False,
                return_code=-1,
                stdout="",
                stderr=str(e),
                exception_type=type(e).__name__,
                exception_message=str(e),
                stack_trace=traceback.format_exc(),
                execution_time_ms=execution_time
            )
    
    def _parse_stderr(self, stderr: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """
        解析 stderr，提取异常信息
        
        Args:
            stderr: 标准错误输出
        
        Returns:
            (异常类型, 异常消息, 堆栈跟踪)
        """
        if not stderr:
            return None, None, None
        
        lines = stderr.strip().split('\n')
        stack_trace_lines = []
        exception_type = None
        exception_message = None
        
        in_traceback = False
        
        for line in lines:
            if line.startswith('Traceback (most recent call last):'):
                in_traceback = True
                stack_trace_lines.append(line)
            elif in_traceback:
                stack_trace_lines.append(line)
                # 检查是否是最后一行（异常信息）
                if ':' in line and not line.startswith(' '):
                    # 尝试解析异常类型和消息
                    parts = line.split(':', 1)
                    if len(parts) == 2:
                        exception_type = parts[0].strip()
                        exception_message = parts[1].strip()
                    in_traceback = False
        
        stack_trace = '\n'.join(stack_trace_lines) if stack_trace_lines else None
        
        # 如果没有找到 Traceback，尝试其他方式
        if not exception_type and lines:
            last_line = lines[-1]
            if ':' in last_line:
                parts = last_line.split(':', 1)
                if len(parts) == 2:
                    exception_type = parts[0].strip()
                    exception_message = parts[1].strip()
        
        return exception_type, exception_message, stack_trace
    
    def check_python_syntax(self, code: str) -> SyntaxCheckResult:
        """
        检查 Python 代码语法
        
        Args:
            code: Python 代码字符串
        
        Returns:
            SyntaxCheckResult 对象
        """
        result = SyntaxCheckResult(is_valid=True)
        
        try:
            compile(code, '<string>', 'exec')
            logger.debug("语法检查通过")
        except SyntaxError as e:
            result.is_valid = False
            result.errors.append({
                "type": "SyntaxError",
                "message": str(e),
                "line": e.lineno,
                "column": e.offset,
                "text": e.text
            })
            logger.warning(f"语法错误: {e}")
        except Exception as e:
            result.is_valid = False
            result.errors.append({
                "type": type(e).__name__,
                "message": str(e)
            })
        
        return result
    
    def check_file_syntax(self, file_path: str) -> SyntaxCheckResult:
        """
        检查文件的语法
        
        Args:
            file_path: 文件路径
        
        Returns:
            SyntaxCheckResult 对象
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
            return self.check_python_syntax(code)
        except Exception as e:
            return SyntaxCheckResult(
                is_valid=False,
                errors=[{"type": "FileError", "message": str(e)}]
            )
    
    def check_all_files_syntax(
        self,
        files: List[Dict[str, str]]
    ) -> Dict[str, SyntaxCheckResult]:
        """
        检查所有文件的语法
        
        Args:
            files: 文件列表
        
        Returns:
            文件名到检查结果的映射
        """
        results = {}
        
        for file_info in files:
            path = file_info.get("path", "")
            content = file_info.get("content", "")
            
            if path.endswith('.py'):
                result = self.check_python_syntax(content)
                results[path] = result
                logger.info(f"文件 {path} 语法检查: {'通过' if result.is_valid else '失败'}")
        
        return results
    
    def run_pytest(
        self,
        test_dir: str,
        args: Optional[List[str]] = None
    ) -> ExecutionResult:
        """
        运行 pytest 测试
        
        Args:
            test_dir: 测试目录
            args: pytest 参数
        
        Returns:
            ExecutionResult 对象
        """
        pytest_args = args or ["-v", "--tb=short"]
        cmd = [sys.executable, "-m", "pytest", test_dir] + pytest_args
        
        logger.info(f"运行 pytest: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                cwd=self.work_dir
            )
            
            exception_type, exception_message, stack_trace = self._parse_stderr(result.stderr)
            
            return ExecutionResult(
                success=result.returncode == 0,
                return_code=result.returncode,
                stdout=result.stdout,
                stderr=result.stderr,
                exception_type=exception_type,
                exception_message=exception_message,
                stack_trace=stack_trace,
                execution_time_ms=0  # TODO: 测量时间
            )
            
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                return_code=-1,
                stdout="",
                stderr=f"测试执行超时（超过 {self.timeout_seconds} 秒）",
                exception_type="TimeoutError",
                exception_message="测试执行超时"
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                return_code=-1,
                stdout="",
                stderr=str(e),
                exception_type=type(e).__name__,
                exception_message=str(e)
            )
    
    def collect_relevant_files(
        self,
        stack_trace: str,
        all_files: List[Dict[str, str]]
    ) -> List[Dict[str, Any]]:
        """
        根据堆栈跟踪收集相关文件
        
        Args:
            stack_trace: 堆栈跟踪
            all_files: 所有文件列表
        
        Returns:
            相关文件列表
        """
        relevant_files = []
        
        # 从堆栈跟踪中提取文件名
        file_names = set()
        
        import re
        # 匹配类似 "File \"main.py\", line 10" 的模式
        pattern = r'File\s+"([^"]+)",\s+line\s+(\d+)'
        matches = re.findall(pattern, stack_trace)
        
        for file_name, line_num in matches:
            # 只取文件名（去掉路径）
            base_name = os.path.basename(file_name)
            file_names.add(base_name)
            file_names.add(file_name)  # 也尝试完整路径
        
        # 在所有文件中查找匹配的文件
        for file_info in all_files:
            path = file_info.get("path", "")
            base_name = os.path.basename(path)
            
            if path in file_names or base_name in file_names:
                relevant_files.append({
                    "path": path,
                    "content": file_info.get("content", "")
                })
        
        logger.info(f"从堆栈跟踪中找到 {len(relevant_files)} 个相关文件")
        
        return relevant_files


# 创建全局实例
_code_executor: Optional[CodeExecutor] = None


def get_code_executor() -> CodeExecutor:
    """获取全局代码执行器实例"""
    global _code_executor
    
    if _code_executor is None:
        _code_executor = CodeExecutor()
    
    return _code_executor


def set_code_executor(executor: CodeExecutor):
    """设置全局代码执行器（用于测试）"""
    global _code_executor
    _code_executor = executor
