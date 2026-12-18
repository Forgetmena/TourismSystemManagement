"""Reproducible teaching fixtures and offline OSM-derived destinations."""
import real_maps
import hashlib
import json
import math
import random
import sqlite3
from pathlib import Path
from algorithms import huffman_compress

FACILITIES = ['超市', '卫生间', '餐厅', '咖啡馆', '商店', '图书馆', '食堂', '银行', '医务室', '停车场', '游客中心', '饮水处']
TAGS = ['自然', '人文', '摄影', '美食', '运动', '校园']
OSM_FACILITIES = ['长椅','休息亭','快餐店','游船码头','自动售货机','租船点','警务站','餐饮区','自行车停车点','取款机','医院','邮局','充电站','快递柜','邮筒','药店','便利店','书店','洗衣店','售货亭','纪念品店','售票点','面包店','理发店','冰淇淋店']
INTRO = {
    '南入口':'步行游览的起点，也可在外围环线换乘电瓶车。','观景台':'沿高台眺望园区，适合拍摄日出和远景。',
    '湖心亭':'临湖休憩点，适合观察水面倒影和水鸟。','古树园':'林荫步道穿过老树群，适合安静慢行。',
    '展览馆':'室内展区介绍园区沿革，可与纪念馆串联参观。','钟楼':'园区地标，可作为团队集合点。',
    '石桥':'步行穿过桥面可观察两侧水景。','文化长廊':'沿廊陈列地方故事和传统工艺介绍。',
    '荷塘':'夏季可近距离观察荷叶和水生植物。','竹林':'竹径遮阴，适合午后短途步行。',
    '纪念馆':'通过图文展陈了解园区历史。','山水园':'以叠石和水景为主题的庭园。',
    '风雨亭':'临时避雨、整理行程的休息点。','日晷广场':'可观察日影方向，适合自然科学主题游览。',
    '艺术馆':'室内展出绘画、雕塑与装置作品。','花圃':'季节花卉集中种植区，适合拍摄植物特写。',
    '木栈道':'沿水边铺设的木质步道，适合慢行。','北入口':'北侧进出园区的步行通道。',
    '音乐台':'小型户外表演空间，周边设有休憩区域。','水榭':'临水建筑，可从廊下欣赏园景。',
    '南校门':'校园参观的常用集合点，沿主路可达教学区。','校史馆':'通过校史档案与实物展陈了解办学历程。',
    '图书馆':'提供阅览和自习空间。','体育馆':'室内运动和赛事活动场地。','计算机楼':'计算机学科教学与实验场所。',
    '创新中心':'展示学生科技作品与实验项目。','礼堂':'校园典礼、演出与大型报告的举办场地。'
}

def node_intro(name, category, kind, row):
    topic=INTRO.get(name, INTRO.get(category))
    if not topic and category=='建筑':
        topic = '学生生活区，参观路线沿楼外道路通行。' if '宿舍' in name else f'校园参观点，可在地图中查询从此处到校史馆的步行路线。'
    return f'{name}位于{kind}第{row+1}区。'+(topic or '可作为步行路线的起点或目的地。')
SCHEMA = '''
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS destinations(id INTEGER PRIMARY KEY,name TEXT,kind TEXT,city TEXT,tags TEXT,heat INTEGER,rating REAL,description TEXT);
CREATE TABLE IF NOT EXISTS nodes(dest_id INTEGER,id INTEGER,name TEXT,category TEXT,x REAL,y REAL,description TEXT,PRIMARY KEY(dest_id,id));
CREATE TABLE IF NOT EXISTS edges(dest_id INTEGER,u INTEGER,v INTEGER,length REAL,congestion REAL,modes TEXT,PRIMARY KEY(dest_id,u,v));
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,salt TEXT,password TEXT,interests TEXT);
CREATE TABLE IF NOT EXISTS diaries(id INTEGER PRIMARY KEY,author INTEGER,dest_id INTEGER,title TEXT,body BLOB,raw_size INTEGER,heat INTEGER DEFAULT 0,tags TEXT,media TEXT,created TEXT);
CREATE TABLE IF NOT EXISTS ratings(user_id INTEGER,diary_id INTEGER,score INTEGER,PRIMARY KEY(user_id,diary_id));
CREATE TABLE IF NOT EXISTS uploads(id TEXT PRIMARY KEY,owner INTEGER,mime TEXT,name TEXT);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);
'''


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 150000).hex()


def create_database(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    if conn.execute('SELECT COUNT(*) FROM destinations').fetchone()[0]:
        real_maps.install(conn)
        conn.close(); return
    rng = random.Random(20261210)
    cities = ['北京', '上海', '杭州', '南京', '苏州', '成都', '重庆', '武汉', '西安', '长沙', '广州', '深圳', '厦门', '青岛', '济南', '天津', '昆明', '大理', '桂林', '福州']
    names = ['湖畔公园', '青山步道', '古城街区', '江湾湿地', '植物园', '文化园', '山林景区', '知行大学', '明理学院', '博雅大学', '求索学院']
    building_scene = ['南入口', '观景台', '湖心亭', '古树园', '展览馆', '钟楼', '石桥', '文化长廊', '荷塘', '竹林', '纪念馆', '山水园', '风雨亭', '日晷广场', '艺术馆', '花圃', '木栈道', '北入口', '音乐台', '水榭']
    building_campus = ['南校门', '第一教学楼', '第二教学楼', '实验中心', '行政楼', '研究院', '创新中心', '学生活动中心', '体育馆', '游泳馆', '东宿舍楼', '西宿舍楼', '计算机楼', '艺术楼', '礼堂', '校史馆', '报告厅', '北校门', '操场', '科学楼']
    for city_i, city in enumerate(cities):
        for name_i, name in enumerate(names):
            ident = city_i * len(names) + name_i + 1
            kind = '校园' if name_i >= 7 else '景区'
            tags = rng.sample(TAGS[:-1], 2) + (['校园'] if kind == '校园' else ['自然'])
            tags = list(dict.fromkeys(tags))
            title = f'{city}·{name}'
            conn.execute('INSERT INTO destinations VALUES(?,?,?,?,?,?,?,?)', (ident, title, kind, city, json.dumps(tags, ensure_ascii=False), rng.randint(300, 18000), round(rng.uniform(3.5, 5), 2), f'{title}是用于课程设计的模拟{kind}。含20处建筑、60处服务设施与独立道路图；非实地导航数据。'))
            for i in range(100):
                row, col = divmod(i, 10)
                if i < 20:
                    category, node_name = '建筑', (building_campus if kind == '校园' else building_scene)[i]
                elif i < 80:
                    category = FACILITIES[(i - 20) % len(FACILITIES)]
                    node_name = f'{category}{(i - 20) // len(FACILITIES) + 1}号'
                else:
                    category, node_name = '路口', f'路口{i - 79}'
                conn.execute('INSERT INTO nodes VALUES(?,?,?,?,?,?,?)', (ident, i, node_name, category, col * 100 + rng.uniform(-10, 10) + 30, row * 100 + rng.uniform(-10, 10) + 30, node_intro(node_name, category, kind, row)))
            coords = dict((i, (x, y)) for i, x, y in conn.execute('SELECT id,x,y FROM nodes WHERE dest_id=?', (ident,)))
            for i in range(100):
                row, col = divmod(i, 10)
                neighbors = []
                if col < 9: neighbors.append(i + 1)
                if row < 9: neighbors.append(i + 10)
                if col < 9 and row < 9: neighbors.append(i + 11)
                for j in neighbors:
                    modes = ['walk']
                    if kind == '校园' and (j - i != 11 or i % 3): modes.append('bike')
                    # Fixed cart loop on perimeter; no arbitrary point-to-point cart roads.
                    if kind == '景区' and ((i // 10 == j // 10 and row in (0, 9)) or (i % 10 == j % 10 and col in (0, 9))): modes.append('cart')
                    length = round(math.dist(coords[i], coords[j]) * rng.uniform(1.02, 1.18), 2)
                    for u, v in [(i, j), (j, i)]:
                        # Some diagonal roads are one-way; cardinal grid remains connected.
                        if j - i == 11 and u == j and i % 3 == 0: continue
                        conn.execute('INSERT INTO edges VALUES(?,?,?,?,?,?)', (ident, u, v, length, round(rng.uniform(.35, 1), 2), json.dumps(modes)))
    for i in range(1, 13):
        salt = hashlib.sha256(f'demo-salt-{i}'.encode()).digest()[:16].hex()
        conn.execute('INSERT INTO users VALUES(?,?,?,?,?)', (i, f'demo{i:02}', salt, password_hash('Travel123!', salt), json.dumps(rng.sample(TAGS, 3), ensure_ascii=False)))
    for i in range(1, 441):
        dest = (i - 1) % 220 + 1
        dname, tags = conn.execute('SELECT name,tags FROM destinations WHERE id=?', (dest,)).fetchone()
        body = f'在{dname}的一天\n\n从南入口出发，沿着道路走到观景点。清晨的光影很适合摄影，途中在咖啡馆休息，记录自然与人文的细节。\n\n建议先规划路线，再查询附近的卫生间和餐厅。这里的地图与经历都是课程演示数据，欢迎写下你自己的故事。'
        raw = body.encode()
        conn.execute('INSERT INTO diaries VALUES(?,?,?,?,?,?,?,?,?,?)', (i, (i - 1) % 12 + 1, dest, f'{dname}游记·第{(i - 1) // 220 + 1}篇', huffman_compress(raw), len(raw), rng.randint(0, 5000), tags, '[]', '2026-12-10T09:00:00+08:00'))
        for user in range(1, 5):
            conn.execute('INSERT INTO ratings VALUES(?,?,?)', (user, i, rng.randint(3, 5)))
    conn.execute("INSERT INTO meta VALUES('schema','1')")
    conn.commit()
    real_maps.install(conn)
    conn.close()


if __name__ == '__main__':
    import sys
    create_database(sys.argv[1] if len(sys.argv) > 1 else 'data/travel.db')
