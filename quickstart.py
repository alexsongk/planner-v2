"""Quickstart: check that this project can call Claude.

Credentials come from `ant auth login` (no API key needed).
Run:  .venv/bin/python quickstart.py
"""

import sys

import anthropic

# No api_key argument: the SDK picks up the `ant auth login` profile automatically.
client = anthropic.Anthropic()

try:
    response = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=1024,
                system="你是一位熟悉湾区的约会规划师。",
        messages=[
            {
                "role": "user",
                "content": "推荐三个适合这个周末的湾区约会点子。",
            }
        ],
    )
except anthropic.AuthenticationError:
    sys.exit("登录无效或已过期：在终端运行 `ant auth login` 重新登录后再试。")
except anthropic.PermissionDeniedError:
    sys.exit("当前账号没有调用这个模型的权限。")
except anthropic.NotFoundError:
    sys.exit("找不到这个模型：检查模型名 claude-haiku-5-5 是否写对。")
except anthropic.RateLimitError:
    sys.exit("请求太频繁，自动重试后仍失败，请稍后再试。")
except anthropic.APIStatusError as e:
    sys.exit(f"API 返回错误（{e.status_code}）：{e.message}")
except anthropic.APIConnectionError:
    sys.exit("连不上 Anthropic 服务器：检查网络连接。")

if response.stop_reason == "refusal":
    sys.exit("Claude 拒绝回答了这个请求。")

for block in response.content:
    if block.type == "text":
        print(block.text)

usage = response.usage
print(f"\n✅ 调用成功（模型 {response.model}，输入 {usage.input_tokens} tokens，输出 {usage.output_tokens} tokens）")
