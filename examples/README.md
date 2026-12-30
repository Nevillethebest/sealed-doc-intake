# examples

仓库不带真实扫描件（含签名、公章、单位名，不能公开）。自己造一份测试件即可：

```bash
pip install pymupdf
python - <<'PY'
import fitz
doc = fitz.open()
for i, txt in enumerate(["委托函正文 第1页", "", "委托函签字页 2026.12.28"]):
    page = doc.new_page()
    if txt:
        page.insert_text((72, 100), txt, fontsize=14, fontname="china-s")
doc.save("example.pdf")   # 3 页：正文 / 空白 / 签字页
PY

python ../scripts/scan_inspect.py example.pdf --dpi 100
# 第 2 页 ink=0.0，会被标为 blank
```

> 合成件的字很少，ink 比例也低；真实扫描件（≥150 dpi 的纸质件）正常文字页 ink 在 0.02–0.06，
> 空白背面 ≈ 0，阈值 0.002 就是按这个分布定的。

真实场景里，把 `~/Downloads/` 里扫描仪生成的 PDF 换进去即可。
