#!/usr/bin/env python3
"""VLM 验收：用多模态模型对一张或多张截图做布尔判定。

用法：VLM_API_KEY=<key> python3 vlm-check.py (-p PROMPT | --prompt-file FILE) IMG [IMG…]
PROMPT 须要求模型只输出一个 JSON 对象（布尔字段＋comment）。
退出码：0 判定全部布尔值为真；1 有假；2 参数/HTTP/解析错误。
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request

BASE = 'https://maas.qianwenaiapi.com/compatible-mode/v1'
MODEL = 'qwen4-35b-a3b'
TIMEOUT = 120


def data_url(path):
    with open(path, 'rb') as f:
        return 'data:image/png;base64,' + base64.b64encode(f.read()).decode('ascii')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('-p', '--prompt', help='判定提示词（要求模型只输出 JSON 对象）')
    group.add_argument('--prompt-file', help='从文件读提示词')
    parser.add_argument('images', nargs='+', help='PNG 截图路径（可多张）')
    args = parser.parse_args()
    key = os.environ.get('VLM_API_KEY')
    if not key:
        print('错误：未设置环境变量 VLM_API_KEY', file=sys.stderr)
        return 2
    prompt = args.prompt if args.prompt is not None else open(args.prompt_file, encoding='utf-8').read()
    try:
        content = [{'type': 'text', 'text': prompt}]
        for path in args.images:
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
    booleans = [value for value in verdict.values() if isinstance(value, bool)]
    ok = booleans and all(booleans)
    print('PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
