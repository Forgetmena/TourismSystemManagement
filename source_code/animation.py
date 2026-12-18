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
from urllib.parse import urlsplit
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import local_vision

_session_key = ''


def set_session_key(token):
    global _session_key
    _session_key = token.strip()


def config():
    # A dedicated credential must never follow the generic provider URL.
    deep = bool(_session_key)
    model = 'deepseek-flash' if deep else os.environ.get('TRAVEL_AI_MODEL', '')
    return {'local': local_vision.model_dir() is not None,
            'configured': deep or bool(os.environ.get('TRAVEL_AI_KEY') and model),
            'model': model, 'deepseek': deep}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def model_scenes(description, photos, model=None):
    deep = config()['deepseek']
    key = _session_key if deep else os.environ.get('TRAVEL_AI_KEY','').strip()
    model = model or config()['model']
    if not key or not model:
        raise ValueError('请先设置 TRAVEL_AI_KEY 与 TRAVEL_AI_MODEL；也可选择离线模板动画')
    base = 'https://api.deepseek.com' if deep else os.environ.get('TRAVEL_AI_BASE_URL', 'https://api.openai.com/v1').rstrip('/')
    url = urlsplit(base)
    if url.username or url.password or url.query or url.fragment or not url.hostname or not (url.scheme == 'https' or (url.scheme == 'http' and url.hostname in ('localhost','127.0.0.1'))):
        raise ValueError('模型接口必须使用 HTTPS 或本机 HTTP')
    prompt = '根据旅行照片和描述生成4个中文动画分镜。每幕写不同的现场细节，避免套话，不虚构地点。仅输出JSON对象，scenes数组恰好4项，每项含title（12字以内）、caption（35字以内）、motion（zoom-in、zoom-out、pan-left、pan-right之一）。旅行描述：' + description[:4000]
    content = [{'type': 'text', 'text': prompt}]
    for raw, mime in photos[:4]:
        # Re-encode only pixels, discarding GPS, device and author metadata.
        with Image.open(io.BytesIO(raw)) as photo:
            if photo.width * photo.height > 40_000_000:
                raise ValueError('照片超过 4000 万像素')
            photo.thumbnail((1280,1280))
            buf=io.BytesIO()
            ImageOps.exif_transpose(photo).convert('RGB').save(buf,format='JPEG',quality=87)
            raw,mime=buf.getvalue(),'image/jpeg'
        content.append({'type': 'image_url', 'image_url': {'url': f'data:{mime};base64,' + base64.b64encode(raw).decode()}})
    data = {'model': model, 'messages': [{'role': 'user', 'content': content}], 'temperature': .4}
    if deep:
        data.update(thinking={'type':'disabled'},response_format={'type':'json_object'},max_tokens=1200)
    payload = json.dumps(data, ensure_ascii=False).encode()
    req = urllib.request.Request(base + '/chat/completions', data=payload, headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=55) as response:
            result = json.load(response)
        answer = result['choices'][0]['message']['content'].strip()
        if answer.startswith('```'): answer = answer.split('\n', 1)[1].rsplit('```', 1)[0]
        scenes = json.loads(answer)['scenes']
        if len(scenes) != 4 or any(not isinstance(s, dict) or not isinstance(s.get('title'), str) or not isinstance(s.get('caption'), str) for s in scenes):
            raise ValueError('模型未返回4个有效分镜')
        if any(not s['title'].strip() or not s['caption'].strip() for s in scenes):
            raise ValueError('分镜内容为空')
        motions=('zoom-in','zoom-out','pan-right','pan-left')
        return [{'title': s['title'][:16], 'caption': s['caption'][:60],
                 'motion': s.get('motion') if s.get('motion') in motions else motions[i]} for i,s in enumerate(scenes)]
    except Exception as exc:
        # Avoid copying provider errors or credentials to the browser/log.
        raise ValueError('云端分镜生成失败，请检查服务配置、额度或返回格式。') from None


def render(description, photos, provider='offline'):
    if provider not in ('offline', 'model', 'local'): raise ValueError('生成模式无效')
    scenes = [
        {'title': '出发，去看看', 'caption': description[:50] or '带着期待，开启一段新的旅程。'},
        {'title': '沿途的风景', 'caption': '放慢脚步，记录眼前的光影。'},
        {'title': '留住这一刻', 'caption': '把照片与心情，放进旅行日记。'},
        {'title': '下一站，再见', 'caption': '每段旅程，都有值得珍藏的片段。'}]
    if provider == 'model':
        scenes = model_scenes(description, photos)
    font_path = next((p for p in ['C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'] if Path(p).exists()), None)
    title_font = ImageFont.truetype(font_path, 32) if font_path else ImageFont.load_default()
    body_font = ImageFont.truetype(font_path, 20) if font_path else ImageFont.load_default()
    small_font = ImageFont.truetype(font_path, 14) if font_path else body_font
    images = []
    for raw, _ in photos:
        try:
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
            if img.width * img.height > 40_000_000: raise ValueError('照片尺寸过大')
            img.thumbnail((1440, 1440))
            images.append(img.convert('RGB'))
        except Exception as exc:
            raise ValueError('照片无法解码或尺寸过大') from exc
    if provider == 'local':
        scenes = local_vision.storyboard(description, photos)
    frames = []
    colors = [(30, 76, 67), (39, 81, 104), (111, 79, 56), (63, 68, 93)]
    for scene_id, scene in enumerate(scenes):
        for t in range(12):
            if images:
                source = images[scene_id % len(images)]
                motion = scene.get('motion', 'zoom-in')
                progress = t / 11 if motion in ('zoom-in','pan-right') else 1 - t / 11
                zoom = 1.16 if motion.startswith('pan') else 1 + .12 * progress
                large = ImageOps.fit(source, (int(640 * zoom), int(400 * zoom)))
                left = int((large.width - 640) * (progress if motion.startswith('pan') else .5))
                top = (large.height - 400) // 2
                frame = large.crop((left, top, left + 640, top + 400))
            else:
                frame = Image.new('RGB', (640, 400), colors[scene_id])
                draw = ImageDraw.Draw(frame)
                for j in range(7):
                    x = j * 120 - 70 + t * 3
                    draw.ellipse((x, 60 + j % 3 * 30, x + 180, 300 + j % 3 * 30), fill=(45 + j * 5, 100 + j * 3, 86 + j * 4))
            draw = ImageDraw.Draw(frame, 'RGBA')
            draw.rectangle((0, 235, 640, 400), fill=(12, 28, 24, 225))
            draw.text((28, 251), scene['title'], font=title_font, fill='white')
            lines = textwrap.wrap(scene['caption'], 45 if provider=='local' else 27, max_lines=3, placeholder='…')
            for row, line in enumerate(lines):
                while draw.textlength(line,font=body_font)>578: line=line[:-2]+'…'
                draw.text((30, 294 + row * 24), line, font=body_font, fill='#e4eae3')
            label={'local':'本地视觉生成 · SmolVLM','model':'云端模型分镜','offline':'离线模板动画'}[provider]
            draw.text((30, 373), label + f'   {scene_id + 1}/4', font=small_font, fill='#a9c8bd')
            frames.append(frame)
    out = io.BytesIO()
    frames[0].save(out, format='GIF', save_all=True, append_images=frames[1:], duration=120, loop=0, optimize=False)
    return out.getvalue(), scenes
