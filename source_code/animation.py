"""Optional vision-language storyboard generation + local GIF renderer.

The offline renderer is explicitly a template, not a diffusion/video model.
Only explicit 'model' requests send selected photos/text to the configured API.
"""
import base64
import io
import json
import os
import textwrap
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps


def config():
    return {'configured': bool(os.environ.get('TRAVEL_AI_KEY') and os.environ.get('TRAVEL_AI_MODEL')), 'model': os.environ.get('TRAVEL_AI_MODEL', ''), 'kind': '视觉语言模型生成分镜 + 本地动画渲染（非原生视频扩散模型）'}


def model_scenes(description, photos, model=None):
    key = os.environ.get('TRAVEL_AI_KEY')
    model = model or os.environ.get('TRAVEL_AI_MODEL')
    if not key or not model:
        raise ValueError('请先设置 TRAVEL_AI_KEY 与 TRAVEL_AI_MODEL；也可选择离线模板动画')
    base = os.environ.get('TRAVEL_AI_BASE_URL', 'https://api.openai.com/v1').rstrip('/')
    if not base.startswith(('https://', 'http://localhost:', 'http://127.0.0.1:')):
        raise ValueError('模型接口必须使用 HTTPS 或本机 HTTP')
    prompt = '根据旅行照片和描述生成4个中文动画分镜，只输出JSON对象：{"scenes":[{"title":"12字以内","caption":"35字以内"}]}。不编造未出现的地点事实。描述：' + description[:4000]
    content = [{'type': 'text', 'text': prompt}]
    for raw, mime in photos[:4]:
        content.append({'type': 'image_url', 'image_url': {'url': f'data:{mime};base64,' + base64.b64encode(raw).decode()}})
    payload = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': content}], 'temperature': .4}, ensure_ascii=False).encode()
    req = urllib.request.Request(base + '/chat/completions', data=payload, headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    try:
        with urllib.request.urlopen(req, timeout=55) as response:
            result = json.load(response)
        answer = result['choices'][0]['message']['content'].strip()
        if answer.startswith('```'): answer = answer.split('\n', 1)[1].rsplit('```', 1)[0]
        scenes = json.loads(answer)['scenes']
        if len(scenes) != 4 or any(not isinstance(s, dict) or not isinstance(s.get('title'), str) or not isinstance(s.get('caption'), str) for s in scenes):
            raise ValueError('模型未返回4个有效分镜')
        return [{'title': s['title'][:20], 'caption': s['caption'][:60]} for s in scenes]
    except Exception as exc:
        # Avoid copying provider errors or credentials to the browser/log.
        raise ValueError('模型调用失败，请检查接口、模型名、额度或返回JSON格式；未自动伪装为生成成功') from exc


def render(description, photos, provider='offline'):
    if provider not in ('offline', 'model'): raise ValueError('生成模式无效')
    scenes = model_scenes(description, photos) if provider == 'model' else [
        {'title': '出发，去看看', 'caption': description[:50] or '带着期待，开启一段新的旅程。'},
        {'title': '沿途的风景', 'caption': '放慢脚步，记录眼前的光影。'},
        {'title': '留住这一刻', 'caption': '把照片与心情，放进旅行日记。'},
        {'title': '下一站，再见', 'caption': '每段旅程，都有值得珍藏的片段。'}]
    font_path = next((p for p in ['C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'] if Path(p).exists()), None)
    title_font = ImageFont.truetype(font_path, 32) if font_path else ImageFont.load_default()
    body_font = ImageFont.truetype(font_path, 20) if font_path else ImageFont.load_default()
    small_font = ImageFont.truetype(font_path, 14) if font_path else body_font
    images = []
    for raw, _ in photos:
        try:
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
            if img.width * img.height > 40_000_000: raise ValueError('照片尺寸过大')
            images.append(img.convert('RGB'))
        except Exception as exc:
            raise ValueError('照片无法解码或尺寸过大') from exc
    frames = []
    colors = [(30, 76, 67), (39, 81, 104), (111, 79, 56), (63, 68, 93)]
    for scene_id, scene in enumerate(scenes):
        for t in range(12):
            if images:
                source = images[scene_id % len(images)]
                zoom = 1 + .08 * t / 11
                large = ImageOps.fit(source, (int(640 * zoom), int(400 * zoom)))
                left = (large.width - 640) // 2
                frame = large.crop((left, 0, left + 640, 400))
            else:
                frame = Image.new('RGB', (640, 400), colors[scene_id])
                draw = ImageDraw.Draw(frame)
                for j in range(7):
                    x = j * 120 - 70 + t * 3
                    draw.ellipse((x, 60 + j % 3 * 30, x + 180, 300 + j % 3 * 30), fill=(45 + j * 5, 100 + j * 3, 86 + j * 4))
            draw = ImageDraw.Draw(frame, 'RGBA')
            draw.rectangle((0, 235, 640, 400), fill=(12, 28, 24, 225))
            draw.text((28, 251), scene['title'], font=title_font, fill='white')
            for row, line in enumerate(textwrap.wrap(scene['caption'], 27)):
                draw.text((30, 301 + row * 27), line, font=body_font, fill='#e4eae3')
            draw.text((30, 373), ('模型分镜动画' if provider == 'model' else '离线模板动画') + f'   {scene_id + 1}/4', font=small_font, fill='#a9c8bd')
            frames.append(frame)
    out = io.BytesIO()
    frames[0].save(out, format='GIF', save_all=True, append_images=frames[1:], duration=120, loop=0, optimize=False)
    return out.getvalue(), scenes
