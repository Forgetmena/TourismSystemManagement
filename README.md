# 行迹 TravelLab

行迹是一套可以在本机运行的个性化旅游系统。它用有向路网规划游览顺序，按步行距离筛选服务设施，并支持多用户日记、媒体附件、评分和照片动画。

## 运行源码

使用 Python 3.10 或更高版本。在仓库根目录执行以下命令。

```powershell
python -m pip install -r source_code/requirements.txt
python source_code/app.py
```

浏览器默认打开本机 8765 端口，端口被占用时以控制台输出为准。可用 demo01 至 demo12 登录，初始演示密码为 Travel123!。关闭进程即可停止服务。运行中产生的数据库与媒体在 data 目录。

## 北京开放路网

首页可直接进入北京邮电大学西土城校区、北京大学燕园和颐和园。初始库另有 220 张模拟路网，供算法测试。三张公开地图可离线加载，运行时无需地图密钥。

| 地点 | 节点 | 有向边 | 建筑与景点 | 服务设施 |
|---|---:|---:|---:|---:|
| 北邮西土城校区 | 617 | 1,442 | 70 | 93 |
| 北京大学燕园 | 1,766 | 3,986 | 70 | 71 |
| 颐和园 | 1,114 | 2,388 | 66 | 83 |

从北邮南门出发，选教三楼、北邮体育馆和校史馆。保持初始路况，比较步行距离最短、步行时间最短和混合交通三种结果。路程按接入点之间的道路折线累计，地点接入偏移上限为 45 米。车辆权限、班次和拥挤系数是课程参数，不能用于实地导航。

地图数据 © [OpenStreetMap 贡献者](https://www.openstreetmap.org/copyright)，由 [Geofabrik](https://download.geofabrik.de/asia/china/beijing.html) 提供。衍生数据按 ODbL 1.0 分发，详见 [来源、字段和重建说明](source_code/maps/NOTICE.md)。

## 核心算法

- 推荐使用容量为 K 的最小堆。标题精确查找采用开放寻址哈希表，正文采用单字、二元组倒排索引和 KMP。
- 单目标规划与附近设施复用 Dijkstra。多点闭环至 12 个目标使用 Held–Karp，13 至 30 个目标使用分支限界，超过搜索预算会提示。近似模式为最近邻加有向 2-opt。
- 日记正文用 Huffman 无损编码。可下载 .huf 文件，并用 source_code/tools/huffman_cli.py 解压。

## 照片动画

模板模式直接可用。本地视觉推理需要单独准备 SmolVLM 模型及 llama.cpp，权重未放入 Git。把 smol.gguf、mmproj.gguf 和 runner/llama-mtmd-cli.exe 及配套 DLL 放在根目录的 models 中。权重来自 [ggml-org 的 SmolVLM Q8_0 文件和配套投影](https://huggingface.co/ggml-org/SmolVLM-256M-Instruct-GGUF)，本地验证使用 [llama.cpp b13412](https://github.com/ggml-org/llama.cpp/releases/tag/b13412)。

可选的云端中文分镜支持 [DeepSeek 图片输入](https://api-docs.deepseek.com/zh-cn/guides/vision/)。运行 `python source_code/app.py --deepseek`，在本机终端隐藏输入密钥，或由进程环境提供 DEEPSEEK_API_KEY。不要把密钥写进代码或命令行参数。选中云端模式并生成时才会发送描述和去除 EXIF 信息的图片副本。模型输出分镜与镜头动作，由本机渲染 GIF。

## 验证和打包

```powershell
python -m unittest discover -s source_code/tests -v
python source_code/tools/audit.py data/travel.db
python source_code/tools/benchmark.py
```

浏览器测试需独立测试库和本机 Chrome。安装开发依赖，启动测试实例后，在另一个终端执行 e2e.py。设置 TRAVEL_TEST_LOCAL_AI=1 可同时验证本地照片推理。

```powershell
python -m pip install -r source_code/requirements-dev.txt
python source_code/app.py --no-browser --data-dir _build/test-data
# 另开一个终端
python source_code/tests/e2e.py
```

在 Windows 上运行 source_code/tools/build.ps1 可打包 run.exe，程序包含静态界面和公开路网。旧版 Release 和早期课程材料仅对应初版。当前代码以 main 为准。
