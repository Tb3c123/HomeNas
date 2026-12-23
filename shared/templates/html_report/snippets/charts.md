# Snippet biểu đồ tự chứa (dữ liệu giả)

Chép phần cần dùng, đặt `--a` bằng màu accent mà `suggest.py` gợi ý, thay số.
Trang chứa cần: `:root{color-scheme:light dark;--a:#2563eb;--track:light-dark(#e5e7eb,#30343c)}`.
Luôn ghi số bằng chữ cạnh hình (không chỉ dựa vào màu); một biểu đồ chỉ một thang đo.

## bar
Bar chart ngang: so độ lớn giữa vài mục. `--v` là phần trăm so với mục lớn nhất.
```html
<style>
.row{display:grid;grid-template-columns:6rem minmax(0,1fr) 3.5rem;gap:8px;align-items:center;margin:6px 0}
.row div{height:10px}
.row i{display:block;height:100%;width:var(--v);background:var(--a);border-radius:0 4px 4px 0}
.row b{text-align:right}
</style>
<div class="row" title="Mục A: 40"><span>Mục A</span><div><i style="--v:100%"></i></div><b>40</b></div>
<div class="row" title="Mục B: 25"><span>Mục B</span><div><i style="--v:62%"></i></div><b>25</b></div>
```

## donut
Một tỉ lệ trên tổng. Chu vi vòng là 100 nên `stroke-dasharray="<phần> <100-phần>"`.
```html
<svg width="112" viewBox="0 0 42 42" role="img" aria-label="Đã xong 70%">
  <title>Đã xong 70%</title>
  <circle cx="21" cy="21" r="15.915" fill="none" stroke="var(--track)" stroke-width="5"/>
  <circle cx="21" cy="21" r="15.915" fill="none" stroke="var(--a)" stroke-width="5"
    stroke-dasharray="70 30" transform="rotate(-90 21 21)"/>
  <text x="21" y="23.5" text-anchor="middle" font-size="7" fill="currentColor">70%</text>
</svg>
```

## sparkline
Xu hướng ngắn cạnh một con số. Trục y của SVG hướng xuống: số lớn thì `y` nhỏ.
```html
<svg width="100%" height="28" viewBox="0 0 100 28" preserveAspectRatio="none" role="img" aria-label="Tăng từ 10 lên 30">
  <title>10, 14, 13, 22, 30</title>
  <polyline points="0,25 25,20 50,21 75,12 100,3" fill="none" stroke="var(--a)"
    stroke-width="2" vector-effect="non-scaling-stroke"/>
</svg>
```

## timeline
Trình tự sự kiện theo thời gian.
```html
<style>
.tl{list-style:none;margin:0;padding:0}
.tl li{position:relative;margin-left:6px;padding:0 0 14px 18px;border-left:2px solid var(--track)}
.tl li::before{content:"";position:absolute;left:-6px;top:5px;width:10px;height:10px;border-radius:50%;background:var(--a)}
.tl time{display:block;font-size:.8rem;opacity:.7}
</style>
<ol class="tl">
  <li><time>09:05</time><b>Phát hiện</b></li>
  <li><time>09:47</time><b>Khôi phục</b></li>
</ol>
```

## compare
Hai cột Trước/Sau, vẫn hai cột ở 380px.
```html
<style>
.cmp{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.cmp div{border:1px solid var(--track);border-radius:10px;padding:10px;overflow-wrap:anywhere}
.cmp div+div{border:2px solid var(--a)}
.cmp b{display:block;font-size:1.4rem}
</style>
<div class="cmp">
  <div>Trước<b>34 giây</b>5 lần bấm</div>
  <div>Sau<b>12 giây</b>2 lần bấm</div>
</div>
```
