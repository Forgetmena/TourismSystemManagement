# 行迹 TravelLab — 数据结构大作业

依据本目录《数据结构大作业》PPT（31页）实现的中文本地旅游系统，包含推荐、导航、周边设施查询、日记交流与旅行动画。

[下载 Windows 完整交付包](https://github.com/Forgetmena/TourismSystemManagement/releases/download/v1.0.0/TourismSystemManagement-v1.0.0-Windows-x64.zip) · [版本发布](https://github.com/Forgetmena/TourismSystemManagement/releases/tag/v1.0.0) · [Word 报告](report.docx) · [用户手册](document/05_用户手册与答辩.md)

![行迹旅游工作台](document/screenshots/02_discover.png)

## 运行

从上面的 Release 链接下载完整交付包，解压后双击 `run.exe`，等待浏览器自动打开。无需另行安装 Python。演示账号 `demo01` 至 `demo12`，密码均为 `Travel123!`。关闭运行窗口停止服务；新增内容保存在可执行文件旁的 `data` 文件夹。

开发模式（Python 3.10+）：

```powershell
python -m pip install -r source_code/requirements.txt
python source_code/app.py
```

默认地址 `http://127.0.0.1:8765`；端口占用时尝试后续19个端口，以启动窗口显示为准。`--no-browser` 禁止自动开浏览器，`--data-dir 路径` 指定数据位置。

## 已实现

- 多用户注册、登录、退出、独立会话与兴趣设置。
- 名称 / 类型 / 城市 / 兴趣联合索引查询；热度、评分、兴趣堆 Top-K。
- 220个模拟目的地，各100节点、20建筑、60设施、12类设施、495条有向边（261条物理道路）。
- 图形地图、点选、缩放、拖拽；距离 / 时间 / 限定交通 / 混合交通路线。
- 多点返回起点：≤12目标 Held–Karp 精确解；更多目标最近邻与有向2-opt近似解。
- 道路距离范围内的周边设施检索与归并排序；拥挤系数动态修改与持久化。
- 全体用户日记浏览、文本 / 图片 / 视频、作者编辑删除、浏览热度与单用户有效评分。
- 标题哈希精确查找，正文倒排索引与KMP全文检索，自行实现 Huffman 存储和下载解压。
- 根据照片和文字生成GIF；离线模板与可选视觉语言模型分镜模式明确区分。
- 数据持久化、JSON批量导入导出、算法性能对比、多模型实测脚本、自动化测试。

## 验证

```powershell
python -m unittest discover -s source_code/tests -v
python source_code/tools/benchmark.py
# 应用运行时，另开终端；需安装playwright和本机Chrome
python source_code/tests/e2e.py
```

`document/benchmark.json` 为真实本机基准结果。标准库排序等仅在测试或性能基线中使用；应用核心算法在 `source_code/algorithms.py`。

已有验证记录：15 项算法与集成测试通过，9 类浏览器流程检查通过。测试结果来自 2026 年 12 月 10 日的本机运行，详见 [测试记录](document/test_results.txt)、[浏览器验收](document/e2e_results.json) 与 [算法性能比较](document/08_算法性能实测.md)。

## 仓库内容

| 路径 | 内容 |
|---|---|
| `source_code/` | 应用源码、核心算法、自动化测试、批量数据和构建工具 |
| `document/` | 需求、设计、数据字典、算法说明、用户手册、实测记录与截图 |
| `report.doc` / `report.docx` | 24 页课程设计报告，两种 Word 格式 |
| `《数据结构大作业》.pptx` | 原始作业要求 |
| GitHub Release | 含 `run.exe`、源码、报告及初始模拟数据库的完整交付压缩包 |

源码模式首次运行会自动生成相同规模的模拟数据，运行数据、上传媒体、API 密钥及本机构建缓存不纳入版本控制。Word 报告与 Release 中的原交付说明保留 2026 年 12 月 10 日开发快照，GitHub 发布状态以本仓库为准。

## 交付前仍需完成的事项

1. 填写三位真实组员姓名、学号与实际分工；将交付文件夹改成“姓名1-姓名2-姓名3”。
2. PPT未提供学校官方课程设计报告表首页；当前报告包含一页可填写的替代封面，请替换为官方表格，保留其后正文。
3. 没有API密钥时无法真实验收模型分镜生成或跨模型比较。接口、脚本、评测标准已提供；不得将离线模板说成模型生成，也不得虚构模型结果。
4. 初始地图、地点、用户、评分与游记均为模拟数据，不能用于实地导航。PPT建议获取真实地图，当前未声称已完成真实地图采集。
5. 可执行程序仅在 Windows x64 环境验证；项目已发布至本 GitHub 仓库，未向教学平台提交。

文档提供了需求追踪、总体设计、数据字典、算法伪码、接口、测试、用户手册、答辩演示步骤和改进意见。
