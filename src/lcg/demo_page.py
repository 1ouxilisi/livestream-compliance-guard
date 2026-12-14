# -*- coding: utf-8 -*-
"""lcg.demo_page —— 单句试测页。

与定价页、体检页共用一套视觉：商家先粘一句，马上看到风险等级、命中词和
改写参考。页面只调用 /demo/analyze，固定纯规则，不消耗模型预算。
"""
# ruff: noqa: E501
from __future__ import annotations

from .brand import BRAND
from .theme import HEAD_EXTRA, THEME_CSS, bottom_nav, topbar
from .ui_js import INDUSTRY_JS

DEMO_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
__HEAD__
<title>单句试测 — __BRAND__</title>
<style>
__THEME__
.page{max-width:860px;margin:28px auto 60px;padding:38px 42px;background:#fff;border:1px solid var(--line);border-radius:20px;box-shadow:var(--shadow)}
.eyebrow{display:inline-flex;align-items:center;gap:8px;color:var(--brand);font-size:12px;font-weight:700;letter-spacing:.14em;margin:0 0 10px}
.eyebrow:before{content:"";width:20px;height:2px;background:var(--gold);border-radius:2px}
h1{font-size:29px;line-height:1.3;margin:0 0 8px;letter-spacing:-.02em}
.sub{color:var(--muted);font-size:14px;margin:0 0 20px}
.badge{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;border:1px solid var(--line);color:var(--muted);margin-left:8px;vertical-align:2px}
textarea{width:100%;min-height:140px;resize:vertical;padding:14px 15px;border-radius:14px;border:1px solid #d6dfd9;background:#fbfcfa;color:var(--ink);font:14px/1.75 inherit}
textarea:focus{outline:none;border-color:var(--brand);box-shadow:0 0 0 4px rgba(15,107,87,.10)}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;margin:14px 0 4px}
label{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)}
select{font:14px inherit;border-radius:10px;border:1px solid #d6dfd9;background:#fff;color:var(--ink);padding:9px 11px}
button{font:inherit;border-radius:11px;border:0;padding:11px 20px;cursor:pointer}
button.primary{background:linear-gradient(145deg,var(--brand),var(--brand-deep));color:#fff;font-weight:700;box-shadow:0 7px 18px rgba(15,107,87,.18)}
button.primary:disabled{opacity:.55;cursor:not-allowed}
.link{background:none;border:1px solid var(--line);color:var(--muted);border-radius:999px;padding:5px 11px;font-size:12px}
.link:hover{background:var(--panel);color:var(--ink)}
.meta{color:var(--muted);font-size:12px;margin-top:8px}
.samples{display:flex;gap:7px;flex-wrap:wrap;margin-top:4px}
#out{margin-top:24px}
.level{display:inline-flex;align-items:center;gap:8px;font-weight:800;font-size:13px;padding:5px 12px;border-radius:999px;border:1px solid currentColor}
.card{background:#fff;border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin-top:14px;box-shadow:var(--shadow-sm)}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:9px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12px}
tr:last-child td{border-bottom:none}
mark{background:#fef2f2;color:#b42318;padding:1px 4px;border-radius:4px}
.rw{white-space:pre-wrap;background:var(--brand-soft);border:1px solid #cfe2d8;border-radius:10px;padding:14px;margin-top:10px;font-size:14px}
.foot{color:var(--muted);font-size:12px;line-height:1.8;margin-top:24px;border-top:1px solid var(--line);padding-top:14px}
.err{color:#b42318;font-size:14px;margin-top:12px}
.hint{color:var(--muted);font-size:13px}
.k{color:var(--ink);font-weight:600}
@media (max-width:640px){
 .page{margin:12px 10px 40px;padding:24px 18px;border-radius:16px}
 h1{font-size:23px}
 .row{align-items:stretch}
 label{flex:1;min-width:120px}
 button.primary{width:100%}
 #cnt{width:100%;text-align:right;margin-top:2px}
 table{display:block;overflow-x:auto;white-space:nowrap}
}
</style>
</head>
<body>
__TOPBAR__
<div class="page">
  <p class="eyebrow">单句试测 · 免费</p>
  <h1>先试一句，看看怎么标<span class="badge">rules-only · 纯规则</span></h1>
  <p class="sub">粘一句直播话术，马上看风险等级、命中词和改法。不调模型、不传第三方 AI、原文不留存。</p>

  <textarea id="txt" maxlength="2000" placeholder="例如：这款减肥茶三天瘦十斤，无效全额退款，绝对安全无副作用。"></textarea>

  <div class="row">
    <label>行业
      <select id="industry">
        <option value="general">通用</option>
        <option value="jadeite">翡翠 / 珠宝</option>
        <option value="food">食品 / 保健食品</option>
        <option value="cosmetics">化妆品</option>
      </select>
    </label>
    <label>平台
      <select id="platform">
        <option value="douyin">抖音</option>
        <option value="kuaishou">快手</option>
        <option value="shipinhao">视频号</option>
        <option value="taobao">淘宝直播</option>
      </select>
    </label>
    <button class="primary" id="go">试测这一句</button>
    <span class="hint" id="cnt">0 / 2000</span>
  </div>
  <div class="samples">
    <button class="link" data-s="这款减肥茶三天瘦十斤，无效全额退款，绝对安全无副作用。">示例：绝对化</button>
    <button class="link" data-s="原价9999，今天直播间只要999，最后3单，拍完就没有了。">示例：价格误导</button>
    <button class="link" data-s="本品为普通食品，热量已标注，请按包装说明食用。">示例：干净话术</button>
  </div>

  <div id="out"></div>

  <div class="foot">
    <span class="k">这个页面做什么：</span>用版本化规则包做一次单句风险提示，命中词、依据和改法都可追溯；公开页只跑确定性规则层，不调用大模型。<br>
    <span class="k">边界：</span>只做风险提示和改写参考，不构成法律意见，也不承诺“包过审”。最终判断在平台、监管和商家自己。<br>
    <span class="k">数据：</span>本页不保存输入；每次请求只在内存里判一次，返回后即丢弃。
  </div>
</div>

<script>
(function(){
  var txt=document.getElementById('txt'), out=document.getElementById('out'),
      go=document.getElementById('go'), cnt=document.getElementById('cnt');
  var color={high:'#b42318',medium:'#b45309',low:'#a16207',clean:'#15803d'};
  var label={high:'高危',medium:'中风险',low:'提示',clean:'未见违规'};

  function esc(s){return String(s).replace(/[&<>"']/g,function(c){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}

  function sync(){cnt.textContent=txt.value.length+' / 2000';}
  txt.addEventListener('input',sync); sync();

  document.querySelectorAll('[data-s]').forEach(function(b){
    b.addEventListener('click',function(){txt.value=b.getAttribute('data-s');sync();});
  });

  function render(d){
    var lvl=d.detect.risk_level, c=color[lvl]||'#66736b', name=label[lvl]||lvl;
    var hits=d.detect.hits||[];
    var rows = hits.length ? hits.map(function(h){
      var src = h.source==='llm' ? '模型' : '规则';
      return '<tr><td><strong style="color:'+(color[h.severity]||'#66736b')+'">'+
        esc(label[h.severity]||h.severity)+'</strong></td><td>'+esc(h.category)+
        '</td><td><mark>'+esc(h.match)+'</mark></td><td>'+esc(src)+
        '</td></tr>';}).join('')
      : '<tr><td colspan="4" class="hint">这条没有命中规则。只是“本规则包未见违规”，不等于法律或平台审核通过。</td></tr>';

    var html='<span class="level" style="color:'+c+'">'+esc(name)+'</span>'+
      '<div class="card"><table><tr><th>等级</th><th>问题类型</th>'+
      '<th>命中词</th><th>来源</th></tr>'+rows+'</table></div>';

    var rw = d.rewrite ? String(d.rewrite.rewritten||'') : '';
    var bad = /(建议删除|请人工|需真实|下单咨询|私聊|内部价|加微信|扣1|转账|（)/;
    var opts = (d.rewrite && d.rewrite.options) ? d.rewrite.options : [];
    if(opts.length){
      html+='<div class="card"><div class="hint" style="margin-bottom:2px">可以照这句念</div>'+
        opts.map(function(o,i){
          var tag = (i>0 && o.bucket===opts[i-1].bucket) ? '或' : o.bucket;
          return '<div class="rw"><strong style="color:#0f766e">'+esc(tag)+'</strong>　'+esc(o.text)+
            (o.note?'<div class="meta">'+esc(o.note)+'</div>':'')+'</div>';
        }).join('')+
        '<div class="meta">按话术类型给的整句替换，已带上这句里的报价；念之前确认价格和证书编号属实。</div></div>';
    } else if(rw && !bad.test(rw)){
      html+='<div class="card"><div class="hint" style="margin-bottom:8px">规则改写参考 · 复检结果：<strong style="color:'+
        (color[d.rewrite.rewritten_risk]||'#66736b')+'">'+esc(label[d.rewrite.rewritten_risk]||d.rewrite.rewritten_risk)+
        '</strong></div><div class="rw">'+esc(rw)+'</div>'+
        '<div class="meta">改写词来自规则包替换表，每一处都能追溯；不是大模型润色句。发布前请人工确认语义仍然成立。</div></div>';
    } else if(d.rewrite){
      html+='<div class="card hint">这句需要人工改写：机械替换会留下占位词，直接展示反而是半成品。可以按上方建议改写，或把整段稿子放进整场体检。</div>';
    } else {
      html+='<div class="card hint">这条不需要改写：本规则包未见命中。</div>';
    }

    html+='<div class="meta">规则 '+esc(d.rules_version)+' · '+esc(d.rule_count)+
      ' 条 · 引擎 '+esc(d.version)+' · '+esc(d.elapsed_ms)+' ms</div>';
    out.innerHTML=html;
  }

  go.addEventListener('click',function(){
    if(!txt.value.trim()){out.innerHTML='<div class="err">先粘一句再试。</div>';return;}
    go.disabled=true; out.innerHTML='<div class="hint">正在判…</div>';
    fetch('demo/analyze',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({text:txt.value,
        industry:document.getElementById('industry').value,
        platform:document.getElementById('platform').value})})
    .then(function(r){return r.json().then(function(j){return {ok:r.ok,j:j};});})
    .then(function(res){
      if(!res.ok){out.innerHTML='<div class="err">'+esc(res.j.detail||res.j.error||'请求失败')+'</div>';return;}
      render(res.j);
    })
    .catch(function(e){out.innerHTML='<div class="err">'+esc(e.message)+'</div>';})
    .then(function(){go.disabled=false;});
  });
})();
</script>
__BOTTOMNAV__
__INDUSTRY_JS__
</body>
</html>
"""

DEMO_HTML = DEMO_TEMPLATE.replace("__THEME__", THEME_CSS).replace("__HEAD__", HEAD_EXTRA).replace("__BRAND__", BRAND).replace("__INDUSTRY_JS__", INDUSTRY_JS).replace(
    "__TOPBAR__", topbar("audit", contact=False)).replace(
    "__BOTTOMNAV__", bottom_nav("audit"))
