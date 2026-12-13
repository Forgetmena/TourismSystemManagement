"""Build the editable course report from the maintained project documentation."""
import json
import re
import sys
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

ROOT=Path(__file__).resolve().parents[2]
DOCS=ROOT/'document'
OUT=ROOT/'_build'


def performance_doc():
    b=json.loads((DOCS/'benchmark.json').read_text(encoding='utf-8'))
    lines=['# 算法性能实测与分析','','测试日期：2026年12月10日。环境：'+b['environment']['platform']+'，'+b['environment']['processor']+'，Python '+sys.version.split()[0]+'。固定种子20261210；一般每组7次中位数，多点3次、全排列1次。时间单位毫秒，数据与本次执行一致，不外推其他机器。','','## Top-K与全排序','','| 数据量 | K | 有界堆（ms） | 全量归并（ms） | 输出相同 |','|---|---|---|---|---|']
    for r in b['topk']:lines.append(f"|{r['n']}|10|{r['heap_ms']}|{r['full_merge_ms']}|{r['equal']}|")
    lines+=['','10万条只取10项时，堆只维护小集合，避免全量排序；本机实测约快12倍。Top-K仍需遍历候选以确定所有记录中的最优项，不把推荐阶段扫描误称为常数查询。','','## 最短路径','','| 目的地 | 策略 / 模式 | Dijkstra（ms） | Bellman–Ford（ms） | 距离一致 |','|---|---|---|---|---|']
    for r in b['shortest_path']:lines.append(f"|{r['dest']}|{r['strategy']} / {r['mode']}|{r['dijkstra_ms']}|{r['bellman_ms']}|{r['equal']}|")
    lines+=['','图规模100节点、495有向边。对非负权图，两者最短距离相同，Dijkstra通常更快；Bellman–Ford在边排列有利和提前终止时可能接近，不应只根据渐近复杂度推断小图绝对速度。','','## 多点路线','','| 目标数 | 精确法耗时（ms） | 近似法耗时（ms） | 精确 / 近似代价（m） | 误差 |','|---|---|---|---|---|']
    for r in b['tour']:lines.append(f"|{r['targets']}|{r.get('exact_ms','未执行')}|{r['heuristic_ms']}|{r.get('exact_cost','未知最优')} / {r['heuristic_cost']}|{str(r['gap_percent'])+'%' if 'gap_percent' in r else '未知'}|")
    lines+=['','4点与8点的动态规划最优值与全排列完全一致；8目标全排列约226ms，动态规划约3.7ms。12目标近似法约2.3ms，精确法约172ms，近似路线长2.705%；18目标没有求精确最优值，因此不计算或虚构误差。','','## 文本查询','','| 查询 | 命中数 | 倒排+KMP（ms） | 全扫描基线（ms） | 输出相同 |','|---|---|---|---|---|']
    for r in b['search']:lines.append(f"|{r['query']}|{r['matches']}|{r['index_ms']}|{r['scan_ms']}|{r['equal']}|")
    lines+=['','1万篇文本中稀有词可大幅减少候选；“自然”命中全部1万篇，倒排构造候选与KMP核验反而更慢。单字/短词高频搜索应考虑位置索引与索引策略改进。这个反例证明不能宣称索引在所有分布下更快。','','## 压缩大小与耗时','','| 原文（字节） | Huffman含头部（字节） | zlib基线（字节） | Huffman / zlib耗时（ms） |','|---|---|---|---|']
    for r in b['compression']:lines.append(f"|{r['raw_bytes']}|{r['huffman_bytes']}|{r['zlib_bytes']}|{r['huffman_ms']} / {r['zlib_ms']}|")
    lines+=['','zlib只作为实验基线，应用存储仍为自行实现Huffman。Huffman不利用重复子串，频率表也占空间，因此短文本膨胀、长重复文本仍弱于字典类压缩。后续可增加原文回退、紧凑码表与校验和，保留课程实现的可解释性。','','## 测试结果','','基础测试和浏览器测试的完整原始结果随附，模型适配使用本机模拟接口验证。跨真实模型的比较未执行，不能据此比较实际模型能力。']
    (DOCS/'08_算法性能实测.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def set_font(run, size=12, bold=False):
    run.font.name='Times New Roman';run.font.size=Pt(size);run.bold=bold
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')


def add_text(par,text,size=None):
    # Repository documentation uses plain text, inline code and links only.
    text=re.sub(r'\[([^\]]+)\]\([^)]*\)',r'\1',text)
    parts=re.split(r'(`[^`]+`)',text)
    for part in parts:
        r=par.add_run(part[1:-1] if part.startswith('`') else part)
        set_font(r,size or 12)
        if part.startswith('`'):r.font.name='Consolas';r.font.size=Pt(size or 10)


def table(doc,rows):
    cols=len(rows[0]);widths={2:[1.8,4.7],3:[1.3,2.2,3.0],4:[.8,1.6,2.7,1.4],5:[.7,1.35,1.45,1.6,1.4]}.get(cols,[6.5/cols]*cols)
    t=doc.add_table(rows=0,cols=cols);t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for c,w in zip(t.columns,widths):c.width=Inches(w)
    for i,data in enumerate(rows):
        cells=t.add_row().cells
        for j,cell in enumerate(cells):
            cell.width=Inches(widths[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP
            prop=cell._tc.get_or_add_tcPr();margins=OxmlElement('w:tcMar')
            for side in ('top','left','bottom','right'):
                el=OxmlElement('w:'+side);el.set(qn('w:w'),'75');el.set(qn('w:type'),'dxa');margins.append(el)
            prop.append(margins)
            borders=OxmlElement('w:tcBorders')
            for side in ('top','left','bottom','right'):
                el=OxmlElement('w:'+side);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');borders.append(el)
            prop.append(borders)
            if i==0:
                shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'E9EDE8');prop.append(shade)
            p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(2);p.paragraph_format.line_spacing=1.05
            add_text(p,data[j] if j<len(data) else '',9.5)
            if i==0:
                for r in p.runs:r.bold=True
        trpr=t.rows[-1]._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
        if i==0:trpr.append(OxmlElement('w:tblHeader'))
    doc.add_paragraph().paragraph_format.space_after=Pt(0)


def new_numbering(doc):
    root=doc.part.numbering_part.element
    aid=max([int(e.get(qn('w:abstractNumId'))) for e in root.findall(qn('w:abstractNum'))]+[0])+1
    nid=max([int(e.get(qn('w:numId'))) for e in root.findall(qn('w:num'))]+[0])+1
    abstract=OxmlElement('w:abstractNum');abstract.set(qn('w:abstractNumId'),str(aid))
    lvl=OxmlElement('w:lvl');lvl.set(qn('w:ilvl'),'0')
    for tag,value in [('start','1'),('numFmt','decimal'),('lvlText','%1.'),('lvlJc','left')]:
        el=OxmlElement('w:'+tag);el.set(qn('w:val'),value);lvl.append(el)
    abstract.append(lvl);root.append(abstract)
    num=OxmlElement('w:num');num.set(qn('w:numId'),str(nid));el=OxmlElement('w:abstractNumId');el.set(qn('w:val'),str(aid));num.append(el);root.append(num)
    return nid


def markdown(doc,text):
    lines=text.splitlines();i=0;code=False;num_id=None
    while i<len(lines):
        line=lines[i];i+=1
        if line.startswith('```'):code=not code;continue
        if code:
            p=doc.add_paragraph();p.paragraph_format.space_after=Pt(1);p.paragraph_format.line_spacing=1
            p.paragraph_format.keep_with_next=i<len(lines) and not lines[i].startswith('```')
            r=p.add_run(line);set_font(r,9);r.font.name='Consolas';continue
        if not line.strip():continue
        if line.startswith('|') and i<len(lines) and re.match(r'^\|[- :|]+\|?$',lines[i]):
            rows=[[v.strip() for v in line.strip('|').split('|')]];i+=1
            while i<len(lines) and lines[i].startswith('|'):
                rows.append([v.strip() for v in lines[i].strip('|').split('|')]);i+=1
            table(doc,rows);continue
        if line.startswith('#'):
            n=len(line)-len(line.lstrip('#'));p=doc.add_heading(line[n:].strip(),level=min(n,3))
            for r in p.runs:set_font(r,15 if n==1 else 13,True)
        else:
            style=None
            if re.match(r'^\d+\. ',line):
                style='List Number';line=re.sub(r'^\d+\. ','',line)
                if num_id is None:num_id=new_numbering(doc)
            elif line.startswith('- '):style='List Bullet';line=line[2:]
            p=doc.add_paragraph(style=style);add_text(p,line)
            if style=='List Number':
                np=OxmlElement('w:numPr');il=OxmlElement('w:ilvl');il.set(qn('w:val'),'0');ni=OxmlElement('w:numId');ni.set(qn('w:val'),str(num_id));np.append(il);np.append(ni);p._p.get_or_add_pPr().append(np)
            else:num_id=None


def main():
    performance_doc();OUT.mkdir(exist_ok=True)
    doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
    sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
    for name in ['Normal','Title','Heading 1','Heading 2','Heading 3','List Bullet','List Number']:
        st=doc.styles[name];st.font.name='Times New Roman';st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体');st.font.color.rgb=RGBColor(0,0,0)
    normal=doc.styles['Normal'];normal.font.size=Pt(12);normal.paragraph_format.line_spacing=1.1;normal.paragraph_format.space_after=Pt(6)
    for n in [1,2,3]:
        st=doc.styles[f'Heading {n}'];st.paragraph_format.keep_with_next=True;st.paragraph_format.space_before=Pt(12);st.paragraph_format.space_after=Pt(6)
    for b in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):b.set(qn('w:val'),'nil')
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=footer.add_run('第 ');set_font(r,9)
    r=footer.add_run();field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');r._r.addnext(field)
    r=footer.add_run(' 页');set_font(r,9)
    p=doc.add_paragraph();p.paragraph_format.space_before=Pt(35);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run('数据结构课程设计报告'),22,True)
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;set_font(p.add_run('基于大模型的个性化旅游系统'),18,True)
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;set_font(p.add_run('行迹 TravelLab'),16)
    doc.add_paragraph('')
    table(doc,[['项目','填写内容'],['课程 / 学院','数据结构 / 计算机学院'],['组员1姓名 / 学号','待填写真实信息'],['组员2姓名 / 学号','待填写真实信息'],['组员3姓名 / 学号','待填写真实信息'],['教师','张海旸（依据原始PPT）'],['学年 / 学期','2026—2027，具体学期待核对'],['报告日期','2026年12月10日'],['实际分工','由三位组员依据真实工作填写']])
    p=doc.add_paragraph();add_text(p,'说明：本页为可填写替代封面。原始PPT要求使用学校课程设计报告表首页，但文件夹未提供该表，请提交前替换本页，保留其后正文。',10)
    doc.add_page_break();doc.add_heading('报告阅读说明',level=1)
    for text in ['本报告依据原始31页《数据结构大作业》PPT编制，覆盖任务描述、功能需求、总体方案、数据结构与字典、模块算法、应用与测试、评价改进及用户说明。完整源码、自动测试和原始性能结果与报告一并交付。','系统提供本地中文图形界面、多用户会话、目的地推荐、路线规划、周边设施、日记交流和旅行动画。初始库是固定种子模拟数据，满足规模要求；不用于实地导航。','当前缺少真实模型凭据，因此真实AIGC模型分镜联调和跨模型实测尚未完成。已提供适配接口、离线模板和可执行评测脚本，并完成本机模拟协议测试。不能把离线模板当作大模型结果。','提交前需补齐三人真实姓名学号、实际分工、学校官方首页，并按三人姓名重命名交付目录。截止仅知2027年1月，具体日期以课程通知为准。']:
        add_text(doc.add_paragraph(),text)
    doc.add_heading('正文内容',level=2)
    files=sorted(DOCS.glob('[0-9][0-9]_*.md'))
    for path in files:add_text(doc.add_paragraph(),path.read_text(encoding='utf-8').splitlines()[0].lstrip('# ').strip())
    for index,path in enumerate(files):
        if index==0:doc.add_page_break()
        markdown(doc,path.read_text(encoding='utf-8'))
    p=doc.add_heading('附录：应用执行截图',level=1);p.paragraph_format.page_break_before=True
    for name,title in [('02_discover.png','图1 目的地推荐、Top-K与数据规模'),('03_map.png','图2 路线规划与有向道路图'),('05_diary_detail.png','图3 多媒体日记与Huffman存储'),('06_animation.png','图4 旅行照片离线模板动画')]:
        path=ROOT/'_verification'/name
        if not path.exists():continue
        # Image fits a half-page only if its height permits; preserve aspect ratio.
        from PIL import Image
        w,h=Image.open(path).size
        width=min(6.5,5.5*w/h)
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True;p.paragraph_format.line_spacing=1;p.add_run().add_picture(str(path),width=Inches(width))
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;add_text(p,title,10)
        if name!='06_animation.png':doc.add_page_break()
    doc.core_properties.title='数据结构课程设计：个性化旅游系统';doc.core_properties.subject='需求、架构、算法、测试、评价与用户说明';doc.core_properties.author='课程小组（待填写）'
    target=OUT/'report.docx';doc.save(target);print(target)


if __name__=='__main__':main()
