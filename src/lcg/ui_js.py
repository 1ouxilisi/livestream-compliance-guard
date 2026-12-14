# -*- coding: utf-8 -*-
"""lcg.ui_js —— 页面里复用的小段前端脚本（无框架、无外链）。"""
from __future__ import annotations

# 记住上次选的行业：翡翠商家不用每次重新挑
INDUSTRY_JS = """<script>
(function(){
  var sel=document.querySelector('select[name=industry]')||document.getElementById('industry');
  if(!sel)return;
  try{var v=localStorage.getItem('lcg_industry');
    if(v){for(var i=0;i<sel.options.length;i++){if(sel.options[i].value===v){sel.value=v;break;}}}}
  catch(e){}
  sel.addEventListener('change',function(){try{localStorage.setItem('lcg_industry',sel.value);}catch(e){}});
})();
</script>"""
