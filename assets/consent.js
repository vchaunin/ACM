/* Согласие на cookie и Яндекс Метрику.
   Метрика загружается только после «Принять». Выбор хранится 12 месяцев,
   изменить его можно ссылкой с атрибутом data-cookie-settings. */
(function(){
  var KEY='acm_consent_v2', OLD='acm_cookie_notice_v1', YM=114796118, TTL=365*864e5;
  var s=document.currentScript, base=new URL('../',s?s.src:location.href).href;
  var staging=/\/staging\//.test(location.pathname);

  function read(){
    try{var v=JSON.parse(localStorage.getItem(KEY)||'null');if(v&&(v.c==='granted'||v.c==='denied')&&Date.now()-v.t<TTL)return v.c}catch(e){}
    return null;
  }
  function save(c){try{localStorage.setItem(KEY,JSON.stringify({c:c,t:Date.now()}));localStorage.removeItem(OLD)}catch(e){}}

  function loadYM(){
    if(staging||window.__acmYM)return; window.__acmYM=true;
    (function(m,e,t,r,i,k,a){m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};m[i].l=1*new Date();
      for(var j=0;j<document.scripts.length;j++){if(document.scripts[j].src===r)return}
      k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
    })(window,document,'script','https://mc.yandex.ru/metrika/tag.js?id='+YM,'ym');
    ym(YM,'init',{ssr:true,webvisor:true,clickmap:true,ecommerce:'dataLayer',referrer:document.referrer,url:location.href,accurateTrackBounce:true,trackLinks:true});
  }
  function clearYM(){
    var host=location.hostname, doms=['',host,'.'+host];
    document.cookie.split(';').forEach(function(c){
      var n=c.split('=')[0].trim(); if(!/^_ym|^yandexuid$|^ymex$|^yabs/.test(n))return;
      doms.forEach(function(d){document.cookie=n+'=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'+(d?'; domain='+d:'')});
    });
    try{Object.keys(localStorage).forEach(function(k){if(/^_ym/.test(k))localStorage.removeItem(k)})}catch(e){}
  }

  var css='#acm-cookie{position:fixed;left:12px;right:12px;bottom:12px;z-index:9999;max-width:760px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;gap:12px 20px;padding:14px 18px;border-radius:16px;background:#1B2440;color:#F3EEE4;font:15px/1.45 Nunito,Manrope,system-ui,sans-serif;box-shadow:0 12px 32px -12px rgba(0,0,0,.45)}'+
    '#acm-cookie p{margin:0;flex:1 1 320px}#acm-cookie a{color:#F6C98A}'+
    '#acm-cookie .b{display:flex;gap:10px;flex:none}'+
    '#acm-cookie button{min-height:44px;padding:0 22px;border-radius:999px;font:800 15px/1 Nunito,Manrope,system-ui,sans-serif;cursor:pointer}'+
    '#acm-cookie .y{border:0;background:#F6C98A;color:#1B2440}'+
    '#acm-cookie .n{border:2px solid #F6C98A;background:transparent;color:#F6C98A}'+
    '#acm-cookie button:focus-visible{outline:3px solid #fff;outline-offset:2px}'+
    '@media(max-width:480px){#acm-cookie .b{flex:1 1 100%}#acm-cookie button{flex:1}}';

  function banner(){
    var old=document.getElementById('acm-cookie'); if(old)old.remove();
    if(!document.getElementById('acm-cookie-css')){var st=document.createElement('style');st.id='acm-cookie-css';st.textContent=css;document.head.appendChild(st)}
    var d=document.createElement('div');d.id='acm-cookie';d.setAttribute('role','dialog');d.setAttribute('aria-label','Согласие на cookie');
    d.innerHTML='<p>Можно мы будем считать посещения с помощью Яндекс Метрики? Она ставит cookie и помогает понять, какие тексты и тесты читают. Без вашего согласия мы ничего не собираем. <a href="'+base+'cookies/">Подробнее</a></p>'+
      '<div class="b"><button type="button" class="n">Отказаться</button><button type="button" class="y">Принять</button></div>';
    d.querySelector('.y').addEventListener('click',function(){choose('granted')});
    d.querySelector('.n').addEventListener('click',function(){choose('denied')});
    document.body.appendChild(d);
  }
  function choose(c){
    var wasOn=!!window.__acmYM;
    save(c);
    var d=document.getElementById('acm-cookie'); if(d)d.remove();
    if(c==='granted'){loadYM();return}
    clearYM();
    if(wasOn)location.reload(); // выгрузить уже запущенную Метрику
  }
  function ready(f){if(document.body)f();else document.addEventListener('DOMContentLoaded',f)}

  window.acmCookieSettings=function(){ready(banner)};
  document.addEventListener('click',function(e){
    var a=e.target.closest&&e.target.closest('[data-cookie-settings]'); if(!a)return;
    e.preventDefault(); ready(banner);
  });

  var c=read();
  if(c==='granted')loadYM();
  else if(c===null)ready(banner);
})();
