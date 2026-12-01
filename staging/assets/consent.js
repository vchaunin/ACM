(function(){
  var KEY='acm_cookie_notice_v1';
  try{if(localStorage.getItem(KEY))return}catch(e){}
  var s=document.currentScript,base=new URL('../',s?s.src:location.href).href;
  var css='#acm-cookie{position:fixed;left:12px;right:12px;bottom:12px;z-index:9999;max-width:760px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;gap:12px 20px;padding:14px 18px;border-radius:16px;background:#1B2440;color:#F3EEE4;font:15px/1.45 Nunito,Manrope,system-ui,sans-serif;box-shadow:0 12px 32px -12px rgba(0,0,0,.45)}'+
  '#acm-cookie p{margin:0;flex:1 1 320px}#acm-cookie a{color:#F6C98A}'+
  '#acm-cookie button{flex:none;min-height:44px;padding:0 22px;border:0;border-radius:999px;background:#F6C98A;color:#1B2440;font:800 15px/1 Nunito,Manrope,system-ui,sans-serif;cursor:pointer}'+
  '#acm-cookie button:focus-visible{outline:3px solid #fff;outline-offset:2px}';
  function show(){
    var st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
    var d=document.createElement('div');d.id='acm-cookie';d.setAttribute('role','region');d.setAttribute('aria-label','Уведомление о cookie');
    d.innerHTML='<p>Сайт использует cookie и Яндекс Метрику, чтобы понимать, как его читают. Продолжая пользоваться сайтом, вы даёте <a href="'+base+'cookies/">согласие на обработку данных</a> в соответствии с <a href="'+base+'privacy/">политикой</a>.</p><button type="button">Понятно</button>';
    d.querySelector('button').addEventListener('click',function(){try{localStorage.setItem(KEY,String(Date.now()))}catch(e){}d.remove()});
    document.body.appendChild(d);
  }
  if(document.body)show();else document.addEventListener('DOMContentLoaded',show);
})();
