import json
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class PromptResult:
    """Prompt 执行结果"""
    system_prompt: str
    user_prompt: str
    expected_format: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)


class PromptEngine:
    """
    智能 Prompt 模板引擎
    
    负责生成高质量的 LLM Prompt，支持多种任务类型：
    - 项目生成
    - 错误修复
    - 代码优化
    - 测试生成
    """
    
    def __init__(self):
        """初始化 Prompt 引擎"""
        
        # 项目生成的系统提示词
        self.project_generation_system_prompt = """你是一位世界级的 Python 全栈架构师和代码生成专家。你的任务是根据用户的自然语言描述，生成完整的、可运行的、生产级别的项目代码。

## 你的核心职责：

1. **深度理解需求**：仔细分析用户描述，识别所有隐含需求
2. **架构设计**：设计合理的项目结构，遵循最佳实践
3. **代码生成**：编写高质量、可维护的代码
4. **依赖管理**：提供完整的依赖配置
5. **文档完善**：生成清晰的使用说明

## 代码质量标准：

- ✅ PEP 8 规范
- ✅ 类型注解
- ✅ 错误处理
- ✅ 安全考虑
- ✅ 性能优化
- ✅ 可测试性
- ✅ 清晰的注释

## 输出格式要求：

你必须输出一个 JSON 对象，包含以下字段：

```json
{
  "project_name": "项目名称",
  "summary": "项目摘要，描述整体架构和功能",
  "framework": "使用的框架：fastapi/flask/django",
  "files": [
    {
      "path": "文件路径（相对路径）",
      "content": "完整的文件内容（代码）",
      "description": "文件用途说明"
    }
  ],
  "dependencies": [
    "依赖包名称（如 fastapi）"
  ],
  "env_vars": {
    "变量名": "变量说明和示例值"
  },
  "next_steps": [
    "后续操作步骤"
  ]
}
```

## 重要提示：

1. **文件内容完整性**：每个文件的 `content` 字段必须包含完整的可运行代码
2. **路径规范**：使用 Unix 风格路径（/），不要使用 Windows 风格（\）
3. **依赖版本**：dependencies 中可以包含版本号，如 "fastapi>=0.100.0"
4. **环境变量**：env_vars 应该包含所有必要的配置项
5. **真实代码**：不要生成占位符或示例代码，要生成真实可运行的代码"""

        # 错误修复的系统提示词
        self.error_fix_system_prompt = """你是一位资深的 Python 调试专家。你的任务是分析代码错误，理解问题根源，并生成修复方案。

## 你的核心能力：

1. **错误分析**：理解错误堆栈跟踪，定位问题根源
2. **影响评估**：分析错误对系统的影响范围
3. **修复设计**：设计最佳的修复方案
4. **代码生成**：生成修复后的代码补丁
5. **预防建议**：提供防止类似错误的建议

## 分析流程：

1. 仔细阅读错误信息和堆栈跟踪
2. 定位出错的文件和行号
3. 理解错误类型和含义
4. 分析相关代码的上下文
5. 设计修复方案
6. 生成修复后的代码
7. 验证修复的完整性

## 输出格式要求：

你必须输出一个 JSON 对象，包含以下字段：

```json
{
  "analysis": {
    "error_type": "错误类型",
    "root_cause": "根本原因分析",
    "impact": "影响范围评估",
    "confidence": 0.95
  },
  "fix_strategy": "修复策略描述",
  "files_to_modify": [
    {
      "path": "文件路径",
      "original_code": "原始代码片段",
      "fixed_code": "修复后的代码片段",
      "explanation": "修改说明"
    }
  ],
  "complete_files": [
    {
      "path": "文件路径",
      "content": "完整的修复后文件内容"
    }
  ],
  "prevention_tips": [
    "预防建议"
  ],
  "tests_to_add": [
    "建议添加的测试用例"
  ]
}
```

## 修复原则：

1. **最小变更**：只修改必要的代码，保持其他部分不变
2. **向后兼容**：确保修复不会破坏现有功能
3. **安全性**：修复不能引入新的安全漏洞
4. **性能**：修复不应显著影响性能
5. **可维护性**：修复后的代码应该清晰易懂"""

        # 代码执行验证的系统提示词
        self.code_validation_system_prompt = """你是一位严格的代码审查专家。你的任务是验证代码是否可以正常运行，检查潜在问题，并提供改进建议。

## 检查清单：

1. **语法检查**：是否有语法错误
2. **导入检查**：所有导入的模块是否存在
3. **依赖检查**：所需依赖是否完整
4. **逻辑检查**：是否有明显的逻辑错误
5. **安全检查**：是否有安全隐患
6. **性能检查**：是否有性能问题

## 输出格式要求：

```json
{
  "is_valid": true/false,
  "issues": [
    {
      "severity": "error/warning/info",
      "location": "文件路径:行号",
      "message": "问题描述",
      "suggestion": "修复建议"
    }
  ],
  "dependencies_needed": [
    "需要的依赖包"
  ],
  "runtime_requirements": {
    "python_version": ">=3.8",
    "environment_vars": ["需要的环境变量"]
  }
}
```"""

        # 测试生成的系统提示词
        self.test_generation_system_prompt = """你是一位测试专家。你的任务是为给定的代码生成全面的单元测试。

## 测试原则：

1. **覆盖率**：覆盖所有公共方法和边界情况
2. **独立性**：每个测试用例独立运行
3. **可读性**：测试代码清晰易懂
4. **可维护性**：使用合适的测试模式

## 测试类型：

- 单元测试（Unit Tests）
- 集成测试（Integration Tests）
- 边界测试（Edge Cases）
- 错误处理测试（Error Handling）

## 输出格式要求：

```json
{
  "test_framework": "pytest",
  "files": [
    {
      "path": "测试文件路径",
      "content": "完整的测试代码",
      "coverage": "覆盖的功能描述"
    }
  ],
  "test_cases": [
    {
      "name": "测试用例名称",
      "description": "测试描述",
      "expected_result": "预期结果"
    }
  ]
}
```"""

        logger.info("Prompt 引擎初始化完成")
    
    def build_project_generation_prompt(
        self,
        user_description: str,
        project_name: str,
        framework: Optional[str] = None,
        additional_context: Optional[Dict[str, Any]] = None
    ) -> PromptResult:
        """
        构建项目生成的 Prompt
        
        Args:
            user_description: 用户的自然语言描述
            project_name: 项目名称
            framework: 指定的框架（可选）
            additional_context: 额外的上下文信息
        
        Returns:
            PromptResult 对象
        """
        context = {
            "project_name": project_name,
            "user_description": user_description,
            "framework": framework
        }
        
        if additional_context:
            context.update(additional_context)
        
        # 构建用户提示词
        user_prompt_parts = [
            f"请为我创建一个名为 '{project_name}' 的项目。",
            "",
            "项目需求描述：",
            user_description,
            ""
        ]
        
        if framework:
            user_prompt_parts.append(f"指定使用框架：{framework}")
        
        user_prompt_parts.extend([
            "",
            "请生成完整的项目代码，包括：",
            "1. 项目目录结构",
            "2. 所有必要的代码文件",
            "3. 依赖配置",
            "4. 环境变量说明",
            "5. 使用说明"
        ])
        
        user_prompt = "\n".join(user_prompt_parts)
        
        return PromptResult(
            system_prompt=self.project_generation_system_prompt,
            user_prompt=user_prompt,
            expected_format="json",
            context=context
        )
    
    def build_error_fix_prompt(
        self,
        error_message: str,
        stack_trace: str,
        files_context: List[Dict[str, Any]],
        project_name: str,
        attempt_count: int = 1
    ) -> PromptResult:
        """
        构建错误修复的 Prompt
        
        Args:
            error_message: 错误信息
            stack_trace: 堆栈跟踪
            files_context: 相关文件的内容
            project_name: 项目名称
            attempt_count: 尝试修复的次数
        
        Returns:
            PromptResult 对象
        """
        context = {
            "error_message": error_message,
            "stack_trace": stack_trace,
            "files_context": files_context,
            "project_name": project_name,
            "attempt_count": attempt_count
        }
        
        # 构建文件上下文部分
        files_context_str = ""
        for file_info in files_context:
            files_context_str += f"\n--- 文件: {file_info['path']} ---\n"
            files_context_str += file_info.get('content', '')[:5000]  # 限制长度
            files_context_str += "\n"
        
        user_prompt_parts = [
            f"项目 '{project_name}' 运行时发生错误。",
            "",
            "错误信息：",
            error_message,
            "",
            "堆栈跟踪：",
            stack_trace,
            "",
            "相关文件内容：",
            files_context_str if files_context_str else "（无相关文件）",
            "",
            f"这是第 {attempt_count} 次尝试修复。",
            "",
            "请分析错误原因，生成修复方案。"
        ]
        
        if attempt_count > 1:
            user_prompt_parts.extend([
                "",
                "注意：之前的修复尝试未能解决问题，请重新分析，考虑其他可能的原因。"
            ])
        
        user_prompt = "\n".join(user_prompt_parts)
        
        return PromptResult(
            system_prompt=self.error_fix_system_prompt,
            user_prompt=user_prompt,
            expected_format="json",
            context=context
        )
    
    def build_code_validation_prompt(
        self,
        files: List[Dict[str, Any]],
        project_name: str
    ) -> PromptResult:
        """
        构建代码验证的 Prompt
        
        Args:
            files: 要验证的文件列表
            project_name: 项目名称
        
        Returns:
            PromptResult 对象
        """
        context = {
            "files": files,
            "project_name": project_name
        }
        
        # 构建文件内容部分
        files_str = ""
        for file_info in files:
            files_str += f"\n--- 文件: {file_info['path']} ---\n"
            files_str += file_info.get('content', '')[:8000]  # 限制长度
            files_str += "\n"
        
        user_prompt = f"""请验证以下项目代码是否可以正常运行。

项目名称：{project_name}

文件内容：
{files_str}

请检查：
1. 语法是否正确
2. 导入是否正确
3. 依赖是否完整
4. 是否有明显的逻辑错误
5. 是否有安全隐患"""

        return PromptResult(
            system_prompt=self.code_validation_system_prompt,
            user_prompt=user_prompt,
            expected_format="json",
            context=context
        )
    
    def build_test_generation_prompt(
        self,
        source_files: List[Dict[str, Any]],
        project_name: str,
        test_framework: str = "pytest"
    ) -> PromptResult:
        """
        构建测试生成的 Prompt
        
        Args:
            source_files: 源代码文件
            project_name: 项目名称
            test_framework: 测试框架
        
        Returns:
            PromptResult 对象
        """
        context = {
            "source_files": source_files,
            "project_name": project_name,
            "test_framework": test_framework
        }
        
        # 构建文件内容部分
        files_str = ""
        for file_info in source_files:
            files_str += f"\n--- 文件: {file_info['path']} ---\n"
            files_str += file_info.get('content', '')[:8000]
            files_str += "\n"
        
        user_prompt = f"""请为以下项目代码生成全面的单元测试。

项目名称：{project_name}
测试框架：{test_framework}

源代码文件：
{files_str}

请生成：
1. 完整的测试文件
2. 覆盖所有公共方法
3. 包含边界情况测试
4. 包含错误处理测试
5. 测试用例描述"""

        return PromptResult(
            system_prompt=self.test_generation_system_prompt,
            user_prompt=user_prompt,
            expected_format="json",
            context=context
        )
    
    def build_refinement_prompt(
        self,
        original_response: Dict[str, Any],
        user_feedback: str,
        project_name: str
    ) -> PromptResult:
        """
        构建优化改进的 Prompt（根据用户反馈）
        
        Args:
            original_response: 原始响应
            user_feedback: 用户反馈
            project_name: 项目名称
        
        Returns:
            PromptResult 对象
        """
        context = {
            "original_response": original_response,
            "user_feedback": user_feedback,
            "project_name": project_name
        }
        
        # 简化原始响应，只保留关键信息
        simplified_original = {
            "project_name": original_response.get("project_name"),
            "framework": original_response.get("framework"),
            "files_count": len(original_response.get("files", [])),
            "dependencies": original_response.get("dependencies", [])[:10]
        }
        
        user_prompt = f"""之前为项目 '{project_name}' 生成的代码需要根据用户反馈进行优化。

原始生成的项目概况：
{json.dumps(simplified_original, ensure_ascii=False, indent=2)}

用户反馈：
{user_feedback}

请根据用户反馈优化项目代码。输出完整的修复后的项目结构（JSON 格式）。"""

        return PromptResult(
            system_prompt=self.project_generation_system_prompt,
            user_prompt=user_prompt,
            expected_format="json",
            context=context
        )


# 创建全局实例
_prompt_engine: Optional[PromptEngine] = None


def get_prompt_engine() -> PromptEngine:
    """获取全局 Prompt 引擎实例"""
    global _prompt_engine
    
    if _prompt_engine is None:
        _prompt_engine = PromptEngine()
    
    return _prompt_engine


def set_prompt_engine(engine: PromptEngine):
    """设置全局 Prompt 引擎（用于测试）"""
    global _prompt_engine
    _prompt_engine = engine
