(function(){var d=document.documentElement,t=null,m=null;try{t=localStorage.getItem('adrb-theme');m=localStorage.getItem('adrb-motion')}catch(e){}
if(t!=='dark'&&t!=='light'){t=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}
d.dataset.theme=t;
if(m==='off'){d.dataset.motion='off'}})();
