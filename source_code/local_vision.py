"""Local photo captioning. Models stay outside the single-file executable."""
import io
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from PIL import Image, ImageOps

_GATE = threading.Lock()


def model_dir():
    base = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]
    for root in [base/'models', base/'_build/models', base.parent/'_build/models']:
        if all((root/name).is_file() for name in ('runner/llama-mtmd-cli.exe','smol.gguf','mmproj.gguf')):
            return root
    return None


def describe(raw):
    root = model_dir()
    if root is None:
        raise ValueError('未找到本地视觉模型，请使用含 models 文件夹的完整包。')
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/'frame.jpg'
        with Image.open(io.BytesIO(raw)) as im:
            if im.width * im.height > 40_000_000:
                raise ValueError('照片超过 4000 万像素')
            im.thumbnail((480, 480))
            ImageOps.exif_transpose(im).convert('RGB').save(path)
        cmd=[str(root/'runner/llama-mtmd-cli.exe'),'-m',str(root/'smol.gguf'),
             '--mmproj',str(root/'mmproj.gguf'),'--image',str(path),
             '-p','Describe this photo in one short English sentence.',
             '-t','4','-n','32','--temp','0','-c','2048']
        try:
            with _GATE:
                result=subprocess.run(cmd,capture_output=True,timeout=90,check=True,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except (OSError,subprocess.SubprocessError) as exc:
            raise ValueError('视觉推理未成功，请检查 models 目录和可用内存。') from exc
        caption=' '.join(result.stdout.decode('utf-8',errors='replace').split())
        if not caption: raise ValueError('模型未生成画面描述，请更换照片。')
        return caption[:110]


def storyboard(description, photos):
    if not photos: raise ValueError('本地视觉模式至少需要一张照片。')
    captions=[describe(raw) for raw,_ in photos]
    notes=[s.strip() for s in description.splitlines() if s.strip()]
    scenes=[]
    for i in range(4):
        caption=captions[i % len(captions)]
        title=notes[i % len(notes)][:16] if notes else f'旅行印象 · 第 {i+1} 幕'
        # Horizontal travel for wide views, zoom for close subjects.
        wide=any(key in caption.casefold() for key in ('mountain','lake','landscape','river','sky','beach','street','building'))
        motion=('pan-right','pan-left')[i%2] if wide else ('zoom-in','zoom-out')[i%2]
        scenes.append(dict(title=title,caption=caption,motion=motion))
    return scenes
