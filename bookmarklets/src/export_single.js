(function () {
  var m = location.href.match(/table=(\d+)/);
  var tid = m ? m[1] : ('unknown_' + Date.now());
  var raw = document.body.innerText || '';
  if (!/Game log|Replay Ark Nova/i.test(raw)) {
    alert('当前页面似乎不是 BGA 的 gamereview 回放页面，请先打开对局回放页再点击此书签。');
    return;
  }
  var blob = new Blob([raw], { type: 'text/plain;charset=utf-8' });
  var url = URL.createObjectURL(blob);
  var a = document.createElement('a');
  a.href = url;
  a.download = 'arknova_' + tid + '.txt';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(function () { URL.revokeObjectURL(url); }, 2000);

  var toast = document.createElement('div');
  toast.textContent = '已导出 arknova_' + tid + '.txt';
  toast.style.cssText = 'position:fixed;top:20px;right:20px;z-index:999999;background:#16a34a;color:#fff;padding:10px 18px;border-radius:8px;font-family:sans-serif;font-size:14px;font-weight:600;box-shadow:0 8px 20px rgba(0,0,0,0.35);';
  document.body.appendChild(toast);
  setTimeout(function () { toast.remove(); }, 3000);
})();
