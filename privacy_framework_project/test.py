#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图像分析示例 - 使用任务混合拆解反馈框架分析图片内容
"""
import os
import base64
from privacy_framework import TaskManager
from privacy_framework.models.task import TaskType


def encode_image_to_base64(image_path: str) -> str:
    """将图片编码为base64字符串"""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')


def analyze_image_with_framework(image_path: str, analysis_request: str):
    """使用框架分析图片"""
    print("="*70)
    print("🖼️  图像分析示例 - 任务混合拆解反馈框架")
    print("="*70)
    
    if not os.path.exists(image_path):
        print(f"❌ 错误: 图片文件不存在: {image_path}")
        return
    
    print(f"\n📁 图片路径: {image_path}")
    print(f"📝 分析需求: {analysis_request}")
    
    # 创建任务管理器（启用并行执行）
    print("\n🔧 初始化任务管理器...")
    manager = TaskManager(
        enable_parallel=True,
        max_workers=4,
        retry_limit=3
    )
    
    # 构建完整的任务描述
    task_description = f"""
    图像理解任务: {analysis_request}
    
    图片路径: {image_path}
    图片文件名: {os.path.basename(image_path)}
    
    请执行以下分析:
    1. 识别图片中的主要内容和对象
    2. 提取图片中的文字信息(OCR)
    3. 分析图片的主题和场景
    4. 检测是否包含敏感信息(人脸、个人信息等)
    5. 生成详细的图片描述报告
    """
    
    # 处理任务
    print("\n🚀 开始处理图像分析任务...\n")
    result = manager.process_task(
        description=task_description,
        task_type=TaskType.IMAGE_UNDERSTANDING
    )
    
    # 输出结果
    print("\n" + "="*70)
    print("📊 分析结果")
    print("="*70)
    print(f"\n✅ 任务状态: {'成功' if result['success_count'] > 0 else '失败'}")
    print(f"📈 子任务统计: {result['success_count']}/{result['total_subtasks']} 成功")
    print(f"\n📝 摘要:\n{result['summary']}")
    
    return result


def analyze_image_with_openai(image_path: str, analysis_request: str):
    """使用OpenAI Vision API直接分析图片"""
    try:
        import openai
        from dotenv import load_dotenv
        
        load_dotenv()
        
        api_key = os.getenv("OPENAI_API_KEY")
        api_base = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
        model = os.getenv("OPENAI_MODEL", "gpt-4o")
        
        if not api_key:
            print("❌ 错误: 未配置OPENAI_API_KEY环境变量")
            return None
        
        print("\n🔧 使用OpenAI Vision API分析图片...")
        print(f"📡 API Base: {api_base}")
        print(f"🤖 模型: {model}")
        
        # 编码图片
        base64_image = encode_image_to_base64(image_path)
        
        # 调用OpenAI API
        client = openai.OpenAI(api_key=api_key, base_url=api_base)
        
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": analysis_request},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=1000
        )
        
        result = response.choices[0].message.content
        
        print("\n" + "="*70)
        print("📊 OpenAI Vision 分析结果")
        print("="*70)
        print(f"\n{result}")
        print("\n" + "="*70)
        
        return result
        
    except ImportError:
        print("❌ 错误: 未安装openai库，请运行: pip install openai")
        return None
    except Exception as e:
        print(f"❌ 错误: {str(e)}")
        return None


if __name__ == "__main__":
    # 示例1: 使用框架分析图片（模拟模式）
    print("\n" + "#"*70)
    print("# 示例1: 使用任务混合拆解反馈框架分析图片（模拟模式）")
    print("#"*70)
    
    # 替换为你的图片路径
    image_path = "screenshot.png"
    
    if not os.path.exists(image_path):
        print(f"\n⚠️  图片文件 '{image_path}' 不存在")
        print("\n💡 使用方法:")
        print("   1. 将图片保存到项目目录")
        print("   2. 修改 image_path 变量为实际图片路径")
        print("   3. 重新运行此脚本")
        print("\n示例:")
        print('   image_path = "screenshot.png"')
        print('   或')
        print('   image_path = r"C:\\Users\\YourName\\Pictures\\image.jpg"')
    else:
        result = analyze_image_with_framework(
            image_path=image_path,
            analysis_request="请详细分析这张图片的内容，包括文字、主题、场景等信息"
        )
    
    # 示例2: 使用OpenAI Vision API直接分析
    print("\n\n" + "#"*70)
    print("# 示例2: 使用OpenAI Vision API直接分析图片")
    print("#"*70)
    
    if os.path.exists(image_path):
        # 针对学术论文截图的分析需求
        analysis_request = """
        请分析这张学术论文截图，提取以下信息:
        1. 论文标题（中英文）
        2. 作者和所属机构
        3. 论文的主要研究主题
        4. 关键技术和方法
        5. 论文的核心内容概述
        
        请用中文回答。
        """
        
        analyze_image_with_openai(
            image_path=image_path,
            analysis_request=analysis_request
        )
    
    print("\n\n" + "#"*70)
    print("# 完成")
    print("#"*70)
    print("\n💡 提示:")
    print("   - 框架模式: 自动拆解任务、评估隐私、选择执行方式")
    print("   - OpenAI模式: 直接调用Vision API，需要配置.env文件")
    print("   - 如需处理敏感图片，框架会自动选择脱敏或安全容器执行")