(function(){
  var s=document.currentScript,base=new URL('../',s?s.src:location.href).href;
  var box=document.getElementById('acm-nav');if(!box)return;
  var cur=box.getAttribute('data-current')||'';
  var R=[
   {r:'Визионер',d:'видит образ будущего и зажигает им людей',c:'#E8833A',img:'assets/img/nav-visionary.webp',pos:'50% 50%',mp:'38% 50%',
    a:[{id:'test-visionary',t:'Пройти тест',u:'quizzes/visionary/'},{id:'page-visionary',t:'Читать описание',u:'visionary/'}]},
   {r:'Руководитель',d:'строит среду, где команда работает сама',c:'#3D7FB8',img:'assets/img/nav-manager3.webp',pos:'50% 50%',mp:'50% 50%',
    a:[{id:'test-manager',t:'Пройти тест',u:'quizzes/manager/'},{id:'page-manager',t:'Читать описание',u:'manager/'}]},
   {r:'Заботник',d:'бережёт людей и отношения в команде',c:'#6FA36B',img:'assets/img/nav-carer.webp',pos:'50% 50%',mp:'52% 50%',
    a:[{id:'test-carer',t:'Пройти тест',u:'quizzes/carer/'},{id:'page-carer',t:'Читать описание',u:'carer/'}]}];
  var css='#acm-nav{container-type:inline-size;margin:44px 0 8px;font-family:Manrope,system-ui,sans-serif;text-align:left}'+
  '#acm-nav .an-h{font:700 clamp(30px,3.2vw,38px)/1.2 Caveat,cursive;margin:0 0 18px;text-align:center;color:var(--ink,#1B2440)}'+
  '#acm-nav .an-row{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}'+
  '#acm-nav .an-col{display:flex;flex-direction:column;border-radius:18px;overflow:hidden;background:var(--paper,#fff);border:1.5px solid var(--line,#E6DCCB);color:var(--ink,#1B2440)}'+
  '#acm-nav .an-col.mine{border-color:var(--ink,#1B2440);box-shadow:0 0 0 1.5px var(--ink,#1B2440)}'+
  '#acm-nav .an-col.soon{background:color-mix(in srgb,var(--paper,#fff) 70%,var(--bg,#F3EEE4))}#acm-nav .an-col.soon .an-img{filter:saturate(.55);opacity:.75}'+
  '#acm-nav .an-img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:#F6EFE3;mix-blend-mode:multiply}#acm-nav .an-pic{background:#F6EFE3;border-bottom:1px solid #EFE6D6}'+
  '#acm-nav .an-top{padding:12px 14px 4px}'+
  '#acm-nav .an-r{font:700 30px/1.05 Caveat,cursive}'+
  '#acm-nav .an-d{font-size:14px;line-height:1.35;color:var(--soft,#5B5346);margin-top:4px}'+
  '#acm-nav .an-acts{display:flex;flex-direction:column;gap:8px;padding:10px 14px 14px;margin-top:auto}'+
  '#acm-nav .an-a{white-space:nowrap;display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:44px;padding:0 14px;border-radius:12px;font-size:15px;font-weight:700;text-decoration:none;color:var(--ink,#1B2440);background:color-mix(in srgb,var(--ink,#1B2440) 7%,var(--paper,#fff));transition:background .15s}'+
  '#acm-nav a.an-a:hover{background:color-mix(in srgb,var(--ink,#1B2440) 13%,var(--paper,#fff))}#acm-nav a.an-a:focus-visible{outline:3px solid var(--ink,#1B2440);outline-offset:2px}'+
  '#acm-nav a.an-a::after{content:"→";font-weight:800}'+
  '#acm-nav .an-a.cur{background:var(--ink,#1B2440);color:var(--paper,#fff)}#acm-nav .an-a.cur::after{content:"Вы здесь";font-size:12px;font-weight:700;opacity:.85}'+
  '#acm-nav .an-a.soon{background:transparent;border:1.5px dashed var(--line,#D9CCB6);color:var(--soft,#8A7F70);opacity:.85;font-weight:600}#acm-nav .an-a.soon::after{content:"скоро";font-size:12px}'+
  '#acm-nav a.an-wide{display:grid;grid-template-columns:minmax(0,52%) minmax(0,1fr);height:auto;border-radius:18px;overflow:hidden;background:color-mix(in srgb,var(--warm,#B85A22) 7%,var(--paper,#fff));border:1.5px solid var(--line,#E6DCCB);color:var(--ink,#1B2440);text-decoration:none;margin-bottom:14px;transition:border-color .15s}'+
  '#acm-nav a.an-wide:hover{border-color:var(--ink,#1B2440)}#acm-nav a.an-wide:hover .an-wl{background:color-mix(in srgb,var(--ink,#1B2440) 13%,var(--paper,#fff))}#acm-nav a.an-wide:focus-visible{outline:3px solid var(--ink,#1B2440);outline-offset:2px}'+
  '#acm-nav .an-wpic{position:relative;aspect-ratio:16/9;background:#F6EFE3;border-right:1px solid #EFE6D6;min-height:0}#acm-nav .an-wimg{position:absolute;inset:0;display:block;width:100%;height:100%;object-fit:cover;object-position:50% 50%}'+
  '#acm-nav .an-wt{display:flex;flex-direction:column;justify-content:center;gap:2px;padding:12px 18px}'+
  '#acm-nav .an-wr{text-wrap:balance;font:700 clamp(24px,2.4vw,28px)/1.05 Caveat,cursive;color:var(--ink,#1B2440)}#acm-nav .an-wd{font-size:14px;line-height:1.4;color:var(--soft,#5B5346)}'+
  '#acm-nav .an-wl{align-self:flex-start;margin-top:6px;display:inline-flex;align-items:center;gap:10px;min-height:34px;padding:0 14px;border-radius:12px;font-size:15px;font-weight:700;color:var(--ink,#1B2440);background:color-mix(in srgb,var(--ink,#1B2440) 7%,var(--paper,#fff));transition:background .15s}#acm-nav .an-wl::after{content:"→";font-weight:800}'+
  '@container (max-width:560px){#acm-nav a.an-wide{grid-template-columns:minmax(0,1fr)}#acm-nav .an-wpic{border-right:0;border-bottom:1px solid #EFE6D6}#acm-nav .an-wt{padding:12px 16px 16px}#acm-nav .an-wr{font-size:26px}#acm-nav .an-wd{font-size:13px}#acm-nav .an-wl{min-height:38px;font-size:14px}}'+
  '@container (max-width:760px){#acm-nav .an-row{gap:10px}#acm-nav .an-top{padding:10px 10px 2px}#acm-nav .an-r{font-size:25px}#acm-nav .an-d{font-size:12.5px}'+
  '#acm-nav .an-acts{padding:8px 10px 10px;gap:6px}#acm-nav .an-a{min-height:50px;padding:6px 10px;font-size:13.5px;flex-direction:column;align-items:flex-start;justify-content:center;gap:1px;white-space:normal}'+
  '#acm-nav a.an-a{flex-direction:row;align-items:center;justify-content:space-between}#acm-nav .an-a.cur::after,#acm-nav .an-a.soon::after{font-size:11px}}'+
  '@container (max-width:480px){#acm-nav .an-row{grid-template-columns:minmax(0,1fr);gap:12px}'+
  '#acm-nav .an-col{display:grid;grid-template-columns:clamp(110px,32%,160px) minmax(0,1fr);grid-template-rows:auto 1fr}'+
  '#acm-nav .an-pic{grid-row:1/3;border-bottom:0;border-right:1px solid #EFE6D6}#acm-nav .an-img{height:100%;aspect-ratio:auto;object-position:var(--mp)!important}'+
  '#acm-nav .an-top{padding:10px 12px 0}#acm-nav .an-r{font-size:26px}#acm-nav .an-d{font-size:13px}'+
  '#acm-nav .an-acts{padding:8px 12px 12px}#acm-nav .an-a{flex-direction:row;align-items:center;justify-content:space-between;min-height:40px;font-size:14px;padding:0 12px;white-space:nowrap}}';
  var st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  var h='<h2 class="an-h">'+(box.getAttribute('data-title')||'Три роли лидера')+'</h2>';
  if(cur!=='page-roles')h+='<a class="an-wide" href="'+base+'roles/" data-nav="page-roles"><div class="an-wpic"><img loading="lazy" class="an-wimg" src="'+base+'assets/img/nav-roles.webp?v=8" alt=""></div>'+
     '<div class="an-wt"><div class="an-wr">Зачем команде все три роли</div><div class="an-wd">Что бывает, когда одной роли не хватает, и как найти свою</div><span class="an-wl">Читать обзор</span></div></a>';
  h+='<div class="an-row">';
  R.forEach(function(x){
    var mine=x.a.some(function(a){return a.id===cur}),live=x.a.some(function(a){return a.u});
    h+='<div class="an-col'+(mine?' mine':'')+(live?'':' soon')+'"><div class="an-pic"><img loading="lazy" class="an-img" src="'+base+x.img+'" alt="" style="object-position:'+x.pos+';--mp:'+x.mp+'"></div>'+
       '<div class="an-top"><div class="an-r" style="color:'+x.c+'">'+x.r+'</div><div class="an-d">'+x.d+'</div></div><div class="an-acts">';
    x.a.forEach(function(a){
      if(a.id===cur)h+='<span class="an-a cur" aria-current="page">'+a.t+'</span>';
      else if(!a.u)h+='<span class="an-a soon" aria-disabled="true">'+a.t+'</span>';
      else h+='<a class="an-a" href="'+base+a.u+'" data-nav="'+a.id+'">'+a.t+'</a>';
    });
    h+='</div></div>';
  });
  box.innerHTML=h+'</div>';
  box.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-nav]');if(!a)return;try{ym(114796118,'reachGoal','roles_nav_click',{from:cur,to:a.getAttribute('data-nav')})}catch(x){}});
})();
