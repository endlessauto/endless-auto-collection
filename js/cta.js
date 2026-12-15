(function(){
  function track(name,params){if(typeof gtag==='function')gtag('event',name,params||{})}
  var page=location.pathname;
  document.addEventListener('click',function(e){
    var el=e.target.closest('a,button');if(!el)return;
    var href=el.getAttribute('href')||'';
    if(href.indexOf('tel:')===0)track('click_to_call',{page_path:page});
    else if(href.indexOf('mailto:')===0)track('click_email',{page_path:page});
    else if((el.getAttribute('onclick')||'').indexOf('openQuote')!==-1)track('quote_open',{page_path:page,label:(el.textContent||'').trim().slice(0,40)});
  });
  if(!document.getElementById('quote'))return;
  var qf=document.querySelector('#quote iframe');
  if(qf&&qf.getAttribute('src')){qf.setAttribute('data-src',qf.getAttribute('src'));qf.removeAttribute('src');var oq=window.openQuote;window.openQuote=function(){if(!qf.getAttribute('src'))qf.setAttribute('src',qf.getAttribute('data-src'));if(oq)oq.apply(this,arguments)}}
  var s=document.createElement('style');
  s.textContent='body:has(#quote:not(.hidden)) #bg-music-toggle{display:none!important}.cta-bar{display:none}@media(max-width:767px){.cta-bar{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:40;gap:8px;padding:10px 12px calc(10px + env(safe-area-inset-bottom));background:rgba(10,10,10,.92);backdrop-filter:blur(12px);border-top:1px solid rgba(255,255,255,.1)}.cta-bar a,.cta-bar button{flex:1;text-align:center;padding:12px 0;border-radius:14px;font-weight:600;font-size:14px}.cta-bar a{border:1px solid rgba(255,255,255,.25);color:#fff}body{padding-bottom:72px}#navbar .btn{min-height:44px}#quote button[onclick="closeQuote()"]{min-width:44px;min-height:44px}#quote iframe{height:calc(100dvh - 170px)!important}#bg-music-toggle{bottom:86px!important}}';
  document.head.appendChild(s);
  var b=document.createElement('div');b.className='cta-bar';
  b.innerHTML='<a href="tel:+15107097097">Call</a><a href="sms:+15107097097">Text</a><button type="button" class="btn" onclick="openQuote()">Get a quote</button>';
  document.body.appendChild(b);
  var frame=document.querySelector('#quote iframe');
  if(frame){var t=document.createElement('a');t.href='sms:+15107097097';t.textContent='Rather text? Send us a photo of your car';t.style.cssText='display:block;padding:12px 24px;text-align:center;color:#f0c869;text-decoration:underline;font-size:14px';frame.parentNode.insertBefore(t,frame);frame.style.maxHeight='calc(100dvh - 160px)';}
})();
