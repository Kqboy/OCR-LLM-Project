import json
import ssl
import base64
import hashlib
import hmac
import time
from datetime import datetime
from time import mktime
from urllib.parse import urlencode
from wsgiref.handlers import format_date_time

import websocket
import _thread as thread

# ============ 配置信息（请修改这里） ============
# 从讯飞星火控制台获取以下信息
APPID = "dbe05cab"  # 控制台查看APPID
API_SECRET = "NmNkMjYwYjA5ODJhNDRkYTBhN2MzYmFm"  # 控制台查看APISecret
API_KEY = "3a5614d28318e5066e7c9d02032b2b0a"  # 控制台查看APIKey

# 服务版本配置
# 根据文档，可以选择不同版本：
# generalv3.5（对应V3.5版本）
# generalv3（对应V3.0版本）
# generalv2（对应V2.0版本）
# general（对应V1.5版本）
SPARK_VERSION = "generalv3.5"  # 根据需求修改版本

# 根据版本选择host和path（文档第5章接口调用流程图）
VERSION_CONFIG = {
    "general": {  # V1.5
        "host": "spark-api.xf-yun.com",
        "path": "/v1.1/chat"
    },
    "generalv2": {  # V2.0
        "host": "spark-api.xf-yun.com",
        "path": "/v2.1/chat"
    },
    "generalv3": {  # V3.0
        "host": "spark-api.xf-yun.com",
        "path": "/v3.1/chat"
    },
    "generalv3.5": {  # V3.5
        "host": "spark-api.xf-yun.com",
        "path": "/v3.5/chat"  # 注意：文档显示V3.5使用/v3.5/chat
    }
}


# =============================================


class SparkChatBot:
    def __init__(self, appid, api_key, api_secret, version="generalv3.5"):
        """
        初始化星火大模型聊天机器人
        参数说明：
        - appid: 控制台获取的APPID
        - api_key: 控制台获取的APIKey
        - api_secret: 控制台获取的APISecret
        - version: 服务版本，可选 generalv3.5/generalv3/generalv2/general
        """
        self.appid = appid
        self.api_key = api_key
        self.api_secret = api_secret
        self.version = version

        # 获取版本配置
        if version not in VERSION_CONFIG:
            raise ValueError(f"不支持的版本: {version}，可选: {list(VERSION_CONFIG.keys())}")

        config = VERSION_CONFIG[version]
        self.host = config["host"]
        self.path = config["path"]
        self.spark_url = f"wss://{self.host}{self.path}"

        # 存储对话历史
        self.history = []
        self.answer = ""

        # 验证配置
        self._validate_config()

    def _validate_config(self):
        """验证配置信息"""
        print("=" * 50)
        print("星火大模型配置验证")
        print("=" * 50)
        print(f"APPID: {self.appid}")
        print(f"API_KEY 前8位: {self.api_key[:8]}...")
        print(f"API_SECRET 前8位: {self.api_secret[:8]}...")
        print(f"服务版本: {self.version}")
        print(f"服务端点: {self.spark_url}")

        if self.appid == "xxxxxx" or self.api_key == "xxxxxx" or self.api_secret == "xxxxxx":
            print("\n❌ 错误: 请先配置正确的API凭证！")
            print("\n请修改代码开头的配置信息：")
            print("1. APPID: 在控制台应用详情中查看")
            print("2. APIKey: 在控制台查看")
            print("3. APISecret: 在控制台查看")
            raise ValueError("API凭证未配置")

        print("✅ 配置验证通过")
        print("=" * 50)

    def _get_auth_url(self):
        """
        根据文档第5章，生成鉴权URL
        步骤：
        1. 生成date（RFC1123格式）
        2. 生成signature_origin
        3. 使用hmac-sha256加密
        4. 生成authorization
        5. 拼接URL
        """
        # 1. 生成date
        now = datetime.now()
        date = format_date_time(mktime(now.timetuple()))

        # 2. 生成签名字符串
        signature_origin = f"host: {self.host}\ndate: {date}\nGET {self.path} HTTP/1.1"

        # 3. 使用hmac-sha256加密
        signature_sha = hmac.new(
            self.api_secret.encode('utf-8'),
            signature_origin.encode('utf-8'),
            digestmod=hashlib.sha256
        ).digest()

        # 4. Base64编码
        signature = base64.b64encode(signature_sha).decode('utf-8')

        # 5. 生成authorization
        authorization_origin = (
            f'api_key="{self.api_key}", '
            f'algorithm="hmac-sha256", '
            f'headers="host date request-line", '
            f'signature="{signature}"'
        )
        authorization = base64.b64encode(authorization_origin.encode('utf-8')).decode('utf-8')

        # 6. 拼接URL参数
        params = {
            "authorization": authorization,
            "date": date,
            "host": self.host
        }

        # 7. 生成完整URL
        url = f"{self.spark_url}?{urlencode(params)}"

        return url

    # WebSocket回调函数
    def _on_message(self, ws, message):
        """收到消息时的回调"""
        try:
            data = json.loads(message)

            # 检查错误码
            code = data["header"]["code"]
            if code != 0:
                print(f"❌ API返回错误: 代码={code}, 消息={data['header']['message']}")
                ws.close()
                return

            # 解析回复内容
            choices = data["payload"]["choices"]
            status = choices["status"]  # 0: 首次结果，1: 中间结果，2: 最后结果
            content = choices["text"][0]["content"]

            # 输出内容
            self.answer += content
            print(content, end="", flush=True)

            # 如果是最后结果，添加换行并关闭连接
            if status == 2:
                print("\n" + "=" * 50)
                print("✅ 回答完成")
                ws.close()

        except json.JSONDecodeError as e:
            print(f"❌ JSON解析错误: {e}")
        except KeyError as e:
            print(f"❌ 数据格式错误，缺少字段: {e}")

    def _on_error(self, ws, error):
        """发生错误时的回调"""
        print(f"❌ WebSocket错误: {error}")

    def _on_close(self, ws, close_status_code, close_msg):
        """连接关闭时的回调"""
        print("🔌 连接已关闭")

    def _on_open(self, ws):
        """连接建立时的回调"""
        print("🔗 连接已建立，正在发送请求...")

        # 准备请求数据（根据文档格式）
        request_data = {
            "header": {
                "app_id": self.appid,
                "uid": "user_001"  # 用户ID，可自定义
            },
            "parameter": {
                "chat": {
                    "domain": self.version,  # 使用配置的版本
                    "temperature": 0.7,  # 温度参数，控制随机性
                    "max_tokens": 2048,  # 最大生成长度
                    "top_k": 4  # 从概率最高的k个token中采样
                }
            },
            "payload": {
                "message": {
                    "text": self.history  # 包含历史对话
                }
            }
        }

        # 发送请求
        ws.send(json.dumps(request_data, ensure_ascii=False))
        print("📤 请求已发送")

    def chat(self, question, history_rounds=5):
        """
        发送问题并获取回答
        参数:
        - question: 用户的问题
        - history_rounds: 保留的历史对话轮数
        """
        print("\n" + "=" * 50)
        print(f"💭 用户提问: {question}")
        print("=" * 50 + "\n")

        self.answer = ""  # ⭐ 每次清空
        self.history = []  # ⭐ 任务型分析，不要上下文

        # 添加到历史记录
        self.history.append({"role": "user", "content": question})

        # 限制历史记录长度
        if len(self.history) > history_rounds * 2:
            self.history = self.history[-history_rounds * 2:]

        # 生成鉴权URL
        auth_url = self._get_auth_url()

        # 设置WebSocket（关闭详细日志）
        websocket.enableTrace(False)

        # 创建WebSocket连接
        ws = websocket.WebSocketApp(
            auth_url,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
            on_open=self._on_open
        )

        # 运行WebSocket
        print("⏳ 正在连接星火大模型...")
        ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE})

        return self.answer  # ⭐ 关键

        # 将AI回复添加到历史记录
        # 注意：实际应用中需要从on_message中获取回复内容
        # 这里简化处理，实际使用时需要调整

    def clear_history(self):
        """清空对话历史"""
        self.history = []
        print("🗑️  对话历史已清空")


# ============ 使用示例 ============
def main():
    """主函数，演示如何使用"""

    print("🌟 讯飞星火大模型聊天机器人 🌟")
    print("基于官方SDK文档实现")
    print("=" * 50)

    # 检查凭证
    if APPID == "xxxxxx" or API_KEY == "xxxxxx" or API_SECRET == "xxxxxx":
        print("\n❌ 请先配置API凭证！")
        print("\n📋 配置步骤：")
        print("1. 访问 https://www.xfyun.cn/")
        print("2. 登录后进入'控制台'")
        print("3. 在'我的应用'中创建应用")
        print("4. 获取以下信息：")
        print("   - APPID")
        print("   - APIKey")
        print("   - APISecret")
        print("5. 将上述信息填写到代码开头的配置区域")
        print("=" * 50)
        return

    # 创建聊天机器人实例
    try:
        # 可以选择不同版本：generalv3.5, generalv3, generalv2, general
        bot = SparkChatBot(
            appid=APPID,
            api_key=API_KEY,
            api_secret=API_SECRET,
            version=SPARK_VERSION  # 使用配置的版本
        )

        # 示例对话
        print("\n🎯 开始对话测试（按Ctrl+C退出）")
        print("-" * 50)

        # 测试问题1
        bot.chat("你好，请介绍一下你自己")
        time.sleep(1)  # 短暂等待

        # 测试问题2（会使用上下文）
        bot.chat("基于刚才的介绍，你能帮我分析当前全球经济形势吗？")

        # 清空历史
        bot.clear_history()

        # 新对话
        bot.chat("用Python写一个快速排序算法")

    except Exception as e:
        print(f"\n❌ 程序运行出错: {e}")
        print("\n💡 排查建议：")
        print("1. 检查API凭证是否正确")
        print("2. 检查网络连接")
        print("3. 确认账号有可用额度")
        print("4. 查看官方文档：https://www.xfyun.cn/doc/spark/WindowsSDK.html")

# Prompt 生成函数
def build_analysis_prompt(question, student_answer):
    return f"""
你是一名严格的中学数学老师，请【逐步完成以下任务】，不得跳过任何一步。

【题目】
{question}

【学生答案】
{student_answer}

【任务要求】
1. 请你先独立计算该题的【标准正确答案】。
2. 再将【学生答案】与【正确答案】进行逐项对比。
3. 明确判断学生答案是否正确：
   - 完全正确：is_correct = true
   - 有任何一步错误：is_correct = false
4. 如果错误，指出【具体错误步骤或错误原因】。
5. 给出正确、完整、规范的解题过程。
6. 总结本题涉及的知识点（不超过3条）。
7. 基于本题，生成 2 道【同类型但数值不同】的练习题。

【⚠️ 输出格式要求（必须严格遵守 JSON，不得输出多余文字）】
{{
  "is_correct": true,
  "correct_solution": "完整解题过程",
  "error_reason": "",
  "knowledge_points": ["知识点1", "知识点2"],
  "similar_questions": [
    "题目1",
    "题目2"
  ]
}}
"""

# 封装一个「后端分析函数」（重点）
def analyze_homework(question_text, student_answer):
    import re

    bot = SparkChatBot(
        appid=APPID,
        api_key=API_KEY,
        api_secret=API_SECRET,
        version=SPARK_VERSION
    )

    prompt = build_analysis_prompt(question_text, student_answer)
    result_text = bot.chat(prompt)

    print("🤖 模型原始回复：\n", result_text)

    # ⭐ 容错：用正则从回复中提取 JSON 块
    # 模型有时会在 JSON 前后输出说明文字，需要剔除
    try:
        # 优先尝试直接解析
        return _parse_json(result_text)
    except Exception:
        # 尝试提取 ```json ... ``` 代码块
        match = re.search(r"```json\s*([\s\S]*?)```", result_text)
        if match:
            try:
                return _parse_json(match.group(1))
            except Exception:
                pass
        # 尝试提取第一个 { ... } 块
        match = re.search(r"\{[\s\S]*\}", result_text)
        if match:
            try:
                return _parse_json(match.group())
            except Exception:
                pass
        # 全部失败，返回默认值
        return {
            "is_correct": False,
            "correct_solution": result_text,   # 把原始回复放进去，方便调试
            "error_reason": "模型返回格式异常，请重试",
            "knowledge_points": [],
            "similar_questions": []
        }


def _parse_json(text: str) -> dict:
    """解析并校验模型返回的 JSON，确保字段类型正确"""
    data = json.loads(text.strip())
    return {
        "is_correct":        bool(data.get("is_correct", False)),
        "correct_solution":  str(data.get("correct_solution", "")),
        "error_reason":      str(data.get("error_reason", "")),
        "knowledge_points":  list(data.get("knowledge_points", [])),
        "similar_questions": list(data.get("similar_questions", [])),
    }



# ============ 交互式聊天模式 ============
def interactive_chat():
    """交互式聊天模式"""

    print("🤖 讯飞星火大模型 - 交互式聊天模式")
    print("输入 'quit' 或 '退出' 结束对话")
    print("输入 'clear' 或 '清空' 清空对话历史")
    print("=" * 50)

    # 创建聊天机器人（使用V3.5版本）
    bot = SparkChatBot(
        appid=APPID,
        api_key=API_KEY,
        api_secret=API_SECRET,
        version="generalv3.5"
    )

    while True:
        try:
            # 获取用户输入
            user_input = input("\n👤 你: ").strip()

            if not user_input:
                continue

            # 退出命令
            if user_input.lower() in ['quit', 'exit', '退出', 'q']:
                print("👋 再见！")
                break

            # 清空历史命令
            if user_input.lower() in ['clear', '清空', 'reset']:
                bot.clear_history()
                print("🗑️  对话历史已清空")
                continue

            # 发送问题
            print("\n🤖 AI: ", end="")
            bot.chat(user_input)

        except KeyboardInterrupt:
            print("\n\n👋 用户中断，再见！")
            break
        except Exception as e:
            print(f"\n❌ 错误: {e}")


if __name__ == "__main__":
    # 检查依赖库
    try:
        import websocket
    except ImportError:
        print("正在安装所需库...")
        import subprocess
        import sys

        subprocess.check_call([sys.executable, "-m", "pip", "install", "websocket-client"])
        print("✅ 库安装完成，请重新运行程序")
        sys.exit(1)

    # ✅ 合并为一个 OCR 文本
    ocr_text = """
题目：
已知一次函数 y=2x+1，求当 x=3 时 y 的值

学生作答：
y=2×3=6
"""

    question = "已知一次函数 y=2x+1，求当 x=3 时 y 的值"
    student_answer = "6"

    result = analyze_homework(question, student_answer)

    print(json.dumps(result, ensure_ascii=False, indent=2))

    # 选择运行模式
    print("请选择运行模式：")
    print("1. 示例对话")
    print("2. 交互式聊天")

    choice = input("请输入选择 (1或2): ").strip()

    if choice == "2":
        interactive_chat()
    else:
        main()