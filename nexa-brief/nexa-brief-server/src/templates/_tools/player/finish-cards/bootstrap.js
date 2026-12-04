/* Insert as the first script in each owned index.html; no effect unless opted in. */
(function(){
 const q=new URLSearchParams(location.search);if(q.get('intro')!=='1'&&q.get('outro')!=='1')return;
 const design=document.currentScript?.dataset.design;
 const designs={'vida-en-escena':'vida','sovereign-reel':'sovereign','promo-silhouette':'silhouette'};
 const p=location.pathname,kind=designs[design]||(p.includes('/node_action/')?'vida':p.includes('/sovereign-')?'sovereign':p.includes('/promo-silhouette')?'silhouette':null);if(!kind)return;
 const source=new URL(location.href);source.searchParams.delete('intro');source.searchParams.delete('outro');
 const target=new URL('/api/v1/explainer/files/_tools/player/finish-cards/composer.html',location.origin);
 for(const key of ['intro','outro','headless','t','controls','aspect'])if(q.has(key))target.searchParams.set(key,q.get(key));
 target.searchParams.set('source',source.pathname+source.search);target.searchParams.set('kind',kind);
 if(kind==='silhouette'&&p.includes('/productions/')){document.open();document.close();}
 location.replace(target.href);
})();
