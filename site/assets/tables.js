/* 휴대폰에서 표를 줄마다 카드로 쌓을 수 있게 준비한다(2026-12-08).
   각 칸에 그 열의 머리글을 data-label 로 붙이고, 쌓아도 되는 표에만 .stack 을 단다.
   실제로 쌓는 것은 style.css 의 @media (max-width: 640px) 규칙이다 — 넓은 화면에서는 아무것도 바뀌지 않는다.
   숫자 비교표(.num)와 합친 칸(rowspan·colspan)이 있는 표는 칸 사이 비교가 중요해 옆으로 밀기를 그대로 둔다. */
(function () {
  function label(table) {
    if (table.classList.contains('num') || table.querySelector('[rowspan],[colspan]')) return;
    var heads = Array.prototype.map.call(table.querySelectorAll('thead th'), function (th) {
      return th.textContent.replace(/\s+/g, ' ').trim();
    });
    if (heads.length < 2) return;
    Array.prototype.forEach.call(table.querySelectorAll('tbody tr'), function (tr) {
      Array.prototype.forEach.call(tr.children, function (cell, i) {
        if (heads[i]) cell.setAttribute('data-label', heads[i]);
      });
    });
    table.classList.add('stack');
  }
  function run() {
    Array.prototype.forEach.call(document.querySelectorAll('.tbl-scroll > table, div.glossary > table'), label);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run);
  else run();
})();
