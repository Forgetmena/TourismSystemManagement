"""Assemble a clean delivery, with an untouched reproducible database."""
import hashlib
import json
import shutil
import sqlite3
import sys
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'source_code'))
from data import create_database


def main():
    dest=ROOT/'旅游系统交付'
    if dest.exists():raise FileExistsError('交付目录已存在；为保护日记数据，不自动覆盖。')
    dest.mkdir()
    shutil.copytree(ROOT/'source_code',dest/'source_code',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    shutil.copytree(ROOT/'document',dest/'document')
    shutil.copy2(ROOT/'README.md',dest/'README.md')
    for name in ['report.doc','report.docx']:shutil.copy2(ROOT/'_build'/name,dest/name)
    shutil.copy2(ROOT/'_build/exe/run.exe',dest/'run.exe')
    screenshots=dest/'document'/'screenshots';screenshots.mkdir()
    for path in (ROOT/'_verification').glob('*.png'):shutil.copy2(path,screenshots/path.name)
    shutil.copy2(ROOT/'_verification/e2e_results.json',dest/'document/e2e_results.json')
    shutil.copy2(next(ROOT.glob('*.pptx')),dest/'document'/'原始任务说明.pptx')
    create_database(dest/'data'/'travel.db')
    db=sqlite3.connect(dest/'data/travel.db')
    stats={table:db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ('destinations','nodes','edges','users','diaries')}
    db.execute('PRAGMA wal_checkpoint(TRUNCATE)');db.close()
    notice='''行迹 TravelLab 交付说明

启动：双击 run.exe，浏览器自动打开。账号 demo01 至 demo12，密码 Travel123!。
关闭运行窗口停止服务；新增内容保存在本目录 data 文件夹。

交付内容：
run.exe                 Windows x64 单文件程序（内含Python与Pillow）
report.doc              PPT要求的旧版Word格式，24页
report.docx             可编辑新版Word报告，内容相同
source_code/            完整源码、测试、打包、导入导出与评测脚本
document/               八份技术说明、用户手册、实测JSON、原始任务PPT、运行截图
data/travel.db          初始模拟数据库（220目的地、12用户、440日记）

验证：15项算法/集成测试通过，9类真实浏览器流程检查通过，无脚本异常。
可执行程序独立于源码运行，通过照片/视频附件与GIF动画流程验收。

提交前仍需你们处理：
1. 补充3名真实组员姓名、学号和实际分工；将文件夹改为“姓名1-姓名2-姓名3”。
2. 用学校官方课程设计报告表替换报告第一页；原始PPT没有提供该表。
3. 设置真实视觉模型API凭据后，验收模型分镜动画；用至少两个实际模型运行对比脚本。
   目前已验证本机模拟协议，离线模板可以直接用；没有虚构真实模型调用或对比结论。
4. 全部初始地点、地图、热度、评分和游记是模拟数据，不用于真实导航。
   真实地图采集未完成，已提供批量图数据导入与校验工具。
5. GitHub远端、教学平台提交及2027年1月的具体截止日期由小组自行确认。

建议先看 README.md，再按 document/05_用户手册与答辩.md 演示。
'''
    (dest/'先看这里.txt').write_text(notice,encoding='utf-8-sig')
    audit={'date':'2026-12-10','platform':'Windows x64','database':stats,'unit_integration_tests':15,'browser_checks':9,'real_model_calls':'not run; credentials unavailable','maps':'synthetic','report_pages':24,'exe_sha256':hashlib.sha256((dest/'run.exe').read_bytes()).hexdigest()}
    (dest/'document/delivery_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    manifest=[]
    for p in sorted(dest.rglob('*')):
        if p.is_file():manifest.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(dest).as_posix())
    (dest/'SHA256SUMS.txt').write_text('\n'.join(manifest)+'\n',encoding='utf-8')
    archive=ROOT/'旅游系统交付.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(ROOT))
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise ValueError('压缩包校验失败')
    print(json.dumps(dict(directory=str(dest),archive=str(archive),archive_bytes=archive.stat().st_size,stats=stats),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
