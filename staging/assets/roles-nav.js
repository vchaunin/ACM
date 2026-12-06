(function(){
  var s=document.currentScript,base=new URL('../',s?s.src:location.href).href;
  var box=document.getElementById('acm-nav');if(!box)return;
  var cur=box.getAttribute('data-current')||'';
  var G=[
   {h:'Тесты',items:[
    {id:'test-visionary',t:'Насколько вы Визионер?',r:'Визионер',u:'quizzes/visionary/',img:'assets/img/see.webp',pos:'50% 30%',c:'#E8833A'},
    {id:'test-manager',t:'Насколько вы Руководитель?',r:'Руководитель',u:'quizzes/manager/',img:'assets/img/m-pair.webp',pos:'50% 40%',c:'#3D7FB8'},
    {id:'test-carer',t:'Насколько вы Заботник?',r:'Заботник',u:'',img:'assets/img/ship.webp',pos:'0% 70%',c:'#6FA36B'}]},
   {h:'Описания ролей',items:[
    {id:'page-visionary',t:'Лидер-Визионер',r:'Визионер',u:'visionary/',img:'visionary/img/hero.webp',pos:'50% 50%',c:'#E8833A'},
    {id:'page-manager',t:'Лидер-Руководитель',r:'Руководитель',u:'',img:'assets/img/ship.webp',pos:'22% 60%',c:'#3D7FB8'},
    {id:'page-carer',t:'Лидер-Заботник',r:'Заботник',u:'',img:'assets/img/ship.webp',pos:'0% 70%',c:'#6FA36B'}]}];
  var css='#acm-nav{margin:44px 0 8px;font-family:Manrope,system-ui,sans-serif}'+
  '#acm-nav .an-h{font:700 clamp(30px,3.2vw,38px)/1.2 Caveat,cursive;margin:0 0 4px;text-align:center;color:#1B2440}'+
  '#acm-nav .an-g{margin:18px 0 0}#acm-nav .an-gh{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#8A7F70;margin:0 0 10px;font-weight:700}'+
  '#acm-nav .an-row{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}'+
  '#acm-nav .an-c{position:relative;display:flex;flex-direction:column;border-radius:16px;overflow:hidden;background:#fff;border:1.5px solid #E6DCCB;text-decoration:none;color:#1B2440;transition:transform .15s,box-shadow .15s}'+
  '#acm-nav a.an-c:hover{transform:translateY(-2px);box-shadow:0 10px 24px -14px rgba(27,36,64,.5)}'+
  '#acm-nav a.an-c:focus-visible{outline:3px solid #1B2440;outline-offset:2px}'+
  '#acm-nav .an-c img{width:100%;aspect-ratio:16/10;object-fit:cover;display:block}'+
  '#acm-nav .an-b{padding:10px 12px 12px;display:flex;flex-direction:column;gap:4px}'+
  '#acm-nav .an-r{font-size:12px;font-weight:800;letter-spacing:.04em;text-transform:uppercase}'+
  '#acm-nav .an-t{font-size:15px;font-weight:700;line-height:1.25}'+
  '#acm-nav .an-c.cur{border-color:#1B2440;box-shadow:0 0 0 2px #1B2440}'+
  '#acm-nav .an-c.cur::after{content:"Вы здесь";position:absolute;top:8px;left:8px;background:#1B2440;color:#fff;font-size:12px;font-weight:700;padding:3px 9px;border-radius:999px}'+
  '#acm-nav .an-c.soon{opacity:.6}#acm-nav .an-c.soon img{filter:grayscale(.8)}'+
  '#acm-nav .an-c.soon::after{content:"скоро";position:absolute;top:8px;left:8px;background:#F3EEE4;color:#5B5346;font-size:12px;font-weight:700;padding:3px 9px;border-radius:999px}'+
  '@media(max-width:640px){#acm-nav .an-row{grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,1fr);gap:8px}#acm-nav .an-t{font-size:13px}#acm-nav .an-r{font-size:10.5px}#acm-nav .an-b{padding:8px 8px 10px}#acm-nav .an-c.cur::after,#acm-nav .an-c.soon::after{font-size:10.5px;padding:2px 7px;top:6px;left:6px}}';
  var st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
  var h='<h2 class="an-h">Три роли лидера</h2>';
  G.forEach(function(g){
    h+='<div class="an-g"><div class="an-gh">'+g.h+'</div><div class="an-row">';
    g.items.forEach(function(it){
      var isCur=it.id===cur,soon=!it.u&&!isCur;
      var inner='<img src="'+base+it.img+'" alt="" loading="eager" style="object-position:'+it.pos+'"><span class="an-b"><span class="an-r" style="color:'+it.c+'">'+it.r+'</span><span class="an-t">'+it.t+'</span></span>';
      if(isCur)h+='<div class="an-c cur" aria-current="page">'+inner+'</div>';
      else if(soon)h+='<div class="an-c soon" aria-disabled="true">'+inner+'</div>';
      else h+='<a class="an-c" href="'+base+it.u+'" data-nav="'+it.id+'">'+inner+'</a>';
    });
    h+='</div></div>';
  });
  box.innerHTML=h;
  box.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-nav]');if(!a)return;try{ym(114796118,'reachGoal','roles_nav_click',{from:cur,to:a.getAttribute('data-nav')})}catch(x){}});
})();
