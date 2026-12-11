#!/usr/bin/env python3
"""VLM 验收：比较两张放大地图截图，判定视角平移与游标居中。

用法：VLM_API_KEY=<key> python3 vlm-verify.py <before.png> <after.png>
退出码：0 全部通过；1 VLM 判定未通过；2 参数/HTTP/解析错误。
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.request

BASE = 'https://maas.qianwenaiapi.com/compatible-mode/v1'
MODEL = 'qwen4-35b-a3b'
TIMEOUT = 120

PROMPT = (
    '下面是同一张放大地图（视野可滚动）在行程游标两次不同位置时的两张截图。'
    '请对比判断：\n'
    '1. panned：与第一张相比，第二张的视野（可见地图区域）是否朝游标行进方向发生了明显平移；\n'
    '2. marker_visible：红色印章样式的游标标记在第二张截图中是否可见；\n'
    '3. marker_centered：该游标在第二张截图中是否大致位于视野中部（不贴边、不被裁切）。\n'
    '只输出一个 JSON 对象，不要输出其他文字：\n'
    '{"panned": true/false, "marker_visible": true/false, "marker_centered": true/false, "comment": "简要说明依据"}'
)


def data_url(path):
    with open(path, 'rb') as f:
        return 'data:image/png;base64,' + base64.b64encode(f.read()).decode('ascii')


def main():
    if len(sys.argv) != 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    key = os.environ.get('VLM_API_KEY')
    if not key:
        print('错误：未设置环境变量 VLM_API_KEY', file=sys.stderr)
        return 2
    try:
        content = [{'type': 'text', 'text': PROMPT}]
        for path in (sys.argv[1], sys.argv[2]):
            content.append({'type': 'image_url', 'image_url': {'url': data_url(path)}})
        body = json.dumps({
            'model': MODEL,
            'messages': [{'role': 'user', 'content': content}],
        }).encode('utf-8')
        request = urllib.request.Request(
            f'{BASE}/chat/completions', data=body, method='POST',
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {key}'})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            payload = json.load(response)
        text = payload['choices'][0]['message']['content'].strip()
    except (OSError, ValueError, KeyError, IndexError) as error:
        print(f'错误：请求或解析失败：{error}', file=sys.stderr)
        return 2
    if text.startswith('```'):
        text = text.strip('`').removeprefix('json').strip()
    try:
        verdict = json.loads(text)
    except ValueError:
        print(f'错误：模型输出不是合法 JSON：\n{text}', file=sys.stderr)
        return 2
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    ok = verdict.get('panned') is True and verdict.get('marker_visible') is True and verdict.get('marker_centered') is True
    print('PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
