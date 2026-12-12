(function(){var d=document.documentElement,t=null;try{t=localStorage.getItem('adrb-theme')}catch(e){}
if(t!=='dark'&&t!=='light'){t=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}
d.dataset.theme=t})();
