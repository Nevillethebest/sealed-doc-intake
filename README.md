# sealed-doc-intake

> **盖章材料扫描件的整理与验收技能（WorkBuddy / Claude Skill）** —— 把一包扫描 PDF 拆成「单位-材料」单份、按页哈希校验、过六道质检门禁，再归档成一个能交出去的整体包。
>
> 解决的是人眼+扫描仪那一关的问题：**空白背面被扫进来、双面扫成了单面、签字是打印体、日期没填、公章漏盖**。

```
$ python scripts/scan_inspect.py ~/Downloads/scan.pdf --dpi 100
# scan.pdf: 6 page(s)
# blank pages: [2, 4, 6]
# pages with no date candidate: [1, 3, 5]
{"page": 1, "blank": false, "ink": 0.02964, "dates": ["2026.12.28"], "text": "课题承担单位委托函\n…"}

$ python scripts/split_pages.py ~/Downloads/scan.pdf \
    --item "pages=1;out=example-university/example-university-entrustment.pdf" \
    --item "pages=3,5;out=example-university/example-university-applicant-undertaking.pdf"
[{"out": "…/entrustment.pdf", "pages": 1, "src_pages": [1], "size": 187692, "hash_ok": true}, …]
```

---

## 为什么做这个

科研项目申报、招投标、各类报批里，最后总有一堆**要纸质盖章、再扫描回来**的材料：联合申报协议、单位委托函、申报单位诚信承诺书、申请人诚信承诺书、资金来源承诺书……

扫描回来的 PDF 几乎一定有问题：

- 扫描仪把**空白背面**一起扫进来，一个 14 页的包里有 4 页是白的；
- 双面扫成单面，承诺书只剩 1 页、协议只剩 3 页，**缺了背面那页签字栏**；
- 签字是**打印体**（对方直接打字填上去的），不是手写；
- 日期栏空着，只写了「年 月 日」；
- 公章盖在另一页、章面单位是别家、一包里混了别家的材料。

这些问题**人眼能看出来，但 30 份扫下来每份 1 页都翻不过来**；OCR 又不可信——手写的「2026年12月28日」经常被认成「2o26年/2月28日」。

所以这个技能把这件事拆成两段：**脚本给出逐页事实**（空白页、墨水占比、OCR 文本、日期候选、签字页渲染图），**人（或模型）看图做验收判定**。验收标准写成六条门禁，每条都能落到「过 / 不过 / 待确认」。

## 六条质量门禁

| # | 门禁项 | 判定 |
|---|---|---|
| 1 | **日期是否填写** | 签字页必须有明确年月日；空白、只到年/月、「年 月 日」未填 都算未填 |
| 2 | **签字是否为手写** | 手写笔迹或签章才算；打印体姓名不算 |
| 3 | **公章是否加盖** | 有红色印章，且章面单位名与材料单位一致 |
| 4 | **页数是否完整** | 承诺书 2 页、协议 5 页；单面扫描会漏背面 |
| 5 | **正反是否配对** | 双面扫描常见 `p3+p5`，拆件要成对取 |
| 6 | **空白页是否剔除** | `ink < 0.002` 视为扫描带入的空白背面，不进归档件 |

关键在于：**日期 / 签字 / 公章不能只靠 OCR，必须渲染成图目视核对**。脚本负责把该看的页裁出来，判定以目视为准。

## 安装

```bash
git clone https://github.com/Nevillethebest/sealed-doc-intake.git
cd sealed-doc-intake
pip install pymupdf pypdf numpy pillow rapidocr-onnxruntime
```

需要 Python 3.9+。OCR 用 [RapidOCR](https://github.com/RapidAI/RapidOCR)（onnxruntime，无需 GPU、不联网）。

作为技能使用：把整个目录放进 WorkBuddy/Claude 的 skills 目录（例如 `~/.workbuddy/skills/sealed-doc-intake/`），`SKILL.md` 会被自动识别。

## 目录

```
SKILL.md                              技能主体：门禁 + 全流程
scripts/scan_inspect.py               逐页体检：空白判定 / 墨水占比 / OCR / 日期候选 / 渲染图
scripts/split_pages.py                按页拆分 + 逐页内容流哈希校验
references/quality-gate.md            门禁判定细则与真实踩坑（已脱敏）
references/wire-up-your-own-storage.md 接自己的云盘/在线表格：抽象步骤与自检
examples/README.md                    怎么自己造一份测试件
```

## 怎么用

1. 拿到新扫描件，先体检：`scan_inspect.py scan.pdf --dpi 100`，看哪几页是空白、哪几页没识别到日期。
2. 需要看图时：`scan_inspect.py scan.pdf --render-dir /tmp/out --crop-bottom`，然后看签字页的下半页（签字 + 日期通常在那）。
3. 按 OCR 判型 + 跨页承接判断配对，`split_pages.py` 拆出每份，`hash_ok` 全 True 才收。
4. 拆完对每份过六条门禁，结论写进清单备注（`# | 文件名 | 页数 | 来源 | 备注`）。
5. 归档命名 `单位-材料名[-后缀].pdf`，按单位建子文件夹；旧件移回收站并留追溯后缀。
6. 需要上线时接自己的云盘/表格（见 `references/wire-up-your-own-storage.md`），最后重建 `整体盖章材料.zip`。

## 已知限制

- 门禁 1/2/3 需要**看图**，脚本只提供渲染图和候选日期，不做最终判断（这是有意的：OCR 判手写和日期不可靠）。
- OCR 依赖 RapidOCR 的中文模型，低分辨率手机拍照件可能识别很差，建议扫描件 ≥ 200 dpi。
- 拆分后的哈希校验比对的是**内容流**，对「重新压缩/重新编码」过的源文件可能不适用（正常扫描件没问题）。
- 技能里的归档命名、清单格式是按「科研项目盖章材料」这套材料设计的，换领域时改 `SKILL.md` 的第四、五节即可。

## 协议

MIT
