# -*- coding: utf-8 -*-
"""lcg.audit_page —— 在线「整场话术体检」页与报告生成器。

产品定位：不卖“次数”，卖“结果”。用户粘贴一段直播话术，直接得到一份
可打印/转发的 A4 风格 HTML 报告：整体风险、先改哪几句、问题类型、逐句清单。

纯规则路径，不调 LLM、不消耗 token；适合作为免费 lead magnet，也适合
把报告另存为 PDF 发给老板/运营。
"""
# ruff: noqa: E501
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
from typing import Any

from . import aggregator, pipeline, rewrite_lib, rules_store
from .brand import BRAND, SITE_URL
from .theme import CONTACT_ONCLICK, HEAD_EXTRA, THEME_CSS, bottom_nav, topbar
from .ui_js import INDUSTRY_JS

COPY_JS = r"""<script>
(function(){
  var btn=document.getElementById('copyFixes');
  if(!btn)return;
  function collect(){
    return Array.prototype.map.call(document.querySelectorAll('.fix'),function(b,i){
      var q=b.querySelector('.quote');var say=[];
      Array.prototype.forEach.call(b.querySelectorAll('.say-item'),function(el){
        var c=el.cloneNode(true);var t=c.querySelector('.say-tag');if(t)t.remove();
        var s=(c.textContent||'').trim();if(s)say.push(s);
      });
      if(!say.length)return '';
      return (i+1)+'. '+((q&&q.textContent)||'').trim()+'\n   改法：'+say.join('\n   或：');
    }).filter(Boolean);
  }
  btn.addEventListener('click',function(){
    var lines=collect();
    if(!lines.length){btn.textContent='这份报告没有高危句';return;}
    var text='开播前 · 可照念改法（'+lines.length+' 句）\n\n'+lines.join('\n\n');
    function done(){btn.textContent='已复制 '+lines.length+' 句';setTimeout(function(){btn.textContent='复制重点改法';},2200);}
    function fallback(){
      var ta=document.createElement('textarea');ta.value=text;ta.style.position='fixed';ta.style.opacity='0';
      document.body.appendChild(ta);ta.select();
      try{document.execCommand('copy');done();}catch(e){btn.textContent='复制失败，请手动选择';}
      document.body.removeChild(ta);
    }
    if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(done).catch(fallback);}
    else{fallback();}
  });
})();
</script>"""



ANNOTATE_JS = r"""<script>
(function(){
  var ta=document.querySelector('textarea[name=script]');
  var box=document.getElementById('annot');
  var head=document.getElementById('liveCount');
  var state=document.getElementById('liveState');
  if(!ta||!box)return;
  var timer=null, ctrl=null, last='';
  var LEVEL_CLASS={high:'lvl-high',medium:'lvl-medium',low:'lvl-low',clean:'lvl-clean'};
  function setState(s){ if(state) state.textContent=s; }
  function renderEmpty(msg){
    box.innerHTML='';
    var p=document.createElement('p');p.className='annot-empty';p.textContent=msg;box.appendChild(p);
  }
  function quickRender(text){
    var parts=[];
    text.split(/\n+/).forEach(function(line){
      var m=line.match(/[^。！？!?；;]+[。！？!?；;]?/g)||[];
      m.forEach(function(x){x=x.trim();if(x)parts.push(x);});
    });
    box.innerHTML='';
    parts.slice(0,200).forEach(function(s,i){
      var sp=document.createElement('span');
      sp.className='seg lvl-pending';
      var n=document.createElement('span');n.className='sn';n.textContent=i+1;
      sp.appendChild(n);sp.appendChild(document.createTextNode(s));
      box.appendChild(sp);box.appendChild(document.createTextNode(' '));
    });
    if(!parts.length){renderEmpty('没识别到句子，换行或句号分隔会更准。');return;}
    head.innerHTML='已识别 <span class="live-count">'+parts.length+'</span> 句';
    setState('检查中…');
  }
  function render(d){
    box.innerHTML='';
    var segs=d.segments||[];
    segs.forEach(function(s){
      var sp=document.createElement('span');
      sp.className='seg '+(LEVEL_CLASS[s.level]||'lvl-clean');
      if(s.cats&&s.cats.length){sp.title=s.cats.join(' · ');}
      var n=document.createElement('span');n.className='sn';n.textContent=s.seq;
      sp.appendChild(n);
      sp.appendChild(document.createTextNode(s.text));
      box.appendChild(sp);
      box.appendChild(document.createTextNode(' '));
    });
    if(!segs.length){renderEmpty('没识别到句子，换行或句号分隔会更准。');return;}
    var c=d.counts||{};
    head.innerHTML='已识别 <span class="live-count">'+d.total+'</span> 句';
    if(d.truncated){head.innerHTML+='（只预览前 '+d.total+' 句）';}
    setState((c.high||0)+' 高危 · '+(c.medium||0)+' 中风险 · '+(c.low||0)+' 提示');
  }
  function check(){
    var text=ta.value.trim();
    if(!text){
      renderEmpty('把口播稿粘在这里，自动标出会被限流、下架的句子。');
      head.textContent='粘上就先检查，不用点按钮';setState('');last='';return;
    }
    if(text===last)return;
    last=text;setState('检查中…');
    if(ctrl)ctrl.abort();
    ctrl=new AbortController();
    var sel=document.getElementById('industrySel');
    var body={text:text,industry:(sel&&sel.value)||'jadeite',platform:'douyin'};
    fetch('/api/annotate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:ctrl.signal})
      .then(function(r){if(!r.ok)throw new Error('http '+r.status);return r.json();})
      .then(render)
      .catch(function(e){if(e.name!=='AbortError'){setState('预览失败，点“生成报告”照常可用');}});
  }
  function later(){clearTimeout(timer);timer=setTimeout(check,500);}
  ta.addEventListener('input',function(){quickRender(ta.value);later();});
  ta.addEventListener('paste',function(){setTimeout(function(){quickRender(ta.value);check();},40);});
  var sel=document.getElementById('industrySel');
  if(sel)sel.addEventListener('change',function(){last='';later();});
  if(ta.value.trim()){later();}else{renderEmpty('把口播稿粘在这里，自动标出会被限流、下架的句子。');}
})();
</script>"""


DRAFT_JS = r"""<script>
(function(){
  var el=document.getElementById('draftData');
  if(!el)return;
  var items=[];
  try{items=JSON.parse(el.textContent);}catch(e){return;}
  var box=document.getElementById('draftText');
  var stat=document.getElementById('draftStat');
  if(!box||!stat)return;
  var bySeq={}, changed={};
  items.forEach(function(it){bySeq[it.seq]=it;});
  var total=items.filter(function(it){return it.say&&it.say.length;}).length;
  function line(seq){return box.querySelector('[data-seq="'+seq+'"]');}
  function paint(seq,flash){
    var it=bySeq[seq],p=line(seq);
    if(!it||!p)return;
    var txt=(changed[seq]!==undefined)?changed[seq]:it.text;
    var t=p.querySelector('.dlt');
    if(t)t.textContent=txt;
    p.classList.toggle('changed',changed[seq]!==undefined);
    if(flash){p.classList.remove('flash');void p.offsetWidth;p.classList.add('flash');}
  }
  function updateStat(){stat.textContent='已换 '+Object.keys(changed).length+' / '+total+' 句';}
  document.addEventListener('click',function(e){
    var b=e.target.closest?e.target.closest('.use'):null;
    if(!b)return;
    e.preventDefault();
    var seq=b.getAttribute('data-seq'),say=b.getAttribute('data-say');
    if(!seq||say===null)return;
    changed[seq]=say;paint(seq,true);updateStat();
    b.classList.add('used');var old=b.textContent;b.textContent='已用';
    setTimeout(function(){b.textContent=old;b.classList.remove('used');},1400);
  });
  var all=document.getElementById('applyAll');
  if(all)all.addEventListener('click',function(){
    var used={};
    items.forEach(function(it){
      if(changed[it.seq]!==undefined){used[changed[it.seq]]=1;}
    });
    items.forEach(function(it){
      if(!it.say||!it.say.length||changed[it.seq]!==undefined)return;
      var pick='';
      for(var i=0;i<it.say.length;i++){
        if(!used[it.say[i]]){pick=it.say[i];break;}
      }
      if(!pick)pick=it.say[0];
      changed[it.seq]=pick;used[pick]=1;paint(it.seq,true);
    });
    updateStat();
  });
  var reset=document.getElementById('resetDraft');
  if(reset)reset.addEventListener('click',function(){
    changed={};items.forEach(function(it){paint(it.seq,false);});updateStat();
  });
  function plain(){
    return items.map(function(it){return (changed[it.seq]!==undefined)?changed[it.seq]:it.text;}).join('\n');
  }
  var copy=document.getElementById('copyDraft');
  if(copy)copy.addEventListener('click',function(){
    var text=plain();
    function done(){copy.textContent='已复制，去粘到提词器';setTimeout(function(){copy.textContent='复制改好的稿';},2200);}
    function fallback(){
      var ta=document.createElement('textarea');ta.value=text;ta.style.position='fixed';ta.style.opacity='0';
      document.body.appendChild(ta);ta.select();
      try{document.execCommand('copy');done();}catch(e){copy.textContent='复制失败，请手动选择';}
      document.body.removeChild(ta);
    }
    if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(done).catch(fallback);}
    else{fallback();}
  });
  var tp=document.getElementById('tp'),openTp=document.getElementById('openTp');
  if(tp&&openTp){
    var tpText=document.getElementById('tpText'),tpProg=document.getElementById('tpProg');
    var tpStage=document.getElementById('tpStage'),ti=0;
    var fs=parseInt(localStorage.getItem('lcg_tp_fs')||'38',10)||38;
    function lines(){return items.map(function(it){return changed[it.seq]!==undefined?changed[it.seq]:it.text;});}
    function clampFs(v){return Math.max(22,Math.min(64,v));}
    function paintTp(){
      var L=lines();if(!L.length)return;
      if(ti<0)ti=0;if(ti>L.length-1)ti=L.length-1;
      tpText.textContent=L[ti];tpText.style.fontSize=fs+'px';
      tpProg.textContent=(ti+1)+' / '+L.length;
    }
    function openTpFn(){ti=0;paintTp();tp.hidden=false;document.documentElement.style.overflow='hidden';}
    function closeTpFn(){tp.hidden=true;document.documentElement.style.overflow='';}
    openTp.addEventListener('click',openTpFn);
    document.getElementById('tpClose').addEventListener('click',closeTpFn);
    document.getElementById('tpNext').addEventListener('click',function(){ti++;paintTp();});
    document.getElementById('tpPrev').addEventListener('click',function(){ti--;paintTp();});
    document.getElementById('tpPlus').addEventListener('click',function(){fs=clampFs(fs+2);localStorage.setItem('lcg_tp_fs',String(fs));paintTp();});
    document.getElementById('tpMinus').addEventListener('click',function(){fs=clampFs(fs-2);localStorage.setItem('lcg_tp_fs',String(fs));paintTp();});
    tpStage.addEventListener('click',function(e){
      var r=tpStage.getBoundingClientRect();
      if(e.clientX-r.left>r.width/2){ti++;}else{ti--;}
      paintTp();
    });
    document.addEventListener('keydown',function(e){
      if(tp.hidden)return;
      if(e.key==='ArrowRight'||e.key===' '){e.preventDefault();ti++;paintTp();}
      else if(e.key==='ArrowLeft'){e.preventDefault();ti--;paintTp();}
      else if(e.key==='Escape'){closeTpFn();}
    });
  }
  document.addEventListener('click',function(e){
    var b=e.target.closest?e.target.closest('.vote button'):null;
    if(!b)return;
    var wrap=b.closest('.vote');if(!wrap)return;
    var seq=wrap.getAttribute('data-seq')||'',cat=wrap.getAttribute('data-cat')||'';
    var vote=b.getAttribute('data-vote')||'';
    var msg=wrap.querySelector('em');
    wrap.querySelectorAll('button').forEach(function(x){x.disabled=true;});
    if(msg)msg.textContent='记下了';
    fetch('/feedback',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},
      body:new URLSearchParams({seq:seq,vote:vote,category:cat})})
      .then(function(r){return r.json();})
      .then(function(j){if(msg)msg.textContent=j&&j.ok?'记下了':'没记上';})
      .catch(function(){if(msg)msg.textContent='没记上';});
  });
  updateStat();
})();
</script>"""


SHARE_JS = r"""<script>
(function(){
  var dataEl=document.getElementById('shareData');
  var btn=document.getElementById('saveCard');
  if(!dataEl||!btn)return;
  var d;try{d=JSON.parse(dataEl.textContent);}catch(e){return;}
  var modal=document.getElementById('cardModal'),img=document.getElementById('cardImg');
  var dl=document.getElementById('cardDl');
  var W=1080,PAD=72,CW=W-PAD*2;
  var FONT='"PingFang SC","Hiragino Sans GB","Microsoft YaHei",system-ui,sans-serif';
  var INK='#16211c',MUTED='#6b7a72',BRAND='#0f6b57',LINE='#e2e8e3',BG='#f7f5ef';
  var LV={high:['高危','#b91c1c','#fee2e2'],medium:['中风险','#c2410c','#ffedd5'],low:['提示','#a16207','#fef9c3']};
  function f(size,weight){return (weight||400)+' '+size+'px '+FONT;}
  function wrap(ctx,text,maxW){
    var lines=[],cur='';
    text=String(text||'');
    for(var i=0;i<text.length;i++){
      var ch=text.charAt(i);
      if(ch==='\n'){lines.push(cur);cur='';continue;}
      if(cur&&ctx.measureText(cur+ch).width>maxW&&'。，、；：！？）》”'.indexOf(ch)<0){lines.push(cur);cur=ch;}
      else{cur+=ch;}
    }
    if(cur||!lines.length)lines.push(cur);
    return lines;
  }
  function rr(ctx,x,y,w,h,r){
    ctx.beginPath();
    ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);
    ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();
  }
  function tag(ctx,x,y,text,fg,bg){
    ctx.font=f(20,700);
    var tw=ctx.measureText(text).width+22;
    ctx.fillStyle=bg;rr(ctx,x,y,tw,28,7);ctx.fill();
    ctx.fillStyle=fg;ctx.fillText(text,x+11,y+3);
    return tw;
  }
  function draw(){
    var tmp=document.createElement('canvas');tmp.width=W;tmp.height=10;
    var m=tmp.getContext('2d');
    m.font=f(46,800);
    var titleLines=wrap(m,d.title||'话术体检报告',CW).slice(0,3);
    var items=(d.items||[]).map(function(it){
      m.font=f(27,400);
      var q=wrap(m,it.text,CW-56);
      m.font=f(25,400);
      var s=wrap(m,it.say||'这条建议删掉，或改成可举证的客观描述。',CW-96);
      return {it:it,q:q,s:s};
    });
    var y=PAD,brandH=48,statsH=118,secH=44;
    y+=brandH+28;
    y+=titleLines.length*60+14;
    y+=32+30;
    y+=statsH+40;
    y+=secH+16;
    var cards=[];
    items.forEach(function(o){
      var cardH=24+34+10+o.q.length*40+14+(18+26+8+o.s.length*38+18)+22;
      cards.push(cardH);y+=cardH+18;
    });
    y+=26;
    var footH=150;
    y+=footH+26+54;
    var H=Math.ceil(y+PAD);
    var c=document.createElement('canvas');c.width=W;c.height=H;
    var ctx=c.getContext('2d');ctx.textBaseline='top';
    ctx.fillStyle=BG;ctx.fillRect(0,0,W,H);
    y=PAD;
    ctx.fillStyle=BRAND;ctx.beginPath();ctx.arc(PAD+24,y+24,24,0,Math.PI*2);ctx.fill();
    ctx.fillStyle='#fff';ctx.font=f(26,800);ctx.textAlign='center';ctx.fillText('检',PAD+24,y+9);ctx.textAlign='left';
    ctx.fillStyle=INK;ctx.font=f(28,800);ctx.fillText('开播前',PAD+60,y+2);
    ctx.fillStyle=MUTED;ctx.font=f(18,400);ctx.fillText('直播话术，先过一遍',PAD+60,y+36);
    ctx.textAlign='right';ctx.fillStyle=MUTED;ctx.font=f(20,600);ctx.fillText('话术体检报告',W-PAD,y+16);ctx.textAlign='left';
    y+=brandH+28;
    ctx.fillStyle=INK;ctx.font=f(46,800);
    titleLines.forEach(function(t,i){ctx.fillText(t,PAD,y+i*60);});
    y+=titleLines.length*60+14;
    ctx.fillStyle=MUTED;ctx.font=f(21,400);
    ctx.fillText((d.date||'')+' · 行业 '+d.industry+' · 平台 '+d.platform+' · 共 '+(d.total||0)+' 句',PAD,y);
    y+=32+30;
    var gap=14,bw=(CW-gap*3)/4;
    var stats=[['high','高危'],['medium','中风险'],['low','提示'],['clean','未见违规']];
    stats.forEach(function(s,i){
      var x=PAD+i*(bw+gap);
      ctx.fillStyle='#fff';rr(ctx,x,y,bw,statsH,14);ctx.fill();
      ctx.strokeStyle=LINE;ctx.lineWidth=1;rr(ctx,x+.5,y+.5,bw-1,statsH-1,14);ctx.stroke();
      var col=s[0]==='high'?'#b91c1c':s[0]==='medium'?'#c2410c':s[0]==='low'?'#a16207':'#15803d';
      ctx.fillStyle=col;ctx.font=f(46,800);ctx.fillText(String(d.counts[s[0]]||0),x+24,y+20);
      ctx.fillStyle=MUTED;ctx.font=f(20,400);ctx.fillText(s[1],x+24,y+78);
    });
    y+=statsH+40;
    ctx.fillStyle=INK;ctx.font=f(30,800);ctx.fillText('先改这几句',PAD,y);
    var fx=Number(d.fix_total||items.length);
    var sub=fx>items.length?('共 '+fx+' 句有改法 · 这里列前 '+items.length+' 条'):('共 '+fx+' 句有改法');
    ctx.fillStyle=MUTED;ctx.font=f(19,400);ctx.textAlign='right';ctx.fillText(sub,W-PAD,y+8);ctx.textAlign='left';
    y+=secH+16;
    items.forEach(function(o,idx){
      var cardH=cards[idx],x=PAD+28,iy=y+24;
      ctx.fillStyle='#fff';rr(ctx,PAD,y,CW,cardH,18);ctx.fill();
      ctx.strokeStyle=LINE;rr(ctx,PAD+.5,y+.5,CW-1,cardH-1,18);ctx.stroke();
      var lv=LV[o.it.level]||LV.low;
      ctx.fillStyle=MUTED;ctx.font=f(21,600);ctx.fillText('第 '+o.it.seq+' 句',x,iy+4);
      tag(ctx,x+92,iy,lv[0],lv[1],lv[2]);
      iy+=44;
      ctx.fillStyle=INK;ctx.font=f(27,400);
      o.q.forEach(function(line,i){ctx.fillText(line,x,iy+i*40);});
      iy+=o.q.length*40+14;
      var sh=18+26+8+o.s.length*38+18;
      ctx.fillStyle='#f0fdf4';rr(ctx,x,iy,CW-56,sh,10);ctx.fill();
      ctx.fillStyle='#15803d';rr(ctx,x,iy,4,sh,2);ctx.fill();
      ctx.fillStyle=BRAND;ctx.font=f(19,800);ctx.fillText('改成',x+18,iy+16);
      ctx.fillStyle='#14532d';ctx.font=f(25,400);
      o.s.forEach(function(line,i){ctx.fillText(line,x+18,iy+52+i*38);});
      y+=cardH+18;
    });
    y+=26;
    ctx.strokeStyle=LINE;ctx.beginPath();ctx.moveTo(PAD,y);ctx.lineTo(W-PAD,y);ctx.stroke();
    y+=26;
    ctx.fillStyle=INK;ctx.font=f(24,800);ctx.fillText('开播前 · 直播话术体检',PAD,y);
    ctx.fillStyle=MUTED;ctx.font=f(19,400);ctx.fillText(d.site||'',PAD,y+38);
    ctx.fillStyle=BRAND;ctx.font=f(19,600);ctx.fillText('扫码加微信，帮你跑下一场',PAD,y+70);
    ctx.fillStyle=MUTED;ctx.font=f(17,400);
    ctx.fillText('规则命中为风险提示，不构成法律意见，也不承诺“包过审”。',PAD,H-PAD-44);
    ctx.fillText('谐音、暗示、语境类风险需人工复核；报告不传第三方 AI，原文不落库。',PAD,H-PAD-20);
    var qr=new Image();
    qr.onload=function(){
      var qs=150,qx=W-PAD-qs;
      ctx.fillStyle='#fff';rr(ctx,qx-6,y-6,qs+12,qs+12,12);ctx.fill();
      ctx.drawImage(qr,qx,y,qs,qs);
      finish(c);
    };
    qr.onerror=function(){finish(c);};
    qr.src=d.qr||'/static/contact_qr.png';
  }
  function finish(c){
    var url=c.toDataURL('image/png');
    img.src=url;dl.href=url;
    var day=(d.date||'').slice(0,10).replace(/-/g,'');
    dl.download='开播前_体检报告_'+day+'.png';
    modal.hidden=false;
    var hint=document.getElementById('cardHint');
    if(hint)hint.textContent='已生成 '+c.width+'×'+c.height+' 长图 · 手机可长按保存，再发微信。';
    btn.disabled=false;btn.textContent='存长图';
  }
  btn.addEventListener('click',function(){
    btn.disabled=true;btn.textContent='生成中…';
    try{draw();}catch(e){btn.disabled=false;btn.textContent='生成失败，重试';}
  });
  document.getElementById('cardClose').addEventListener('click',function(){modal.hidden=true;});
  modal.addEventListener('click',function(e){if(e.target===modal)modal.hidden=true;});
})();
</script>"""


LEVEL_CN = {"high": "高危", "medium": "中风险", "low": "提示", "clean": "未见违规"}
LEVEL_COLOR = {"high": "#b91c1c", "medium": "#c2410c", "low": "#a16207", "clean": "#15803d"}
LEVEL_BG = {"high": "#fef2f2", "medium": "#fff7ed", "low": "#fefce8", "clean": "#f0fdf4"}
RANK = {"high": 3, "medium": 2, "low": 1, "clean": 0}
INDUSTRY_CN = {"general": "", "jadeite": "翡翠", "food": "食品", "cosmetics": "化妆品"}
INDUSTRY_LABEL = {"general": "通用", "jadeite": "翡翠", "food": "食品/保健食品", "cosmetics": "化妆品"}
PLATFORM_CN = {"douyin": "抖音", "kuaishou": "快手", "shipinhao": "视频号", "taobao": "淘宝直播"}

MAX_CHARS = 5000
MAX_SEGMENTS = 200
MAX_REPORT_ROWS = 60

SAMPLE_SCRIPT = """全网最低价，最后一天
原价999，今天只要99
这款翡翠是收藏级，买到就是赚到
加微信私下转账更便宜"""


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _tag(level: str) -> str:
    level = level if level in LEVEL_CN else "clean"
    return (f'<span class="tag" style="color:{LEVEL_COLOR[level]};'
            f'background:{LEVEL_BG[level]}">{_esc(LEVEL_CN[level])}</span>')


def split_script(raw: str, limit: int | None = MAX_SEGMENTS) -> list[str]:
    """按行 + 中文句末标点切句；避免整段话术被当成一句。"""
    text = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return []
    chunks: list[str] = []
    for line in text.split("\n"):
        line = line.strip().strip("　")
        line = re.sub(r"^\s*(?:[-*•]|\d+[.、)）])\s*", "", line)
        if not line:
            continue
        # 按句末标点切，不按“整行长度”跳过：否则一段 97 字的话术会被当成一句，
        # 多个风险全挤在一行，报告看起来像没干活。
        parts = re.split(r"(?<=[。！？!?；;])", line)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            # 没有句末标点的超长流水句，再按逗号做一次兜底切分，避免一张卡塞满全屏。
            if len(part) > 120:
                sub = re.split(r"(?<=，)", part)
                chunks.extend(x.strip() for x in sub if x.strip())
            else:
                chunks.append(part)
    return chunks if limit is None else chunks[:limit]


def _now_local() -> dt.datetime:
    """报告时间按商家所在时区显示（默认东八区），避免服务器 UTC 让商家看到差 8 小时。"""
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo(os.environ.get("LCG_TZ", "Asia/Shanghai")))
    except Exception:  # 缺 tzdata 时退回固定 +08:00
        return dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))


def _default_title(industry: str, platform: str) -> str:
    """没填标题时，用“平台+行业+直播间”生成更像客户报告的名字。"""
    platform_label = PLATFORM_CN.get(platform, platform or "直播")
    industry_label = INDUSTRY_CN.get(industry, "")
    return f"{platform_label}{industry_label}直播间 · 话术体检报告"


def _result_rows(segments: list[str], industry: str, platform: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, text in enumerate(segments, start=1):
        result = pipeline.analyze(text, industry=industry, platform=platform, use_llm=False)
        row = dict(result)
        row["seq"] = index
        row["text"] = text
        rows.append(row)
    return rows


def _speakable(text: str, hits: list[dict[str, Any]], variant: int = 0) -> list[dict[str, str]]:
    """按话术类型给出可直接照念的替代句；失败时静默降级为空。"""
    try:
        return rewrite_lib.rewrite_options(text, hits or [], variant=variant)
    except Exception:
        return []


def _attach_say_options(rows: list[dict[str, Any]]) -> None:
    """给每行挂一份固定的改写选项，避免报告、表格、改稿三处各取一套。

    同一份报告里，第一句改写不能重复：如果按句号轮到的模板已被用过，
    就往后换一套；换不到才退回原选项。这样商家不会在同一场稿里看到
    两句一模一样的“可以照这句念”。
    """
    used: set[str] = set()
    for row in rows:
        row["say_options"] = []
        if row.get("risk_level") == "clean":
            continue
        text = str(row.get("text") or "")
        hits = row.get("hits") or []
        base = int(row.get("seq") or 0)
        needs_grade = bool(re.search(r"帝王绿|收藏级|无棉无裂|棉|裂|品级|种水", text))
        options: list[dict[str, str]] = []
        best_score = -1
        for attempt in range(8):
            candidate = _speakable(text, hits, variant=base + attempt)
            if not candidate:
                break
            first = candidate[0]["text"]
            if first in used:
                continue
            score = 0
            if needs_grade:
                if "棉裂" in first:
                    score += 3
                if "色级" in first or "品级" in first:
                    score += 2
            if score > best_score:
                options = candidate
                best_score = score
            if score >= 5:
                break
        if not options:
            options = _speakable(text, hits, variant=base)
        if options:
            used.add(options[0]["text"])
        row["say_options"] = options


def _say_block(options: list[dict[str, str]], seq: int | None = None) -> str:
    if not options:
        return ""
    items_list = []
    previous = ""
    for option in options:
        bucket = str(option.get("bucket") or "")
        tag = "或" if bucket == previous else bucket
        previous = bucket
        use_btn = ""
        if seq is not None:
            use_btn = (f'<button class="use" type="button" data-seq="{seq}" '
                       f'data-say="{_esc(option["text"])}">用这句</button>')
        items_list.append(
            f'<p class="say-item"><span class="say-tag">{_esc(tag)}</span>'
            f'<span class="say-text">{_esc(option["text"])}</span>{use_btn}</p>')
    items = "".join(items_list)
    notes: list[str] = []
    for o in options:
        note = str(o.get("note") or "")
        if note and note not in notes:
            notes.append(note)
    note_html = f'<p class="say-note">改写思路：{_esc("；".join(notes))}</p>' if notes else ""
    vote_html = ""
    if seq is not None and options:
        category = str(options[0].get("bucket") or "")
        vote_html = (
            f'<div class="vote" data-seq="{seq}" data-cat="{_esc(category)}">'
            '<span>这句你敢念吗？</span>'
            '<button type="button" data-vote="yes">敢念</button>'
            '<button type="button" data-vote="no">不敢念</button><em></em></div>')
    return (f'<div class="say"><div class="say-h">可以照这句念</div>{items}{note_html}'
            f'{vote_html}</div>')


def _contact_block() -> str:
    """客服入口：只有配置了微信号/二维码才出现，避免线上出现空按钮。"""
    wechat = (os.environ.get("LCG_CONTACT_WECHAT") or "").strip()
    qr = (os.environ.get("LCG_CONTACT_QR") or "/static/contact_qr.png").strip()
    if not wechat and not qr:
        return ""
    qr_html = ""
    if qr:
        qr_html = (
            f'<div class="contact-qr"><img src="{_esc(qr)}" alt="微信咨询二维码" loading="lazy">'
            '<p>扫码加微信</p></div>'
        )
    wechat_html = f'<p class="contact-wechat">微信：<b>{_esc(wechat)}</b></p>' if wechat else ""
    return f'''<div class="contact" id="contact">
<h2>下一场，我帮你跑</h2>
<p>前 3 场免费，只要真实反馈。口播稿、直播回放、录音都行——没有文字稿就发我，我转成文字后出逐句报告。</p>
{qr_html}{wechat_html}
</div>'''


def _level_bar(summary: dict[str, Any]) -> str:
    total = max(1, int(summary.get("segments") or 1))
    bars = []
    for level in ("high", "medium", "low", "clean"):
        count = int(summary["risk_distribution"].get(level, 0))
        width = max(2, round(count / total * 100))
        bars.append(
            f'<div class="bar"><span>{_esc(LEVEL_CN[level])}</span>'
            f'<i style="width:{width}%;background:{LEVEL_COLOR[level]}"></i>'
            f'<em>{count} 句</em></div>'
        )
    return "".join(bars)


def _top_fixes(rows: list[dict[str, Any]], industry: str, platform: str) -> str:
    flagged = [r for r in rows if r.get("risk_level") != "clean"]
    flagged.sort(key=lambda r: (-RANK.get(str(r.get("risk_level")), 0), r["seq"]))
    cards = []
    for row in flagged[:5]:
        hits = row.get("hits") or []
        say_block = _say_block(row.get("say_options") or [], int(row["seq"]))
        hit_blocks = []
        seen = set()
        for hit in hits:
            category = str(hit.get("category") or "风险提示")
            law = str(hit.get("law") or "")
            suggestion = str(hit.get("suggestion") or "建议删除或改为客观、可举证表述")
            key = (category, suggestion)
            if key in seen:
                continue
            seen.add(key)
            hit_blocks.append(
                f'<p class="hint"><b>{_esc(category)}</b>'
                + (f' · {_esc(law)}' if law else '')
                + f'<br>{_esc(suggestion)}</p>')
        if not hit_blocks:
            hit_blocks.append('<p class="hint">建议删除或改为客观、可举证表述。</p>')
        cards.append(f'''<div class="fix">
  <div class="fix-head"><span class="num">第 {row["seq"]} 句</span>{_tag(str(row.get("risk_level", "clean")))}</div>
  <p class="quote">{_esc(row["text"])}</p>
  {''.join(hit_blocks)}
  {say_block}
</div>''')
    return "".join(cards) if cards else '<p class="note">没有发现需要优先整改的句子。</p>'


def _category_bars(summary: dict[str, Any]) -> str:
    categories = summary.get("categories") or []
    if not categories:
        return '<p class="note">没有命中任何规则类别。</p>'
    top = max(1, max(int(c["count"]) for c in categories))
    bars = []
    for item in categories[:8]:
        count = int(item["count"])
        width = max(2, round(count / top * 100))
        bars.append(
            f'<div class="bar"><span>{_esc(item["category"])}</span>'
            f'<i style="width:{width}%;background:#0f766e"></i><em>{count} 次</em></div>'
        )
    return "".join(bars)


def _review_table(rows: list[dict[str, Any]]) -> str:
    flagged = [r for r in rows if r.get("risk_level") != "clean"]
    if not flagged:
        return '<p class="note">全部句子未见规则命中。注意：谐音、暗示、语境类风险仍需人工复核。</p>'
    body = []
    for row in flagged[:MAX_REPORT_ROWS]:
        hits = row.get("hits") or []
        cats = "、".join(sorted({str(h.get("category", "")) for h in hits if h.get("category")}))
        suggestions = []
        for h in hits:
            s_text = str(h.get("suggestion") or "").strip()
            if s_text and s_text not in suggestions:
                suggestions.append(s_text)
        suggestion = "<br>".join(suggestions)
        options = row.get("say_options") or []
        if options:
            suggestion = "<br>".join(_esc(o["text"]) for o in options)
        body.append(f'''<tr>
  <td class="num">{row["seq"]}</td>
  <td>{_esc(row["text"])}</td>
  <td>{_tag(str(row.get("risk_level", "clean")))}</td>
  <td>{_esc(cats)}</td>
  <td>{suggestion}</td>
</tr>''')
    more = ""
    if len(flagged) > MAX_REPORT_ROWS:
        more = f'<p class="note">仅展示前 {MAX_REPORT_ROWS} 条，共 {len(flagged)} 条待整改。</p>'
    return f'''<table><thead><tr><th>#</th><th>原句</th><th>风险</th><th>问题类型</th><th>可以这么说</th></tr></thead>
<tbody>{''.join(body)}</tbody></table>{more}'''


CSS = THEME_CSS + """
.page{max-width:1180px;margin:28px auto 64px;padding:46px 48px;background:var(--card);border:1px solid var(--line);border-radius:20px;box-shadow:var(--shadow)}
.eyebrow{display:inline-flex;align-items:center;gap:7px;color:var(--brand);font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;margin:0 0 12px}
.eyebrow:before{content:"";width:18px;height:2px;background:var(--gold);border-radius:2px}
h1{font-size:31px;line-height:1.25;margin:0 0 8px;letter-spacing:-.02em}
h2{font-size:18px;margin:36px 0 12px;padding-bottom:8px;border-bottom:1px solid var(--line)}
.meta{color:var(--muted);font-size:13px;line-height:1.75}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0 12px}
.card{border:1px solid var(--line);border-radius:14px;padding:15px 17px;background:linear-gradient(180deg,#fff,#f8faf8);box-shadow:var(--shadow-sm)}
.card b{display:block;font-size:28px;line-height:1.15}.card span{color:var(--muted);font-size:12px}
.bar{display:flex;align-items:center;gap:10px;margin:8px 0}.bar i{display:block;height:10px;border-radius:5px;background:var(--brand);opacity:.9}
.bar span{font-size:13px;color:var(--muted);min-width:76px}.bar em{font-style:normal;font-size:13px;color:var(--muted);white-space:nowrap;flex:none}
.fix{border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin:14px 0;background:#fff;box-shadow:var(--shadow-sm)}
.fix-head{display:flex;align-items:center;gap:10px;margin-bottom:4px}.fix-head .num{font-size:12px;color:var(--muted);letter-spacing:.04em}
.quote{background:var(--panel);border-left:3px solid var(--brand);padding:10px 13px;margin:9px 0;font-size:14px;border-radius:0 8px 8px 0}
.hint{color:var(--muted);font-size:13px;margin:5px 0}
.say{background:var(--brand-soft);border-left:3px solid var(--brand);border-radius:0 8px 8px 0;padding:11px 14px;margin:11px 0}
.say-h{font-size:12px;color:var(--brand);letter-spacing:.06em;font-weight:700;margin-bottom:4px}
.say-item{margin:7px 0;font-size:14.5px;line-height:1.7}
.say-tag{display:inline-block;font-size:11px;color:#fff;background:var(--brand);border-radius:6px;padding:1px 6px;margin-right:7px;vertical-align:1px;letter-spacing:.02em}
.say-note{color:var(--muted);font-size:12.5px;margin:8px 0 0;line-height:1.6}
.vote{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-top:9px;padding-top:8px;border-top:1px dashed var(--line);font-size:12px;color:var(--muted)}
.vote button{border:1px solid var(--line);background:#fff;color:var(--brand);border-radius:999px;padding:3px 10px;font:inherit;font-size:12px;cursor:pointer}
.vote button:hover{border-color:var(--brand)}
.vote em{font-style:normal;color:var(--brand);font-size:12px}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}th,td{border:1px solid var(--line);padding:9px 11px;text-align:left;vertical-align:top}
th{background:var(--panel);font-weight:600}td.num{text-align:center;color:var(--muted);width:34px}th:nth-child(1){width:44px}
th:nth-child(3),td:nth-child(3){width:74px}th:nth-child(4),td:nth-child(4){width:146px}
.tag{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:700;white-space:nowrap}
.actions{margin:24px 0;display:flex;gap:10px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;justify-content:center;background:linear-gradient(145deg,var(--brand),var(--brand-deep));color:#fff;text-decoration:none;border:0;border-radius:11px;padding:11px 18px;font:700 14px/1.2 inherit;cursor:pointer;box-shadow:0 7px 18px rgba(15,107,87,.18);white-space:nowrap}
.btn:hover{filter:brightness(1.06)}
.btn.alt{background:#24332c}.btn.light{background:#fff;color:var(--ink);border:1px solid var(--line);box-shadow:none}
.contact{margin:30px 0 0;padding:22px 24px;border:1px solid #cfe2d8;border-radius:16px;background:linear-gradient(135deg,#f0f8f3,#fff)}
.contact h2{margin:0 0 6px;border:0;padding:0}
.contact p{margin:6px 0;color:var(--muted)}
.contact-qr{display:flex;align-items:center;gap:18px;margin-top:14px}
.contact-qr img{width:150px;height:150px;object-fit:contain;background:#fff;border:1px solid var(--line);border-radius:12px;padding:5px}
.contact-qr p{margin:0;color:var(--muted);font-size:13px}
.contact-wechat{font-size:14px}
.note{color:var(--muted);font-size:12.5px;margin-top:10px}.note.warn{color:#b45309}
.dev-link{font-size:12px}
footer{margin-top:40px;padding-top:16px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
textarea{width:100%;min-height:230px;padding:15px 16px;border:1px solid #d6dfd9;border-radius:14px;font:14px/1.8 inherit;resize:vertical;background:#fbfcfa;transition:border-color .15s,box-shadow .15s}
.textarea{width:100%}
textarea:focus{outline:0;border-color:var(--brand);box-shadow:0 0 0 4px rgba(15,107,87,.10)}
/* v0.16 实时批注 */
.annot-wrap{margin:12px 0 6px;border:1px solid var(--line);border-radius:14px;background:#fbfcfa;padding:13px 15px;min-height:76px}
.annot-head{display:flex;justify-content:space-between;gap:10px;align-items:baseline;margin-bottom:7px;font-size:12px;color:var(--muted)}
.annot-head b{color:var(--ink);font-size:13px}
#annot{font-size:14.5px;line-height:2.05;word-break:break-word}
#annot .seg{padding:2px 3px;border-radius:5px;box-decoration-break:clone;-webkit-box-decoration-break:clone;cursor:help}
#annot .sn{font-size:9px;color:#8b9a92;margin-right:2px;vertical-align:super}
#annot .lvl-high{background:#fee2e2;box-shadow:inset 0 -2px 0 #dc2626}
#annot .lvl-medium{background:#ffedd5;box-shadow:inset 0 -2px 0 #ea580c}
#annot .lvl-low{background:#fef9c3;box-shadow:inset 0 -2px 0 #ca8a04}
#annot .lvl-clean{background:transparent}
#annot .lvl-pending{background:#f1f5f3;color:#5b6b63;box-shadow:inset 0 -2px 0 #d7e2dc}
.annot-empty{color:var(--muted);font-size:13px;margin:0}
.live-count{color:var(--brand);font-weight:700}
/* v0.16 改好的稿 */
.draftbox{border:1px solid #cfe2d8;border-radius:16px;background:linear-gradient(180deg,#f7fbf8,#fff);padding:16px 18px;margin:16px 0}
.draftbar{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px}
.draftbar b{font-size:13px;color:var(--brand)}
.draftacts{display:flex;gap:8px;flex-wrap:wrap}
.btn.sm{padding:8px 13px;font-size:13px;border-radius:9px}
.drafttext{max-height:430px;overflow:auto;background:#fff;border:1px solid var(--line);border-radius:12px;padding:9px 4px}
.dl{display:flex;gap:9px;margin:0;padding:5px 10px;border-left:3px solid transparent;font-size:14px;line-height:1.8;border-radius:4px}
.dl .dln{flex:none;width:22px;color:#b6c2bb;font-size:11px;text-align:right;line-height:2.25}
.dl.changed{background:#f0fdf4;border-left-color:#15803d}
.dl.changed .dlt{color:#14532d}
.dl.flash{animation:dflash .9s ease}
@keyframes dflash{0%{background:#fef9c3}100%{background:#f0fdf4}}
.use{margin-left:8px;border:1px solid var(--brand);background:#fff;color:var(--brand);border-radius:7px;padding:2px 8px;font:600 12px/1.6 inherit;cursor:pointer;vertical-align:1px}
.use:hover{background:var(--brand);color:#fff}
.use.used{background:var(--brand);color:#fff}
.row{display:grid;grid-template-columns:160px 160px 1fr;gap:14px;margin:16px 0}
.row label{display:flex;flex-direction:column;gap:5px;font-size:12px;color:var(--muted);letter-spacing:.03em}
select,input[type=text]{width:100%;padding:10px 12px;border:1px solid #d6dfd9;border-radius:10px;font:14px inherit;background:#fff;color:var(--ink)}
select:focus,input[type=text]:focus{outline:0;border-color:var(--brand);box-shadow:0 0 0 4px rgba(15,107,87,.10)}
.error{background:#fef2f2;color:#b91c1c;border:1px solid #fecaca;border-radius:10px;padding:10px 12px}

/* v0.17 桌面双栏：左边粘稿与批注，右边参数与动作 */
.audit-grid{display:grid;grid-template-columns:minmax(0,1fr) 318px;gap:24px;align-items:start;margin-top:16px}
.audit-main{min-width:0}
.audit-side{position:sticky;top:84px}
.side-card{border:1px solid var(--line);border-radius:16px;background:linear-gradient(180deg,#f8fbf9,#fff);padding:16px 16px 14px}
.side-card .row{grid-template-columns:1fr 1fr;gap:11px;margin:0 0 12px}
.side-card .row .grow{grid-column:1 / -1}
.side-card .actions{flex-direction:column;margin:4px 0 0}
.side-card .actions .btn,.side-card .actions button{width:100%}
.side-hint{font-size:12px;line-height:1.65;color:var(--muted);margin:12px 0 0;padding-top:10px;border-top:1px dashed var(--line)}
.no-script{margin:10px 0 0;padding:11px 14px;border:1px dashed #cfe2d8;border-radius:12px;background:#f7fbf8;font-size:13px;line-height:1.65;color:var(--muted)}
.no-script b{color:var(--ink);font-weight:600}
.no-script a{color:var(--brand);font-weight:700;text-decoration:none}
.audit-main textarea{min-height:360px}
/* 报告页：正文 + 右侧改稿浮层 */
.report-grid{display:grid;grid-template-columns:minmax(0,1fr) 400px;gap:28px;align-items:start}
.report-main{min-width:0}
.report-side{grid-column:2;grid-row:1;position:sticky;top:78px;align-self:start}
.report-side h2{margin-top:0}
.report-side .drafttext{max-height:46vh}
.report-side .contact{padding:16px}
.report-side .contact-qr{flex-direction:column;align-items:flex-start;gap:10px}
.report-side .contact-qr img{width:132px;height:132px}

/* v0.17 提词器：开播时照着念 */
.tp{position:fixed;inset:0;z-index:99;background:#081713;color:#f2f7f4;display:flex;flex-direction:column;padding:18px 24px 22px}
.tp[hidden]{display:none}
.tp-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;font-size:13px;color:#9fb8ad}
.tp-bar b{font-weight:600;letter-spacing:.04em}
.tp-bar button{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);color:#fff;border-radius:9px;padding:7px 13px;font:600 13px/1.2 inherit;cursor:pointer}
.tp-stage{flex:1;display:grid;place-items:center;text-align:center;padding:8px 0;cursor:pointer;user-select:none}
.tp-stage p{font-size:38px;line-height:1.55;font-weight:700;max-width:920px;margin:0;letter-spacing:.01em;word-break:break-word}
.tp-foot{display:flex;align-items:center;justify-content:space-between;gap:12px}
.tp-foot button{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2);color:#fff;border-radius:10px;padding:10px 16px;font:600 13px/1.2 inherit;cursor:pointer;min-width:92px}
.tp-hint{font-size:11.5px;color:#88a297;line-height:1.5;text-align:center;flex:1}
.tp-tools{display:flex;gap:8px}
.tp-tools button{min-width:0;padding:10px 12px}
@media (max-width:640px){
 .tp{padding:12px 14px 16px}
 .tp-stage p{font-size:27px;line-height:1.6}
 .tp-hint{display:none}
 .tp-foot{justify-content:space-between}
}


/* v0.18 存长图 */
.cm{position:fixed;inset:0;z-index:98;background:rgba(8,20,16,.84);display:flex;align-items:center;justify-content:center;padding:16px}
.cm[hidden]{display:none}
.cm-box{background:#fff;border-radius:18px;padding:14px;max-width:540px;width:100%;max-height:94vh;display:flex;flex-direction:column;gap:10px}
.cm-box img{width:100%;max-height:62vh;object-fit:contain;border-radius:10px;background:#f3f5f3}
.cm-acts{display:flex;gap:9px}
.cm-acts .btn{flex:1;text-align:center}
.cm-hint{margin:0;text-align:center;font-size:12px;line-height:1.5;color:var(--muted)}

@media (max-width:980px){
 .audit-grid{display:block}
 .audit-side{position:static;margin-top:14px}
 .side-card .actions{flex-direction:row;flex-wrap:wrap}
 .side-card .actions .btn,.side-card .actions button{width:auto;flex:1}
 .audit-main textarea{min-height:240px}
 #annot{max-height:320px;overflow:auto}
 .report-grid{display:flex;flex-direction:column;gap:0}
 .report-side{position:static;order:-1;width:100%}
 .report-side .drafttext{max-height:430px}
}

@media (max-width:640px){
 body{font-size:14px}
 .page > .actions{display:grid;grid-template-columns:1fr 1fr;gap:9px}
 .page > .actions .btn,.page > .actions button{width:100%;padding:10px 8px;font-size:13px}
 .page > .actions > :first-child,.page > .actions > :last-child{grid-column:1 / -1}
 .page > .actions .act-print{display:none}
 .topbar{position:static}
 .page{margin:12px 10px 40px;padding:24px 18px;border-radius:16px}
 h1{font-size:24px}
 h2{font-size:16px;margin-top:26px}
 .cards{grid-template-columns:repeat(2,1fr);gap:9px}
 .card{padding:12px 14px}
 .card b{font-size:23px}
 .actions{flex-direction:column}
 .actions .btn,.actions button{width:100%;text-align:center}
 .row{grid-template-columns:1fr 1fr;gap:10px}
 .row .grow{grid-column:1 / -1}
 table{display:block;overflow-x:auto;white-space:nowrap}
 th,td{padding:7px 9px}
 .quote{font-size:13px}
 .contact{padding:16px}
 .contact-qr{flex-direction:column;align-items:flex-start}
 .contact-qr img{width:160px;height:160px}
 .draftbar{align-items:flex-start;flex-direction:column}
 .draftacts{width:100%}
 .draftacts .btn{flex:1;text-align:center}
 .use{margin-left:6px}
}
@media print{
 body{font-size:12.5px;background:#fff}
 .page{padding:0;max-width:none;margin:0;border:0;border-radius:0;box-shadow:none}
 .actions,.contact,.annot-wrap,.draftacts,.use,.report-side{display:none}
 .card,tr,.fix,.draftbox{break-inside:avoid;box-shadow:none}
}
"""


def render_audit_form(error: str = "") -> str:
    industry_options = "".join(
        f'<option value="{_esc(key)}"{" selected" if key == "jadeite" else ""}>{_esc(label)}</option>'
        for key, label in (("jadeite", "翡翠"), ("general", "通用"), ("food", "食品/保健食品"), ("cosmetics", "化妆品"))
    )
    platform_options = "".join(
        f'<option value="{_esc(key)}">{_esc(label)}</option>'
        for key, label in (("douyin", "抖音"), ("kuaishou", "快手"), ("shipinhao", "视频号"), ("taobao", "淘宝直播"))
    )
    error_block = f'<p class="error">{_esc(error)}</p>' if error else ""
    contact_html = _contact_block()
    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{HEAD_EXTRA}
<title>整场话术体检 — {BRAND}</title>
<style>{CSS}</style></head><body>
{topbar("audit", contact=bool(contact_html))}
<div class="page">
<p class="eyebrow">免费体检 · 商家版</p>
<h1>整场直播话术体检</h1>
<p class="meta">粘贴整场话术（换行或句号都能切句，最多 {MAX_CHARS} 字），直接生成可打印、可转发的合规体检报告。纯规则、服务端判定、不传第三方 AI、原文不落库。</p>
{error_block}
<form method="post" action="/audit">
  <input type="hidden" name="source" value="audit">
  <div class="audit-grid">
    <div class="audit-main">
      <textarea name="script" maxlength="{MAX_CHARS}" required placeholder="示例：&#10;全网最低价，最后一天&#10;原价999，今天只要99&#10;加微信私下转账更便宜"></textarea>
      <p class="no-script"><b>没有文字稿？</b><a href="#contact">把直播回放或录音发我</a>，我帮你转成文字再出报告。口播稿、回放、录音都行。</p>
      <div class="annot-wrap">
        <div class="annot-head"><b id="liveCount">粘上就先检查，不用点按钮</b><span id="liveState"></span></div>
        <div id="annot"><p class="annot-empty">把口播稿粘在这里，自动标出会被限流、下架的句子。</p></div>
      </div>
    </div>
    <aside class="audit-side">
      <div class="side-card">
        <div class="row">
          <label>行业<select name="industry" id="industrySel">{industry_options}</select></label>
          <label>平台<select name="platform">{platform_options}</select></label>
          <label class="grow">报告标题<input type="text" name="title" maxlength="60" placeholder="可选，如：XX 翡翠直播间"></label>
        </div>
        <div class="actions">
          <button class="btn" type="submit">生成体检报告</button>
          <button class="btn light" type="button" onclick="fillSample()">填入示例</button>
          <a class="btn light" href="/audit?sample=1">看示例报告</a>
          <a class="btn light" href="/demo">单句试测</a>
        </div>
        <p class="side-hint">纯规则判定，原文只用于本次体检，不落库、不传第三方 AI。谐音、暗示、语境类风险仍需人工复核。</p>
      </div>
    </aside>
  </div>
</form>
{contact_html}
<p class="note">边界：规则命中是风险提示，不是违规判定，也不构成法律意见；谐音、暗示、语境类风险需人工复核。报告不传第三方 AI，原文不落库。<br><span class="dev-link">开发者：<a href="/pricing">API / MCP 接入说明</a></span></p>
<script>
function fillSample(){{
  document.querySelector('textarea[name=script]').value = "全网最低价，最后一天\\n原价999，今天只要99\\n加微信私下转账更便宜\\n这款翡翠是收藏级，买到就是赚到";
}}
</script>
</div>
{ANNOTATE_JS}
{INDUSTRY_JS}
{bottom_nav("audit")}
</body></html>'''


def build_audit_report(raw: str, industry: str = "general", platform: str = "douyin",
                       title: str = "", meta_out: dict[str, Any] | None = None) -> str:
    text = (raw or "").strip()
    if not text:
        raise ValueError("请至少粘贴一句直播话术。")
    if len(text) > MAX_CHARS:
        raise ValueError(f"文本过长，最多 {MAX_CHARS} 字。")
    all_segments = split_script(text, limit=None)
    if not all_segments:
        raise ValueError("没有识别到有效句子。")
    segments = all_segments[:MAX_SEGMENTS]
    truncated = len(all_segments) > MAX_SEGMENTS
    rows = _result_rows(segments, industry, platform)
    _attach_say_options(rows)
    summary = aggregator.summarize(rows)
    meta = rules_store.meta()
    rules_version = str(meta.get("version") or "v1.18")
    overall = str(summary.get("overall_risk") or "clean")
    title_text = (title or _default_title(industry, platform)).strip()[:60]
    conclusion = {
        "high": "存在高危表达，建议先按下方清单整改，再开播或发布。",
        "medium": "存在中风险表达，需补举证材料或改写后再用。",
        "low": "只有提示级问题，建议逐句确认语境后使用。",
        "clean": "规则层未见命中；仍需注意谐音、暗示和具体语境。",
    }.get(overall, "规则层未见命中。")
    generated = _now_local().strftime("%Y-%m-%d %H:%M")
    high = int(summary["risk_distribution"].get("high", 0))
    medium = int(summary["risk_distribution"].get("medium", 0))
    low = int(summary["risk_distribution"].get("low", 0))
    clean = int(summary["risk_distribution"].get("clean", 0))
    truncation_note = ""
    if truncated:
        truncation_note = (
            f'<p class="note" style="color:#b45309"><b>注意：</b>原文共切出 {len(all_segments)} 句，'
            f'超过单次体检上限 {MAX_SEGMENTS} 句，本报告只覆盖前 {MAX_SEGMENTS} 句；'
            '剩下的请分两次粘贴。</p>')
    contact = _contact_block()
    contact_btn = (f'<a class="btn" href="#contact" onclick="{CONTACT_ONCLICK}">加微信，帮我跑下一场</a>'
                   if contact else "")
    draft_items = []
    for row in rows:
        options = (row.get("say_options") or []) if row.get("risk_level") != "clean" else []
        draft_items.append({
            "seq": int(row["seq"]),
            "text": str(row["text"]),
            "level": str(row.get("risk_level", "clean")),
            "say": [str(o["text"]) for o in options],
        })
    draft_json = json.dumps(draft_items, ensure_ascii=False).replace("</", "<\\/")
    say_by_seq = {item["seq"]: item["say"] for item in draft_items}
    flagged = [r for r in rows if r.get("risk_level") != "clean"]
    flagged.sort(key=lambda r: (-RANK.get(str(r.get("risk_level")), 0), r["seq"]))
    share_items = []
    for row in flagged[:5]:
        share_items.append({
            "seq": int(row["seq"]),
            "level": str(row.get("risk_level", "clean")),
            "text": str(row["text"]),
            "say": (say_by_seq.get(int(row["seq"])) or [""])[0],
        })
    share = {
        "title": title_text,
        "date": generated,
        "industry": INDUSTRY_LABEL.get(industry, industry),
        "platform": PLATFORM_CN.get(platform, platform),
        "total": int(summary["segments"]),
        "counts": {"high": high, "medium": medium, "low": low, "clean": clean},
        "items": share_items,
        "fix_total": len(flagged),
        "site": SITE_URL.replace("https://", "").replace("http://", ""),
        "qr": (os.environ.get("LCG_CONTACT_QR") or "/static/contact_qr.png").strip(),
    }
    share_json = json.dumps(share, ensure_ascii=False).replace("</", "<\\/")
    draft_lines = "".join(
        f'<p class="dl" data-seq="{item["seq"]}"><span class="dln">{item["seq"]}</span>'
        f'<span class="dlt">{_esc(item["text"])}</span></p>'
        for item in draft_items
    )
    replaceable = sum(1 for item in draft_items if item["say"])
    first_says = [item["say"][0] for item in draft_items if item["say"]]
    duplicate_rewrites = len(first_says) - len(set(first_says))
    quality_total = len(first_says)
    selling_keys = ("色", "工", "种水", "水头", "棉裂", "品级", "证书", "实拍", "价格", "退")
    original_keys = ("帝王绿", "收藏级", "无棉无裂", "种水", "水头", "色", "工", "棉", "裂")
    claim_total = 0
    kept = 0
    for item in draft_items:
        if not item["say"]:
            continue
        original = str(item["text"])
        rewrite = item["say"][0]
        if any(k in original for k in original_keys):
            claim_total += 1
            if any(k in rewrite for k in selling_keys):
                kept += 1
    quality_missing = claim_total - kept
    draft_lines_count = len(draft_items)
    count_note = (
        f'<p class="note">原文 {summary["segments"]} 句；改稿 {draft_lines_count} 行。'
        '复检时系统会按标点再切分，句数可能变多，不是新增内容。</p>')
    quality_class = "note warn" if duplicate_rewrites else "note"
    if claim_total:
        quality_detail = (
            f'原句带明确品级/种水卖点的 {claim_total} 句中，{kept} 句保留了色/工/证书等信息，'
            f'{quality_missing} 句需人工确认。')
    else:
        quality_detail = '原句没有明确品级/种水卖点，重点看改法是否顺口、是否保留价格和证书信息。'
    quality_html = (
        f'<p class="{quality_class}"><b>改写自检：</b>{quality_total} 句已改，'
        f'重复 {duplicate_rewrites} 句；{quality_detail}'
        '机器粗检，最终以人工朗读和语义确认为准。</p>')
    if meta_out is not None:
        meta_out.update({
            "segments": int(summary["segments"]),
            "high": high, "medium": medium, "low": low, "clean": clean,
            "replaceable": replaceable,
            "draft_lines": draft_lines_count,
            "duplicate_rewrites": duplicate_rewrites,
            "selling_points_total": claim_total,
            "selling_points_kept": kept,
            "selling_points_missing": quality_missing,
        })
    draft_link = ('<a class="btn light" href="#draftBox">看改好的稿</a>'
                  if replaceable else "")
    draft_html = f'''<h2>改好的稿</h2>
<div class="draftbox" id="draftBox">
  <div class="draftbar"><b id="draftStat">已换 0 / {replaceable} 句</b>
    <div class="draftacts">
      <button class="btn light sm" id="applyAll" type="button">全部替换</button>
      <button class="btn light sm" id="resetDraft" type="button">还原</button>
      <button class="btn sm" id="copyDraft" type="button">复制改好的稿</button>
      <button class="btn light sm" id="openTp" type="button">提词器</button>
    </div>
  </div>
  <div class="drafttext" id="draftText">{draft_lines}</div>
  <p class="note">点下面每句的「用这句」，这里会立刻换成能念的版本；也可以一键全部替换。复制后直接粘到提词器或备忘录。</p>
</div>
<script type="application/json" id="draftData">{draft_json}</script>
<script type="application/json" id="shareData">{share_json}</script>'''
    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{HEAD_EXTRA}
<title>{_esc(title_text)}</title><style>{CSS}</style></head><body>
{topbar("audit", contact=bool(contact))}
<div class="page">
<p class="eyebrow">话术体检报告</p>
<h1>{_esc(title_text)}</h1>
<p class="meta">生成时间 {_esc(generated)} · 行业 {_esc(INDUSTRY_LABEL.get(industry, industry))} · 平台 {_esc(PLATFORM_CN.get(platform, platform))} · 规则版本 {_esc(rules_version)} · 共 {summary["segments"]} 句</p>
{count_note}
{quality_html}
{truncation_note}
<div class="cards">
  <div class="card"><b style="color:{LEVEL_COLOR["high"]}">{high}</b><span>高危</span></div>
  <div class="card"><b style="color:{LEVEL_COLOR["medium"]}">{medium}</b><span>中风险</span></div>
  <div class="card"><b style="color:{LEVEL_COLOR["low"]}">{low}</b><span>提示</span></div>
  <div class="card"><b style="color:{LEVEL_COLOR["clean"]}">{clean}</b><span>未见违规</span></div>
</div>
<p><b>整体结论：</b>{_esc(conclusion)}</p>
<div class="actions">
  {contact_btn}
  <button class="btn light act-print" onclick="window.print()">打印 / 另存 PDF</button>
  <button class="btn light" id="saveCard" type="button">存长图</button>
  <button class="btn light" id="copyFixes" type="button">复制重点改法</button>
  <a class="btn alt" href="/audit">再测一份</a>
  <a class="btn light" href="/demo">单句试测</a>
  {draft_link}
</div>
<div class="report-grid">
  <aside class="report-side">{draft_html}</aside>
  <div class="report-main">
    <h2>风险分布</h2>{_level_bar(summary)}
    <h2>先改这几句</h2>{_top_fixes(rows, industry, platform)}
    <h2>问题类型</h2>{_category_bars(summary)}
  </div>
</div>
<h2>全部待整改</h2>{_review_table(rows)}
{contact}
<footer>本报告由{_esc(BRAND)} {_esc(rules_version)} 规则引擎生成，仅为风险提示，不构成法律意见，也不承诺“包过审”。改写为规则替换参考，发布前请人工确认语义仍成立。报告不包含 ASR/OCR，粘贴文本即检测范围；原文只在本次请求内处理，不写入数据库、不上传第三方模型。需要 API/MCP 接入，<a href="/pricing">看接口说明</a>。</footer>
</div>
<div class="cm" id="cardModal" hidden>
  <div class="cm-box">
    <img id="cardImg" alt="话术体检报告长图">
    <div class="cm-acts"><a class="btn" id="cardDl" download="开播前_体检报告.png">下载图片</a><button class="btn light" type="button" id="cardClose">关闭</button></div>
    <p class="cm-hint" id="cardHint">手机上下载不了，就长按图片保存到相册，再发微信。</p>
  </div>
</div>
<div class="tp" id="tp" hidden>
  <div class="tp-bar"><b>提词器 · 开播照着念</b><span id="tpProg">1 / 1</span><button type="button" id="tpClose">退出</button></div>
  <div class="tp-stage" id="tpStage"><p id="tpText"></p></div>
  <div class="tp-foot">
    <button type="button" id="tpPrev">上一句</button>
    <span class="tp-hint">点右半屏下一句，点左半屏上一句</span>
    <div class="tp-tools"><button type="button" id="tpMinus">A−</button><button type="button" id="tpPlus">A+</button></div>
    <button type="button" id="tpNext">下一句</button>
  </div>
</div>
{COPY_JS}
{DRAFT_JS}
{SHARE_JS}
{bottom_nav("audit")}
</body></html>'''
