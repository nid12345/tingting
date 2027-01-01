/* 听听 v20261230-2080 全局黑白主色同步:登录/注册/侧栏品牌/横屏左栏/开关/默认占位去钢青红蓝绿,封面与库语义色保留;2060 全站图标换新文件名同步(favicon/后台/登录/manifest/SW,Safari旧缓存)+图标no-cache ETag;2050 音符黑白图标(koh选第1版);2040 改名+耳机脸图标;播客/有声书成品 v20261230-2020 电脑拖拽关闭卡半截约2秒修:拖拽rAF节流+拖/关期间关背景模糊毛玻璃(同音乐fullDragging,koh视频帧);2010 电脑首页->播放页瑕疵修:下滑拖拽 pointer capture+window收尾防卡半截半透明,重开清残留transform/opacity与待关闭定时器,桌面入场不淡入透首页(koh);2000 全页禁缩放;1990 播放发热降模糊:背景blur64->22+常驻毛玻璃降档+进度整秒刷(koh);1980 横屏播放页排版利用空间:标题两行+简介常驻右列中段+控制工具整宽均布沉底+弹层浮层(koh);1970 封面/简介原地切换不重建(修紫闪跳屏)+标题下移贴进度+底栏主色同步封面(koh);1960 播放页同音乐封面效果:竖屏全幅封面58dvh+下缘渐隐+模糊封面背景融底,简介压模糊封面按明暗选字,横屏/桌面整页封面背景(koh);1950 热门真封面+点开独立介绍页可试听(koh);1940 有声书书架三列两行横滑(koh);1930 我的订阅同热门三列两行横滑;1920 热门推荐三列两行横滑;1910 热门推荐三排横滑;1900 最新单集进首页+菜单去最新;1890 我的订阅三排横滑(首页/订阅页);1880 有声书加载:封面占位渐进+书架缓存秒开+骨架屏;1870 (koh): 详情页去多余「‹ 返回」(底栏/左栏就能回);1850: 电脑快捷键按当前库控制;1840: 菜单栏去「设置」 */
(function(){
"use strict";
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt=s=>{if(!isFinite(s)||s<0)s=0;s=Math.floor(s);const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;
 return h?h+":"+String(m).padStart(2,"0")+":"+String(x).padStart(2,"0"):m+":"+String(x).padStart(2,"0")};
const GRADS=["linear-gradient(150deg,#666,#222)","linear-gradient(150deg,#888,#333)",
 "linear-gradient(150deg,#555,#1a1a1a)","linear-gradient(150deg,#777,#2a2a2a)",
 "linear-gradient(150deg,#999,#444)","linear-gradient(150deg,#4d4d4d,#151515)"];
const gradOf=s=>{let h=0;for(const c of String(s||""))h=(h*31+c.charCodeAt(0))>>>0;return GRADS[h%GRADS.length]};
/* v1970 底栏主色同步封面:当前集/讲封面取色后写入 --altAccent
   (底栏/左栏/侧栏选中色、进度、续听钮同色),无封面或取不到色
   (远程图无 CORS)回退库色 播客紫/有声书橙,同音乐 coverAccent。 */
let altCoverAccent=null;
function applyAltAccent(){
 const root=document.documentElement.style;
 if(altCoverAccent){root.setProperty("--altAccent",altCoverAccent.c);
  root.setProperty("--altAccentSoft",altCoverAccent.s);return}
 const kind=cur?cur.kind:lib;
 root.setProperty("--altAccent",kind==="book"?"#f59e0b":"#8b5cf6");
 root.setProperty("--altAccentSoft",kind==="book"?"rgba(245,158,11,.16)":"rgba(139,92,246,.16)");
}
const coverHtml=(img,title,cls,eager)=>img?`<img class="covImg ${cls||""}" src="${esc(img)}" alt="" loading="${eager?"eager":"lazy"}" decoding="async"${eager?' fetchpriority="high"':""} style="background:${gradOf(title)}" onload="this.classList.add('ld')" onerror="this.outerHTML='<div class=\\'altCover ${cls||""}\\' style=\\'background:${gradOf(title)}\\'>${esc(String(title||"听").slice(0,2))}</div>'">`
 :`<div class="altCover ${cls||""}" style="background:${gradOf(title)}">${esc(String(title||"听").slice(0,2))}</div>`;
const ICO={
 play:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8.5 5.6v12.8c0 .8.9 1.3 1.6.9l9.7-6.4c.6-.4.6-1.4 0-1.8L10.1 4.7c-.7-.4-1.6.1-1.6.9Z"/></svg>',
 pause:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5.5a1 1 0 0 1 1-1h2.2a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1v-13Zm5.8 0a1 1 0 0 1 1-1H16a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-2.2a1 1 0 0 1-1-1v-13Z"/></svg>',
 prev:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.2 5.8a.8.8 0 0 1 .8-.8h1.4a.8.8 0 0 1 .8.8v12.4a.8.8 0 0 1-.8.8H7a.8.8 0 0 1-.8-.8V5.8Zm12.9-.1v12.6c0 .8-.9 1.3-1.6.9L9.6 13.5c-.6-.4-.6-1.4 0-1.8l7.9-5.7c.7-.5 1.6 0 1.6.7Z"/></svg>',
 next:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.8 5.8a.8.8 0 0 1 .8-.8H17a.8.8 0 0 1 .8.8v12.4a.8.8 0 0 1-.8.8h-1.4a.8.8 0 0 1-.8-.8V5.8ZM4.9 5.7v12.6c0 .8.9 1.3 1.6.9l7.9-5.7c.6-.4.6-1.4 0-1.8L6.5 6c-.7-.5-1.6 0-1.6.7Z"/></svg>',
 back:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5.2V2.6a.7.7 0 0 0-1.2-.5L6.7 6.2a.7.7 0 0 0 0 1l4.1 4.1a.7.7 0 0 0 1.2-.5V8.2a4.6 4.6 0 1 1-4.6 4.6H5.6A6.4 6.4 0 1 0 12 5.2Z"/></svg>',
 fwd:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5.2V2.6a.7.7 0 0 1 1.2-.5l4.1 4.1a.7.7 0 0 1 0 1l-4.1 4.1a.7.7 0 0 1-1.2-.5V8.2a4.6 4.6 0 1 0 4.6 4.6h1.8A6.4 6.4 0 1 1 12 5.2Z"/></svg>',
 back15:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4.6V2.4a.7.7 0 0 0-1.2-.5L7 5.7a.7.7 0 0 0 0 1l3.8 3.8a.7.7 0 0 0 1.2-.5V7.8a5.2 5.2 0 1 1-5.2 5.2H5.1A6.9 6.9 0 1 0 12 4.6Z"/><text x="12" y="16.4" text-anchor="middle" font-size="7.6" font-weight="700" fill="currentColor">15</text></svg>',
 fwd30:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4.6V2.4a.7.7 0 0 1 1.2-.5l3.8 3.8a.7.7 0 0 1 0 1L13.2 10.5a.7.7 0 0 1-1.2-.5V7.8a5.2 5.2 0 1 0 5.2 5.2h1.7A6.9 6.9 0 1 1 12 4.6Z"/><text x="12" y="16.4" text-anchor="middle" font-size="7.6" font-weight="700" fill="currentColor">30</text></svg>',
 moon:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.2 14.6A8.4 8.4 0 0 1 9.4 3.8a.8.8 0 0 0-1-1A10 10 0 1 0 21.2 15.6a.8.8 0 0 0-1-1Z"/></svg>',
 mark:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M7.2 4.2h9.6a.8.8 0 0 1 .8.8v14.2a.6.6 0 0 1-1 .5L12 16.2l-4.6 3.5a.6.6 0 0 1-1-.5V5a.8.8 0 0 1 .8-.8Z" stroke-linejoin="round"/></svg>',
 chev:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="m6 9.5 6 6 6-6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
 home:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l9 8h-3v9h-4v-6H10v6H6v-9H3z"/></svg>',
 rss:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 11a8 8 0 0 1 8 8h-3a5 5 0 0 0-5-5v-3Zm0-6a14 14 0 0 1 14 14h-3A11 11 0 0 0 5 8V5Zm.5 11.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5Z"/></svg>',
 list:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16v2H4V6Zm0 5h16v2H4v-2Zm0 5h10v2H4v-2Z"/></svg>',
 shelf:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4a1 1 0 0 1 1-1h3v18H6a1 1 0 0 1-1-1V4Zm6-1h3v18h-3V3Zm5.6.7 2.9-.8 4.4 16.6-2.9.8-4.4-16.6Z"/></svg>',
 gear:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19.4 13a7.5 7.5 0 0 0 0-2l2-1.6-2-3.4-2.4 1a7.6 7.6 0 0 0-1.7-1L14.9 3h-4l-.4 2.6a7.6 7.6 0 0 0-1.7 1l-2.4-1-2 3.4L6.4 11a7.5 7.5 0 0 0 0 2l-2 1.6 2 3.4 2.4-1a7.6 7.6 0 0 0 1.7 1l.4 2.6h4l.4-2.6a7.6 7.6 0 0 0 1.7-1l2.4 1 2-3.4-2-1.6ZM12 15.5A3.5 3.5 0 1 1 12 8.5a3.5 3.5 0 0 1 0 7Z"/></svg>',
 compass:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="8.6"/><path d="m15.6 8.4-2 5.2-5.2 2 2-5.2z" stroke-linejoin="round"/></svg>',
 check:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'};
async function japi(p,opt){const r=await fetch(p,opt);let j={};try{j=await r.json()}catch(e){}
 if(!r.ok)throw new Error(j.error||("请求失败 "+r.status));return j}
const post=(p,b)=>japi(p,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b||{})});
let toastT=0;
function toast(msg){let el=$("altToast");if(!el){el=document.createElement("div");el.id="altToast";
 el.style.cssText="position:fixed;left:50%;bottom:176px;transform:translateX(-50%);z-index:99;background:rgba(20,20,28,.88);color:#fff;padding:11px 18px;border-radius:999px;font-weight:650;max-width:88vw;text-align:center";
 document.body.appendChild(el)}el.textContent=msg;el.style.display="block";
 clearTimeout(toastT);toastT=setTimeout(()=>el.style.display="none",2600)}

const audio=new Audio();audio.preload="auto";
let lib="music",view="home",detail=null;
let pod={subs:[],curated:[],progress:{},prefs:{speed:1.25,sleep:0}},podEps={};
let bk={books:[],hidden:[],prefs:{speed:1.25,sleep:0,autoNext:true}},bkChaps={};
let cur=null; /* {kind,show/book,ep/ch,index,list} */
let lastActive=null; /* 三库只显一个迷你窗: music|alt,正在播的优先,暂停保留最后播放的 */
let sleepLeft=0,sleepEnd=false,saveTick=0;
let prevView=null,epLimit=200,chapStart=0,chapLimit=200,searchQ="",switchSeq=0;
/* 列表滚动恢复 v20270101-0400:进详情前存原界面+滚动+横滑,返回原样恢复继续挑 */
let altNavStack=[];
function altSaveNav(){altNavStack.push({lib,view,detail,searchQ,st:altLib.scrollTop,
 hs:[...altLib.querySelectorAll(".altSubScroll")].map(el=>el.scrollLeft)})}
function altRestoreNav(){const s=altNavStack.pop();if(!s)return false;
 lib=s.lib;view=s.view;detail=s.detail;searchQ=s.searchQ||"";render();
 requestAnimationFrame(()=>{altLib.scrollTop=s.st;
  altLib.querySelectorAll(".altSubScroll").forEach((el,i)=>{if(s.hs[i]!=null)el.scrollLeft=s.hs[i]})});
 return true}

let scrubbing=false,pendingSeek=null,sleepDeadline=0;
const libView={podcast:"home",book:"shelf"},libDetail={podcast:null,book:null};
const libLoaded={podcast:false,book:false};
/* v1880 书架本地缓存:切到有声书先秒开上次书架,后台刷新校正 */
function saveBkCache(){try{localStorage.setItem("altBkCache",JSON.stringify(bk))}catch(e){}}
try{const _c=JSON.parse(localStorage.getItem("altBkCache")||"null");
 if(_c&&Array.isArray(_c.books)&&_c.books.length){bk=_c;libLoaded.book=true}}catch(e){}
const skelBooks=()=>'<div class="secT">继续收听</div><div class="altCard skelCard"><div class="skel skelCov"></div><div style="flex:1"><div class="skel skelLine w60"></div><div class="skel skelLine w40"></div></div></div><div class="secT">书架</div><div class="altSubScroll">'+
 Array.from({length:6},()=>'<div class="altTile"><div class="skel skelTile"></div><div class="skel skelLine w70"></div><div class="skel skelLine w40"></div></div>').join("")+"</div>";
const skelChaps=()=>'<div class="altCard skelCard" style="margin-top:12px"><div class="skel skelCov"></div><div style="flex:1"><div class="skel skelLine w60"></div><div class="skel skelLine w40"></div></div></div><div class="secT">章节</div>'+
 Array.from({length:8},()=>'<div class="altRow"><div class="skel skelRowCov"></div><div class="main"><div class="skel skelLine w70"></div></div></div>').join("");

/* ---- DOM ---- */
const libMenu=document.createElement("div");libMenu.id="libMenu";
libMenu.innerHTML=[["music","音乐","#8a8a8a"],["podcast","播客","#8b5cf6"],["book","有声书","#f59e0b"]]
 .map(([k,n,c])=>`<button data-lib="${k}"><span class="dot" style="background:${c}"></span>${n}<span class="ck" data-ck="${k}"></span></button>`).join("");
document.body.appendChild(libMenu);
const altLib=document.createElement("div");altLib.id="altLib";
altLib.innerHTML=`<div class="altHead"><div class="altTitle" id="altTitle"></div><div class="sp"></div>
<button class="altAvatar" id="altAvatar" title="账号与设置">音</button></div><div id="altBody"></div>`;
document.body.appendChild(altLib);
const mini=document.createElement("div");mini.id="altMini";document.body.appendChild(mini);
const altBottom=document.createElement("nav");altBottom.id="altBottom";altBottom.setAttribute("aria-label","播客有声书导航");
document.body.appendChild(altBottom);
/* 横屏左图标栏 v20261230-1810 (koh): 与音乐横屏 #sidebar 同几何
   (76px/岛侧82px+--sal,logo40,navItem52),菜单进左栏,横屏不再用底栏 */
const altRail=document.createElement("nav");altRail.id="altRail";altRail.setAttribute("aria-label","播客有声书导航");
document.body.appendChild(altRail);
/* 桌面侧栏导航 v20261230-1820 (koh): 切换后图标/文字/导航对应播客/有声书,
   不再顶着音乐品牌+音乐导航;桌面隐藏底部胶囊,同音乐桌面逻辑 */
const altSideNav=document.createElement("div");altSideNav.id="altSideNav";
const LIBMETA={music:{name:"音乐",search:"搜索歌曲、歌手、专辑",
  icon:'<svg viewBox="0 0 24 24"><path d="M12 3v10.55A4 4 0 1 0 14 17V7h4V3h-6z"/></svg>'},
 podcast:{name:"播客",search:"搜索播客节目、单集",icon:null},
 book:{name:"有声书",search:"搜索有声书、章节",icon:null}};
function syncBrand(){
 const meta=LIBMETA[lib];if(!meta)return;
 const docTitle=lib==="music"?"听听":meta.name+" · 听听";
 if(document.title!==docTitle)document.title=docTitle;
 const html=meta.name+' <span class="altChev">'+ICO.chev+'</span>';
 [document.querySelector("#topbar h1"),document.querySelector("#sidebar .brand .n")].forEach(el=>{
  if(el&&el.dataset.libName!==lib){el.innerHTML=html;el.dataset.libName=lib}});
 const logo=document.querySelector("#sidebar .brand .logo");
 const icon=meta.icon||ICO[lib==="book"?"shelf":"rss"];
 if(logo&&logo.dataset.libName!==lib){logo.innerHTML=icon;logo.dataset.libName=lib}
 const q=$("q");if(q&&q.placeholder!==meta.search)q.placeholder=meta.search;
 const st=$("statTracks"),ss=$("statSub");
 if(st&&ss){
  if(lib==="music"){
   if(st.dataset.origN&&st.textContent!==st.dataset.origN)st.textContent=st.dataset.origN;
   if(ss.dataset.origS&&ss.innerHTML!==ss.dataset.origS)ss.innerHTML=ss.dataset.origS;
  }else{
   if(!st.dataset.origN&&st.textContent&&st.textContent!=="—"){
    st.dataset.origN=st.textContent;ss.dataset.origS=ss.innerHTML}
   const n=lib==="podcast"?(pod.subs||[]).length:(bk.books||[]).length;
   const t=lib==="podcast"?n+" 个订阅":n+" 本书";
   const sub=lib==="podcast"?"RSS 订阅 · 进度按账号同步":"家里硬盘 · 断点续听按账号同步";
   if(st.textContent!==t)st.textContent=t;
   if(ss.textContent!==sub)ss.textContent=sub;
  }
 }
 const sb=$("sidebar");
 if(sb&&altSideNav.parentNode!==sb){
  const brand=sb.querySelector(".brand");
  if(brand)brand.after(altSideNav);else sb.prepend(altSideNav);
 }
}
/* 菜单栏不放「设置」v20261230-1840 (koh):用户管理窗口里已有播客订阅管理/有声书设置;
   设置页(view=settings)本身保留,只从头像菜单进。三端(底栏/横屏左栏/桌面侧栏)共用此表。
   菜单栏不放「最新」v20261230-1900 (koh):最新单集进播客首页,菜单只剩首页/订阅/发现。 */
const ALTNAV={podcast:[["home","首页","home"],["subs","订阅","rss"],["discover","发现","compass"]],
 book:[["shelf","书架","shelf"],["chapters","章节","list"],["marks","书签","mark"]]};
function renderBottom(){
 const on=lib!=="music"&&altLib.classList.contains("show")&&!document.body.classList.contains("altPlayerOpen")&&!document.body.classList.contains("fullOpen");
 altBottom.classList.toggle("show",on);
 altRail.classList.toggle("show",on);
 mini.classList.toggle("altAbove",on);
 syncBrand();
 if(lib==="music"){altSideNav.innerHTML="";altSideNav.dataset.sig="";return}
 if(!on)return;
 const active=view==="show"?"subs":view==="book"?"chapters":view;
 altBottom.innerHTML=ALTNAV[lib].map(([v,n,ic])=>
  `<button data-alt-nav="${v}" class="${active===v?"on":""}" aria-label="${n}">${ICO[ic]}<span>${n}</span></button>`).join("");
 altRail.innerHTML=`<button class="railLogo" id="altRailLogo" title="切换音乐 / 播客 / 有声书" aria-label="切换资料库">${ICO[lib==="book"?"shelf":"rss"]}</button>`+
  ALTNAV[lib].map(([v,n,ic])=>
  `<button data-alt-nav="${v}" class="altRailItem ${active===v?"on":""}" aria-label="${n}" title="${n}">${ICO[ic]}</button>`).join("");
 const rl=$("altRailLogo");if(rl)rl.onclick=e=>{e.stopPropagation();toggleLibMenu(rl,"railLogo")};
 const sig=lib+":"+active;
 if(altSideNav.dataset.sig!==sig){altSideNav.dataset.sig=sig;
  altSideNav.innerHTML='<div class="navLab">资料库</div>'+ALTNAV[lib].map(([v,n,ic])=>
   `<button data-alt-nav="${v}" class="navItem altSideItem ${active===v?"on":""}"><span class="ico" style="display:grid;place-items:center">${ICO[ic]}</span><span>${n}</span></button>`).join("");
 }
 syncBrand();
}
async function altNavGo(e){
 const b=e.target.closest("[data-alt-nav]");if(!b)return;
 const v=b.dataset.altNav;
 if(v==="chapters"){
  const id=(cur&&cur.kind==="book"&&cur.book.id)||detail||
   (bk.books.filter(x=>x.progress&&x.progress.chId).sort((a,b2)=>(b2.progress.ts||0)-(a.progress.ts||0))[0]||{}).id;
  if(id){await openBook(id);renderBottom();return}
  view="shelf";render();return;
 }
 view=v;detail=null;render();
}
altBottom.addEventListener("click",altNavGo);
altRail.addEventListener("click",altNavGo);
altSideNav.addEventListener("click",altNavGo);
const player=document.createElement("div");player.id="altPlayer";document.body.appendChild(player);

let libMenuAnchor="";
function toggleLibMenu(anchor,key){
 /* 同一个按钮点开再点关 v20261230-1830 (koh):此前 openLibMenu 只 add show,
    第二下还是开着;换一个入口点则移到那个入口下,不误关 */
 if(libMenu.classList.contains("show")&&libMenuAnchor===key){
  libMenu.classList.remove("show");libMenuAnchor="";return}
 libMenuAnchor=key;
 const m=$("menu");if(m)m.classList.remove("show");
 const r=anchor.getBoundingClientRect();
 libMenu.style.left=Math.max(10,Math.min(r.left,innerWidth-216))+"px";
 libMenu.style.top=(r.bottom+8)+"px";
 libMenu.querySelectorAll("[data-ck]").forEach(el=>el.innerHTML=el.dataset.ck===lib?ICO.check:"");
 libMenu.classList.add("show");
}
/* 点空白也关 v20261230-1830 (koh):capture pointerdown 先关,
   不怕空白处元素 stopPropagation 把 click 吞掉;入口本身除外,
   交给 click 的 toggle(同按钮点开再点关),按下不会先关再重开。
   用户管理菜单同理已在 index 的 capture pointerdown 处理。 */
document.addEventListener("pointerdown",e=>{
 if(libMenu.classList.contains("show")&&!libMenu.contains(e.target)&&
    !e.target.closest("#libSwitch,#altTitle,#altRailLogo,#topbar h1,#sidebar .brand .n,#sidebar .brand .logo")){
  libMenu.classList.remove("show");libMenuAnchor=""}
},true);
document.addEventListener("click",e=>{
 if(!libMenu.contains(e.target)&&!e.target.closest("#libSwitch,#altTitle,#altRailLogo,#topbar h1,#sidebar .brand .n,#sidebar .brand .logo")){
  libMenu.classList.remove("show");libMenuAnchor=""}
});
libMenu.addEventListener("click",e=>{
 const b=e.target.closest("[data-lib]");if(!b)return;
 libMenu.classList.remove("show");libMenuAnchor="";switchLib(b.dataset.lib);
});
function bindSwitchers(){
 const h1=document.querySelector("#topbar h1");
 if(h1&&!h1.dataset.libBound){h1.dataset.libBound=1;
  h1.dataset.libName="";
  h1.title="切换音乐 / 播客 / 有声书";
  h1.addEventListener("click",e=>{e.stopPropagation();toggleLibMenu(h1,"topTitle")});}
 const n=document.querySelector("#sidebar .brand .n");
 if(n&&!n.dataset.libBound){n.dataset.libBound=1;
  n.dataset.libName="";
  n.title="切换音乐 / 播客 / 有声书";
  n.addEventListener("click",e=>{e.stopPropagation();toggleLibMenu(n,"brandName")});}
 const logo=document.querySelector("#sidebar .brand .logo");
 if(logo&&!logo.dataset.libBound){logo.dataset.libBound=1;logo.style.cursor="pointer";
  logo.title="切换音乐 / 播客 / 有声书";
  logo.addEventListener("click",e=>{e.stopPropagation();toggleLibMenu(logo,"brandLogo")});}
 const av=$("userBtn"),aa=$("altAvatar");
 if(av&&aa){const t=av.textContent||"音";if(aa.textContent!==t)aa.textContent=t}
 syncBrand();
}
$("altTitle").addEventListener("click",e=>{e.stopPropagation();toggleLibMenu(e.currentTarget,"altTitle")});
$("altAvatar").addEventListener("click",e=>{e.stopPropagation();libMenu.classList.remove("show");libMenuAnchor="";const m=$("menu");if(m)m.classList.toggle("show")});
/* 首页自定义/播放源编辑页在音乐层：从播客/有声书点先切回音乐层再打开，避免被 altLib 盖住 */
document.addEventListener("click",e=>{
 const b=e.target.closest&&e.target.closest("#mHomeCustom,#mSources");
 if(b&&lib!=="music")switchLib("music");
},true);

async function switchLib(next){
 const seq=++switchSeq;
 if(lib!=="music"){libView[lib]=view;libDetail[lib]=detail}
 lib=next;view=next==="music"?"home":(libView[next]||(next==="book"?"shelf":"home"));
 detail=next==="music"?null:libDetail[next];searchQ="";
 applyAltAccent();
 document.body.classList.toggle("altLibOpen",next!=="music");
 syncBrand();
 if(next==="music"){altLib.classList.remove("show");renderBottom();renderMini();return}
 altLib.classList.add("show");bindSwitchers();
 $("altTitle").innerHTML=(next==="podcast"?"播客":"有声书")+' <span class="chev">'+ICO.chev+'</span>';
 if(libLoaded[next]&&(view==="home"||view==="shelf"||view==="subs"||view==="discover"||view==="settings"||view==="marks")){
  render();renderMini();
  /* 后台刷新,不打断当前浏览位置 */
  (next==="podcast"?japi("/api/podcasts"):japi("/api/books")).then(j=>{
   if(seq!==switchSeq||lib!==next)return;
   if(next==="podcast")pod=j;else{bk=j;saveBkCache()}
   const st=altLib.scrollTop;render(true);altLib.scrollTop=st;renderMini();
  }).catch(()=>{});
  return;
 }
 altLib.scrollTop=0;renderMini();
 $("altBody").innerHTML=next==="book"?skelBooks():'<div class="altEmpty" style="margin-top:26px">加载中…</div>';renderBottom();
 try{
  if(next==="podcast")pod=await japi("/api/podcasts");
  else{bk=await japi("/api/books");saveBkCache()}
 }catch(e){
  if(seq!==switchSeq)return;
  $("altBody").innerHTML=`<div class="altEmpty" style="margin-top:26px">${esc(e.message)}<div style="margin-top:12px"><button class="altBtn" data-retry-lib>重试</button></div></div>`;
  return}
 if(seq!==switchSeq||lib!==next)return;
 libLoaded[next]=true;
 if(view==="show"&&detail&&podEps[detail])render();
 else if(view==="book"&&detail&&bkChaps[detail])render();
 else{view=next==="book"?(view==="marks"||view==="settings"?view:"shelf"):(view==="subs"||view==="discover"||view==="settings"?view:"home");render()}
 renderMini();
}

/* ---- podcast ---- */
function podContinue(){
 return Object.entries(pod.progress||{}).filter(([,p])=>p.pos>5&&(!p.dur||p.pos<p.dur-20))
  .sort((a,b)=>(b[1].ts||0)-(a[1].ts||0)).slice(0,6);
}
/* 我的订阅同热门三列两行横滑 v20261230-1930 (koh):1890 三排后
   koh 定版同热门推荐效果,2 行列向填充,首页/订阅页共用。 */
function subsGridHtml(){
 return `<div class="altSubScroll">`+pod.subs.map(s=>`<div class="altTile" data-show="${esc(s.id)}">
   ${coverHtml(s.image,s.title)}<div class="t">${esc(s.title)}</div>
   <div class="s">${esc(s.author||"")}</div></div>`).join("")+`</div>`;
}
/* 热门推荐三列两行横滑 v20261230-1920 (koh):两行列向填充、竖屏露三列+露头(首页/订阅页共用),
   未订阅热门全放进横滑(不再只露 8 个竖排),卡片下小订阅钮。 */
function hotGridHtml(){
 const hot=pod.curated.filter(c=>!pod.subs.some(s=>s.url===c.url));
 if(!hot.length)return `<div class="altEmpty">热门节目都订阅啦，去「发现」看看分类榜单。</div>`;
 return `<div class="altSubScroll altHotScroll">`+hot.map(c=>`<div class="altTile" data-hot="${esc(c.url)}">
   ${coverHtml(c.image,c.name)}<div class="t">${esc(c.name)}</div>
   <div class="s">${esc(c.author)} · ${esc(c.cat)}</div>
   <button class="altBtn ghost" data-sub-url="${esc(c.url)}">订阅</button></div>`).join("")+`</div>`;
}
let hotCoverPoll=0;
function pollHotCovers(){
 if(hotCoverPoll>=3||!pod.curated.some(c=>!c.image))return;
 hotCoverPoll++;
 setTimeout(async()=>{if(lib!=="podcast")return;
  try{const j=await japi("/api/podcasts");pod.curated=j.curated;
   if(["home","subs","discover"].includes(view))render(true);
   pollHotCovers()}catch(e){}
 },7000);
}
/* 播客前端缓存:localStorage先显+后台刷新,骨架屏;分页100集按需加载 */
function podLs(k){try{return JSON.parse(localStorage.getItem("tt-pod-"+k)||"null")}catch(e){return null}}
function podLsSet(k,v){try{localStorage.setItem("tt-pod-"+k,JSON.stringify(v))}catch(e){}}
function podOrder(){return (pod.prefs||{}).epOrder==="asc"?"asc":"desc"}
function podPageUrl(j,offset){
 const q="limit=100&offset="+(offset||0)+"&order="+podOrder()+(searchQ.trim()?"&q="+encodeURIComponent(searchQ.trim()):"");
 return pod.subs.some(x=>x.id===j.show.id)
  ?"/api/podcasts/episodes?id="+encodeURIComponent(j.show.id)+"&"+q
  :"/api/podcasts/preview?url="+encodeURIComponent(j.show.url)+"&"+q}
function podSkeleton(){return '<div class="altEmpty" style="margin-top:26px">正在拉取单集…</div>'+
 Array.from({length:6},()=>'<div class="altRow" style="opacity:.45"><div class="altCover"></div><div class="main"><div class="t">　</div><div class="s">加载中…</div></div></div>').join("")}
function renderPodHome(){
 pollHotCovers();
 const cont=podContinue();
 let h="";
 if(cont.length){
  const [id,p]=cont[0],pct=p.dur?Math.min(100,p.pos/p.dur*100):0;
  h+=`<div class="secT">继续收听</div><div class="altCard" data-cont="${esc(id)}">
   ${coverHtml(p.image,p.showTitle)}<div style="flex:1;min-width:0">
   <div class="t">${esc(p.title)}</div><div class="s">${esc(p.showTitle)} · 还剩 ${fmt(Math.max(0,(p.dur||0)-p.pos))}</div>
   <div class="altProg"><i style="width:${pct}%"></i></div></div>
   <button class="altBtn">续听</button></div>`;
  if(cont.length>1)h+=cont.slice(1).map(([cid,cp])=>`<div class="altRow" data-cont="${esc(cid)}">
   ${coverHtml(cp.image,cp.showTitle)}<div class="main"><div class="t">${esc(cp.title)}</div>
   <div class="s">${esc(cp.showTitle)} · 还剩 ${fmt(Math.max(0,(cp.dur||0)-cp.pos))}</div></div>
   <span class="op altPlayIco">${ICO.play}</span></div>`).join("");
 }
 h+=`<div class="secT">我的订阅</div>`;
 if(!pod.subs.length)h+=`<div class="altEmpty">还没有订阅。点「发现」一键订阅热门节目，或点头像在「播客订阅管理」里用 RSS 自定义添加。</div>`;
 else h+=subsGridHtml();
 h+=latestSectionHtml();
 h+=`<div class="secT">热门推荐</div>`+hotGridHtml();
 return h;
}
async function openShow(id){
 if(view!=="show"){prevView=view;altSaveNav()}
 view="show";detail=id;epLimit=100;searchQ="";
 const cached=podLs(id);
 if(cached&&cached.show){podEps[id]=cached;render()}else $("altBody").innerHTML=podSkeleton();
 try{
  const j=await japi("/api/podcasts/episodes?id="+encodeURIComponent(id)+"&limit=100&order="+podOrder());
  podEps[id]=j;pod.progress=j.progress||pod.progress;podLsSet(id,{show:j.show,episodes:j.episodes,total:j.total,hasMore:j.hasMore});
 }catch(e){if(!cached){toast(e.message);view=prevView||"home";render();return}}
 if(view==="show"&&detail===id)render();
}
/* 热门独立介绍页 v20261230-1950 (koh):点热门封面进独立页看完整介绍,
   未订阅也能点单集试听;订阅钮在页内,订完变刷新。 */
async function openPreview(url){
 if(view!=="show"){prevView=view;altSaveNav()}
 view="show";epLimit=100;searchQ="";
 const c=pod.curated.find(x=>x.url===url)||{};
 $("altBody").innerHTML=altBackHtml()+`<div class="altShowHero">${coverHtml(c.image,c.name||"节目","hero",true)}
  <div style="flex:1;min-width:0"><div class="ht">${esc(c.name||"节目")}</div>
  <div class="s">${esc(c.author||"")}${c.cat?" · "+esc(c.cat):""}</div>
  <div class="s">正在拉取节目介绍与单集…</div></div></div>`+podSkeleton();
 renderBottom();
 const cachedP=podLs("u"+url.length+url.slice(-24));
 if(cachedP&&cachedP.show){podEps[cachedP.show.id]=cachedP;detail=cachedP.show.id;render()}
 try{
  const j=await japi("/api/podcasts/preview?url="+encodeURIComponent(url)+"&limit=100&order="+podOrder());
  podEps[j.show.id]=j;pod.progress=j.progress||pod.progress;detail=j.show.id;
  podLsSet(j.show.id,{show:j.show,episodes:j.episodes,total:j.total,hasMore:j.hasMore});
  podLsSet("u"+url.length+url.slice(-24),{show:j.show,episodes:j.episodes,total:j.total,hasMore:j.hasMore});
  const cc=pod.curated.find(x=>x.url===url);
  if(cc&&j.show.image)cc.image=j.show.image;
 }catch(e){if(!cachedP){toast(e.message);view=prevView||"home";render();return}}
 altLib.scrollTop=0;render();
}
const altBackHtml=()=>`<button class="altBack" data-alt-back aria-label="返回上一页">‹ 返回</button>`;
function renderShow(){
 const j=podEps[detail];if(!j)return "";
 const s=j.show,q=searchQ.trim().toLowerCase();
 const subbed=pod.subs.some(x=>x.id===s.id||x.url===s.url);
 const cat=(pod.curated.find(x=>x.url===s.url)||{}).cat||"";
 let all=j.episodes.map((e,i)=>({e,i})).filter(({e})=>!q||e.title.toLowerCase().includes(q));
 const epAsc=(pod.prefs||{}).epOrder==="asc";
 if(epAsc)all=all.slice().reverse();
 let h=altBackHtml()+`<div class="altShowHero">${coverHtml(s.image,s.title,"hero",true)}
  <div style="flex:1;min-width:0"><div class="ht">${esc(s.title)}</div>
  <div class="s">${esc(s.author||"")}${cat?" · "+esc(cat):""} · ${j.total||j.episodes.length} 集</div>
  <div class="heroBtns">${subbed
   ?`<button class="altBtn ghost" data-refresh="${esc(s.id)}">刷新单集</button><button class="altBtn danger" data-unsub="${esc(s.id)}">取消订阅</button>`
   :`<button class="altBtn" data-sub-url="${esc(s.url)}">订阅</button><span class="s">未订阅也能点下面单集试听</span>`}
  </div></div></div>
  ${s.desc?`<div class="secT">节目介绍</div><div class="altShowDesc">${esc(s.desc)}</div>`:""}
  <div class="secT altSecRow"><span>单集</span><button class="altBtn ghost altOrderBtn" data-ep-order>${epAsc?"正序 · 旧到新":"倒序 · 新到旧"}</button></div>
  <input class="altInput altSearch" data-alt-search placeholder="搜索单集标题" value="${esc(searchQ)}">`;
 if(!all.length)h+=`<div class="altEmpty">没有匹配的单集</div>`;
 h+=all.slice(0,epLimit).map(({e,i})=>{
  const p=(pod.progress||{})[e.id],pct=p&&p.dur?Math.min(100,p.pos/p.dur*100):0;
  const playing=cur&&cur.kind==="podcast"&&cur.ep.id===e.id;
  const done=p&&p.dur&&p.pos>p.dur-20;
  return `<div class="altRow ${playing?"playing":""} ${done&&!playing?"played":""}" data-ep="${i}">${coverHtml(e.image,s.title)}
   <div class="main"><div class="t">${esc(e.title)}</div>
   <div class="s">${esc((e.date||"").slice(0,16))}${e.dur?" · "+fmt(e.dur):""}${playing?" · 正在播放":done?" · 已听完":p&&p.pos>5?" · 听到 "+fmt(p.pos):""}</div>
   ${pct&&!done?`<div class="altProg"><i style="width:${pct}%"></i></div>`:""}</div>
   <span class="op altPlayIco">${playing&&!audio.paused?ICO.pause:ICO.play}</span></div>`}).join("");
 if(j.hasMore||all.length>epLimit)h+=`<button class="altBtn ghost" data-ep-more style="margin-top:12px">加载更多单集（已显示 ${Math.min(epLimit,all.length)} / ${j.total||all.length}）</button>`;
 return h;
}

/* ---- books ---- */
function renderBookHome(mode){
 const visible=bk.books.filter(b=>!(bk.hidden||[]).includes(b.id));
 const cont=visible.filter(b=>b.progress&&b.progress.chId)
  .sort((a,b)=>(b.progress.ts||0)-(a.progress.ts||0));
 let h="";
 if(cont.length){const b=cont[0],p=b.progress;
  const pct=b.count?Math.min(100,((p.chIndex||0)+ (p.dur?p.pos/p.dur:0))/b.count*100):0;
  h+=`<div class="secT">继续收听</div><div class="altCard" data-book-cont="${esc(b.id)}">
   ${coverHtml(b.cover,b.title,"",true)}<div style="flex:1;min-width:0">
   <div class="t">${esc(b.title)}</div>
   <div class="s">第 ${(p.chIndex||0)+1}/${b.count} 讲 · ${esc(p.chTitle||"")}</div>
   <div class="altProg"><i style="width:${pct}%"></i></div></div>
   <button class="altBtn">续听</button></div>`;
 }
 if(mode==="home"&&!cont.length)
  h+=`<div class="altEmpty" style="margin-top:26px">还没有在听的书，挑一本开始。</div>`;
 if(mode==="home")return h;
 h+=`<div class="secT">书架</div>`;
 if(!visible.length)h+=`<div class="altEmpty">书架是空的。有声书默认读路由器「有声书」文件夹；其他 NAS/网盘文件夹在右上角头像的「有声书设置」里归类为有声书后会出现在这里。</div>`;
 /* 书架三列两行横滑 v20261230-1940 (koh):同我的订阅/热门推荐效果,共用 .altSubScroll */
 else h+=`<div class="altSubScroll">`+visible.map(b=>{const p=b.progress;
   const pct=p&&b.count?Math.min(100,(((p.chIndex||0)+(p.dur?p.pos/p.dur:0))/b.count)*100):0;
   return `<div class="altTile" data-book="${esc(b.id)}">
   ${coverHtml(b.cover,b.title,"",true)}<div class="t">${esc(b.title)}</div>
   <div class="s">${b.count} 讲${p&&p.chId?" · 听到第 "+((p.chIndex||0)+1)+" 讲":""}</div>
   ${pct?`<div class="altProg"><i style="width:${pct}%"></i></div>`:""}</div>`}).join("")+`</div>`;
 return h;
}
async function openBook(id,playCont){
 if(view!=="book"){prevView=view;altSaveNav()}
 view="book";detail=id;searchQ="";
 if(bkChaps[id]&&!playCont){render();
  japi("/api/books/chapters?id="+encodeURIComponent(id)).then(j=>{
   bkChaps[id]=j;if(lib==="book"&&view==="book"&&detail===id){const st=altLib.scrollTop;render(true);altLib.scrollTop=st}
  }).catch(()=>{});
  return}
 if(!bkChaps[id])$("altBody").innerHTML=skelChaps();
 try{bkChaps[id]=await japi("/api/books/chapters?id="+encodeURIComponent(id));
  const p0=bkChaps[id].book.progress;
  chapStart=p0&&p0.chIndex>20?p0.chIndex-20:0;chapLimit=200}
 catch(e){toast(e.message);view=prevView||"shelf";render();return}
 render();
 if(playCont){
  const b=bk.books.find(x=>x.id===id),p=b&&b.progress;
  const idx=p?Math.max(0,Math.min(bkChaps[id].chapters.length-1,p.chIndex||0)):0;
  playChapter(id,idx,p?p.pos:0);
 }
}
function chapRow(b,c,i,p){
 const playing=cur&&cur.kind==="book"&&cur.book.id===b.id&&cur.ch.id===c.id;
 return `<div class="altRow ${playing?"playing":""}" data-ch="${i}">
   <div class="altCover" style="background:${gradOf(b.title)}">${i+1}</div>
   <div class="main"><div class="t">${esc(c.title)}</div>
   <div class="s">${playing?"正在播放":p.chId===c.id?"听到 "+fmt(p.pos||0):""}</div></div>
   <span class="op altPlayIco">${playing&&!audio.paused?ICO.pause:ICO.play}</span></div>`;
}
function renderBook(){
 const j=bkChaps[detail];if(!j)return "";
 const b=j.book,p=b.progress||{},q=searchQ.trim().toLowerCase();
 let h=altBackHtml()+`<div class="altCard" style="cursor:default;margin-top:12px">${coverHtml(b.cover,b.title,"",true)}
  <div style="flex:1;min-width:0"><div class="t">${esc(b.title)}</div>
  <div class="s">${esc(b.author||"")} · ${b.count} 讲${p.chId?" · 听到第 "+((p.chIndex||0)+1)+" 讲":""}</div></div>
  ${p.chId?`<button class="altBtn" data-book-cont="${esc(b.id)}">续听第 ${(p.chIndex||0)+1} 讲</button>`:""}</div>
  <div class="secT">章节</div>
  <input class="altInput altSearch" data-alt-search placeholder="搜索章节标题或讲号" value="${esc(searchQ)}">`;
 if(q){
  const all=j.chapters.map((c,i)=>({c,i})).filter(({c,i})=>c.title.toLowerCase().includes(q)||String(i+1)===q);
  if(!all.length)h+=`<div class="altEmpty">没有匹配的章节</div>`;
  h+=`<div id="chapList">`+all.slice(0,200).map(({c,i})=>chapRow(b,c,i,p)).join("")+`</div>`;
  if(all.length>200)h+=`<div class="muted" style="margin-top:10px">匹配 ${all.length} 讲，只显示前 200，缩小关键词更准</div>`;
  return h;
 }
 const start=Math.min(chapStart,Math.max(0,j.chapters.length-1));
 const end=Math.min(j.chapters.length,start+chapLimit);
 if(start>0)h+=`<button class="altBtn ghost" data-chap-prev style="margin-bottom:8px">加载前面的章节（第 1–${start} 讲）</button>`;
 h+=`<div id="chapList">`+j.chapters.slice(start,end).map((c,k)=>chapRow(b,c,start+k,p)).join("")+`</div>`;
 if(end<j.chapters.length)h+=`<button class="altBtn ghost" id="chapMore" style="margin-top:12px">加载更多章节（已显示到第 ${end} / ${j.chapters.length} 讲）</button>`;
 if(p.chId&&(p.chIndex<start||p.chIndex>=end))
  h+=`<button class="altBtn" data-chap-jump style="margin-top:12px;margin-left:8px">跳到第 ${(p.chIndex||0)+1} 讲</button>`;
 return h;
}

/* ---- settings ---- */
function prefChips(kind,key,opts,val){
 return `<div class="altChips">`+opts.map(([v,n])=>
  `<button class="${String(val)===String(v)?"on":""}" data-pref="${kind}:${key}:${v}">${n}</button>`).join("")+`</div>`;
}
function renderSettings(){
 if(lib==="podcast"){
  const p=pod.prefs||{};
  return `<div class="secT">播客订阅管理</div>
  <div class="secT" style="font-size:17px">我的订阅</div>
  ${pod.subs.length?pod.subs.map(s=>`<div class="altRow">${coverHtml(s.image,s.title)}
    <div class="main"><div class="t">${esc(s.title)}</div><div class="s">${esc(s.author||"")} · ${esc(s.url)}</div></div>
    <button class="altBtn danger op" data-unsub="${esc(s.id)}">取消订阅</button></div>`).join("")
   :'<div class="altEmpty">还没有订阅</div>'}
  <div class="secT" style="font-size:17px">热门订阅 · 内置推荐</div>
  ${pod.curated.map(c=>{const on=pod.subs.some(s=>s.url===c.url);
    return `<div class="altRow" data-hot="${esc(c.url)}">${coverHtml(c.image,c.name)}<div class="main">
    <div class="t">${esc(c.name)}</div><div class="s">${esc(c.author)} · ${esc(c.cat)}</div></div>
    <button class="altBtn ${on?"":"ghost"} op" ${on?"disabled":""} data-sub-url="${esc(c.url)}">${on?"已订阅":"订阅"}</button></div>`}).join("")}
  <div class="secT" style="font-size:17px">自定义添加（RSS）</div>
  <div class="altForm"><input class="altInput" id="rssUrl" placeholder="粘贴播客 RSS 链接，如 https://…/feed.xml">
  <div><button class="altBtn" id="rssAdd">添加订阅</button></div></div>
  <div class="secT" style="font-size:17px">播放偏好</div>
  <div class="altSetRow"><div class="main"><div class="t">默认倍速</div></div>
   ${prefChips("pod","speed",[[1,"1×"],[1.25,"1.25×"],[1.5,"1.5×"],[1.75,"1.75×"],[2,"2×"]],p.speed||1.25)}</div>
  <div class="altSetRow"><div class="main"><div class="t">睡眠定时</div><div class="s">播放页里也能改</div></div>
   ${prefChips("pod","sleep",[[0,"关闭"],[15,"15分"],[30,"30分"],[60,"1小时"],["end","本集结束"]],p.sleep||0)}</div>
  ${sourcesHtml()}`;
 }
 const p=bk.prefs||{};
 return `<div class="secT">有声书设置</div>
  <div class="muted">默认书架：路由器 ${esc(bk.dir||"有声书")} 文件夹，每个子文件夹一本书。</div>
  <div class="secT" style="font-size:17px">书架显示</div>
  ${bk.books.map(b=>{const hidden=(bk.hidden||[]).includes(b.id);
   return `<div class="altRow">${coverHtml(b.cover,b.title)}<div class="main">
   <div class="t">${esc(b.title)}</div><div class="s">${b.count} 讲 · ${esc(b.source||"")}</div></div>
   <button class="altBtn ${hidden?"ghost":""} op" data-hide-book="${esc(b.id)}">${hidden?"已隐藏":"显示中"}</button></div>`}).join("")||'<div class="altEmpty">暂无书籍</div>'}
  <div class="secT" style="font-size:17px">播放偏好</div>
  <div class="altSetRow"><div class="main"><div class="t">默认倍速</div></div>
   ${prefChips("book","speed",[[1,"1×"],[1.25,"1.25×"],[1.5,"1.5×"],[1.75,"1.75×"],[2,"2×"]],p.speed||1.25)}</div>
  <div class="altSetRow"><div class="main"><div class="t">章节连播</div><div class="s">听完一讲自动播下一讲</div></div>
   <button class="altBtn ${p.autoNext===false?"ghost":""}" data-pref="book:autoNext:${p.autoNext===false?1:0}">${p.autoNext===false?"已关闭":"已开启"}</button></div>
  <div class="altSetRow"><div class="main"><div class="t">睡眠定时</div></div>
   ${prefChips("book","sleep",[[0,"关闭"],[15,"15分"],[30,"30分"],[60,"1小时"],["end","本讲结束"]],p.sleep||0)}</div>
  ${sourcesHtml()}`;
}
let sourcesCache=null;
function sourcesHtml(){
 return `<div class="secT" style="font-size:17px">播放源与归类</div>
 <div class="muted">每个来源定好归类：歌曲进音乐库，有声书进书架，混合共享按子文件夹分别归类，不串库。添加新来源（NAS/SMB/WebDAV/HTTP）在音乐库头像菜单「播放源编辑」里。</div>
 <div id="srcList" style="margin-top:8px"><div class="muted">加载来源…</div></div>`;
}
async function loadSourcesInto(){
 const el=$("srcList");if(!el)return;
 try{
  const j=await japi("/api/sources");sourcesCache=j;
  const rows=[`<div class="altRow"><div class="main"><div class="t">${esc(j.local.name)}
    <span class="s"> · 歌曲</span></div><div class="s">${esc(j.local.path)} · ${j.local.count} 首</div></div></div>`,
   `<div class="altRow"><div class="main"><div class="t">有声书文件夹
    <span class="s"> · 有声书</span></div><div class="s">${esc(bk.dir||"有声书目录")}</div></div></div>`];
  (j.sources||[]).forEach(s=>{
   const where=s.path||s.url||((s.host||"")+"/"+(s.share||"")+"/"+(s.subpath||""));
   rows.push(`<div class="altRow"><div class="main"><div class="t">${esc(s.name)}
    <span class="s"> · ${esc(s.type)}${s.enabled?"":" · 已停用"}</span></div>
    <div class="s">${esc(where)} · ${s.count||0} 项${s.lastError?" · "+esc(s.lastError):""}</div></div>
    <select class="altInput op" style="width:auto" data-src-cat="${esc(s.id)}">
     ${[["music","歌曲"],["book","有声书"],["mixed","混合（按子文件夹）"]].map(([v,n])=>
      `<option value="${v}" ${(s.category||"music")===v?"selected":""}>${n}</option>`).join("")}
    </select></div>
    ${(s.category==="mixed")?`<div class="altForm" style="margin-left:8px">
      <div class="muted">子文件夹归类（每行：子路径=book 或 music，如 听书=book）</div>
      <textarea class="altInput" rows="3" data-src-folders="${esc(s.id)}">${esc((s.folders||[]).map(f=>f.subpath+"="+f.cat).join("\n"))}</textarea>
      <div><button class="altBtn ghost" data-src-folders-save="${esc(s.id)}">保存子文件夹归类</button></div></div>`:""}`);
  });
  el.innerHTML=rows.join("");
 }catch(e){el.innerHTML=`<div class="muted">${esc(e.message)}（仅管理员能改归类）</div>`}
}

function renderSubs(){
 let h=`<div class="secT">我的订阅</div>`;
 if(!pod.subs.length)h+=`<div class="altEmpty">还没有订阅，去「发现」一键订阅热门节目，或点头像在「播客订阅管理」里粘贴 RSS。</div>`;
 else{h+=subsGridHtml();
  h+=`<div class="secT">订阅管理</div><div class="muted" style="margin-bottom:8px">长按或右键订阅封面也可取消。取消订阅后收听进度和书签保留，重新订阅可继续听。</div>`
   +pod.subs.map(s=>`<div class="altRow" data-show="${esc(s.id)}">${coverHtml(s.image,s.title)}
    <div class="main"><div class="t">${esc(s.title)}</div><div class="s">${esc(s.author||"")}</div></div>
    <button class="altBtn ghost op" data-refresh="${esc(s.id)}">刷新</button>
    <button class="altBtn danger op" data-unsub="${esc(s.id)}">取消订阅</button></div>`).join("")}
 h+=`<div class="secT">热门推荐</div>`+hotGridHtml();
 return h;
}
let latestCache=null,latestLoading=false;
async function loadLatest(){
 if(latestLoading)return;latestLoading=true;
 if(!latestCache){const c=podLs("latest");if(c&&c.length)latestCache=c}
 try{
  const j=await japi("/api/podcasts/latest");
  if(j.items&&j.items.length){latestCache=j.items;podLsSet("latest",j.items);
   j.items.forEach(({show,ep})=>{if(!podEps[show.id])podEps[show.id]={show,episodes:[ep],total:1}})}
  else if(!latestCache)latestCache=[];
 }catch(e){if(!latestCache)latestCache=[]}
 finally{latestLoading=false;if(lib==="podcast"&&view==="home")render(true)}
}
/* 最新单集进首页 v20261230-1900 (koh):菜单去掉「最新」,首页我的订阅下方
   显示各订阅最新单集前 10 集;无订阅不显示此区,汇总中先占位后自动刷新。 */
function latestSectionHtml(){
 if(!pod.subs.length)return "";
 if(!latestCache){loadLatest();
  return `<div class="secT">最新单集</div><div class="muted">正在汇总最新单集…</div>`}
 if(!latestCache.length)return `<div class="secT">最新单集</div><div class="altEmpty">暂时拉不到单集，稍后再试。</div>`;
 return `<div class="secT">最新单集</div>`+latestCache.slice(0,10).map(({show,ep},i)=>{
  const p=(pod.progress||{})[ep.id];
  return `<div class="altRow" data-latest="${i}">${coverHtml(ep.image||show.image,show.title)}
   <div class="main"><div class="t">${esc(ep.title)}</div>
   <div class="s">${esc(show.title)} · ${esc((ep.date||"").slice(0,16))}${p&&p.pos>5?" · 听到 "+fmt(p.pos):""}</div></div>
   <span class="op altPlayIco">${ICO.play}</span></div>`}).join("");
}
function renderDiscover(){
 const cats=[...new Set(pod.curated.map(c=>c.cat||"精选"))];
 let h=`<div class="secT">发现</div>
  <div class="secT" style="font-size:17px;margin-top:14px">自定义添加（RSS）</div>
  <div class="altForm"><input class="altInput" id="rssUrl" placeholder="粘贴播客 RSS 链接，如 https://…/feed.xml">
  <div><button class="altBtn" id="rssAdd">添加订阅</button></div></div>
  <div class="muted" style="margin-top:14px">下面是按 2026 年度榜单整理的热门节目，一键订阅。</div>`;
 cats.forEach(cat=>{
  h+=`<div class="secT" style="font-size:17px">${esc(cat)}</div>`;
  h+=pod.curated.filter(c=>(c.cat||"精选")===cat).map(c=>{
   const on=pod.subs.some(s=>s.url===c.url);
   return `<div class="altRow" data-hot="${esc(c.url)}">${coverHtml(c.image,c.name)}<div class="main">
    <div class="t">${esc(c.name)}</div><div class="s">${esc(c.author)} · ${esc(c.cat)}</div></div>
    <button class="altBtn ${on?"":"ghost"} op" ${on?"disabled":""} data-sub-url="${esc(c.url)}">${on?"已订阅":"订阅"}</button></div>`}).join("");
 });
 return h;
}
function renderMarks(){
 const list=(prefs().bookmarks||[]).filter(b=>b.kind===lib).slice().sort((a,b)=>(b.ts||0)-(a.ts||0));
 let h=`<div class="secT">书签</div>`;
 if(!list.length)h+=`<div class="altEmpty">还没有书签。播放时点「书签」就能标记位置。</div>`;
 else h+=list.map((b,i)=>`<div class="altRow" data-mark="${i}">
   <div class="altCover" style="background:${gradOf(b.title)}">${ICO.mark}</div>
   <div class="main"><div class="t">${esc(b.title||"未命名")}</div>
   <div class="s">${fmt(b.pos||0)}${b.ts?" · "+new Date(b.ts).toLocaleDateString():""}</div></div>
   <span class="op altPlayIco">${ICO.play}</span></div>`).join("");
 return h;
}
function render(keepScroll){
 const st=keepScroll?altLib.scrollTop:0;
 const body=$("altBody");
 try{renderInner(body)}catch(e){
  body.innerHTML='<div class="altEmpty" style="margin-top:26px">页面加载出错<div style="margin-top:12px"><button class="altBtn" data-retry-lib>重试</button></div></div>';
 }
 altLib.scrollTop=st;renderBottom();
}
function renderInner(body){
 if(view==="settings")body.innerHTML=renderSettings(),loadSourcesInto();
 else if(lib==="podcast")body.innerHTML=view==="show"?renderShow():view==="subs"?renderSubs():
  view==="discover"?renderDiscover():renderPodHome();
 else body.innerHTML=view==="book"?renderBook():view==="marks"?renderMarks():renderBookHome("shelf");
}

/* ---- playback ---- */
function prefsFor(kind){return kind==="podcast"?(pod.prefs||(pod.prefs={})):(bk.prefs||(bk.prefs={}))}
function prefs(){return prefsFor(cur?cur.kind:(lib==="podcast"?"podcast":"book"))}
function applyPrefs(){
 audio.playbackRate=Number(prefs().speed)||1.25;
 const sl=prefs().sleep;
 sleepEnd=sl==="end";
 if(!Number(sl))sleepDeadline=0;
}
function setSleep(v){
 prefs().sleep=v;sleepEnd=v==="end";
 sleepDeadline=Number(v)>0?Date.now()+Number(v)*60000:0;
 savePrefs();
}
function playEpisode(show,ep,pos){
 const main=$("audio");if(main&&!main.paused)main.pause();
 cur={kind:"podcast",show,ep};lastActive="alt";
 audio.src=ep.audio;pendingSeek=pos||0;
 if(audio.readyState>=1)audio.currentTime=pendingSeek;
 applyPrefs();
 audio.play().catch(()=>toast("播放失败，检查网络后重试"));
 altDescOpen=false;openPlayer();renderMini();
 if(!ep.desc&&show.id){ /* 继续收听/书签入口没带单集简介：拉单集列表补上，不用节目简介冒充 */
  const epId=ep.id;
  (podEps[show.id]?Promise.resolve(podEps[show.id])
   :japi("/api/podcasts/episodes?id="+encodeURIComponent(show.id)).then(j=>podEps[show.id]=j))
  .then(j=>{const f=(j.episodes||[]).find(e=>e.id===epId);
   if(f&&f.desc&&cur&&cur.kind==="podcast"&&cur.ep.id===epId&&!cur.ep.desc){
    cur.ep.desc=f.desc;if(j.show)cur.show=j.show;
    if(player.classList.contains("show"))openPlayer()}})
  .catch(()=>{})}
}
function playChapter(bookId,index,pos){
 const j=bkChaps[bookId];if(!j)return;
 const ch=j.chapters[index];if(!ch)return;
 const main=$("audio");if(main&&!main.paused)main.pause();
 cur={kind:"book",book:j.book,ch,index,list:j.chapters};lastActive="alt";
 audio.src="/api/books/stream?id="+encodeURIComponent(bookId)+"&ch="+encodeURIComponent(ch.id);
 pendingSeek=pos||0;
 if(audio.readyState>=1)audio.currentTime=pendingSeek;
 applyPrefs();
 audio.play().catch(()=>toast("播放失败"));
 altDescOpen=false;openPlayer();renderMini();
}
function curTitle(){return cur?(cur.kind==="podcast"?cur.ep.title:cur.ch.title):""}
function curSub(){return cur?(cur.kind==="podcast"?cur.show.title:cur.book.title):""}
function curImg(){return cur?(cur.kind==="podcast"?(cur.ep.image||cur.show.image):cur.book.cover):""}
function syncMiniPriority(){
 const m=$("audio");
 if(cur&&!audio.paused)lastActive="alt";
 else if(m&&!m.paused&&m.src)lastActive="music";
 if(!lastActive)lastActive=cur?"alt":"music";
 const altWin=!!cur&&lastActive==="alt";
 document.body.classList.toggle("altMiniPriority",altWin);
 document.body.classList.toggle("musicMiniPriority",!altWin);
 return altWin;
}
/* 锁屏 MediaSession 同步当前库 v20261230-1820 (koh): 播客/有声书播放时
   锁屏显示本集/本讲标题+节目/书名+封面,控制键对应长时收听
   (-15/+30/上一集下一集);切回音乐时音乐 play() 恢复自己的元数据与键位 */
function syncMediaSession(){
 if(!("mediaSession" in navigator)||!cur)return;
 try{
  const img=curImg();
  const sig=cur.kind+"|"+curTitle()+"|"+curSub()+"|"+img;
  if(syncMediaSession._sig!==sig){
   syncMediaSession._sig=sig;
   const _info={title:curTitle(),artist:curSub(),
    album:cur.kind==="podcast"?"播客":"有声书",_paused:audio.paused,
    artwork:img?[{src:new URL(img,location.href).href,sizes:"512x512"}]:
      [{src:new URL("/tingting-512.png",location.href).href,sizes:"512x512",type:"image/png"}]};
   if(window.__ttMSSet)window.__ttMSSet(_info);
   else navigator.mediaSession.metadata=new MediaMetadata(_info);
   const ms=navigator.mediaSession;
   ms.setActionHandler("play",()=>audio.play().catch(()=>{}));
   ms.setActionHandler("pause",()=>audio.pause());
   ms.setActionHandler("seekbackward",d=>{audio.currentTime=Math.max(0,audio.currentTime-((d&&d.seekOffset)||15))});
   ms.setActionHandler("seekforward",d=>{audio.currentTime=Math.min(audio.duration||1e9,audio.currentTime+((d&&d.seekOffset)||30))});
   ms.setActionHandler("seekto",d=>{if(d&&d.seekTime!=null)audio.currentTime=d.seekTime});
   ms.setActionHandler("previoustrack",()=>step(-1));
   ms.setActionHandler("nexttrack",()=>step(1));
  }
  if(window.__ttMSInfo)window.__ttMSInfo._paused=audio.paused;
  if(document.hidden)navigator.mediaSession.playbackState=audio.paused?"paused":"playing";
  if(document.hidden&&audio.duration&&isFinite(audio.duration)&&navigator.mediaSession.setPositionState){
   navigator.mediaSession.setPositionState({duration:audio.duration,
    playbackRate:audio.playbackRate||1,
    position:Math.min(audio.currentTime||0,audio.duration)});
  }
 }catch(e){}
}
function renderMini(){
 if(cur)syncAltTone(curImg());
 const altWin=syncMiniPriority();
 if(altWin)syncMediaSession();
 if(!altWin){mini.classList.remove("show");return}
 /* v20261230-1820 迷你窗封面闪修:此前每秒 renderMini 重建 innerHTML,
    封面 img 每秒重新加载闪烁。同集/同讲只更新时间文字与播放图标,
    封面节点不重建;换集/换封面才重建。 */
 const sig=cur.kind+"|"+(cur.kind==="podcast"?cur.ep.id:cur.book.id+"|"+cur.index)
  +"|"+curTitle()+"|"+curSub()+"|"+curImg();
 const timeTxt=fmt(audio.currentTime)+(audio.duration?" / "+fmt(audio.duration):"");
 if(mini.dataset.sig!==sig){
  mini.dataset.sig=sig;mini.dataset.paused="";
  mini.innerHTML=`${coverHtml(curImg(),curSub())}<div class="main">
  <div class="t">${esc(curTitle())}</div><div class="s">${esc(curSub())} · <span class="miniTime">${timeTxt}</span></div></div>
  <button data-mini="-15" aria-label="后退15秒">${ICO.back15}</button><button class="miniPlay" data-mini="play" aria-label="播放或暂停">${altEffPaused()?ICO.play:ICO.pause}</button><button data-mini="30" aria-label="前进30秒">${ICO.fwd30}</button>`;
 }else{
  const te=mini.querySelector(".miniTime");
  if(te&&te.textContent!==timeTxt)te.textContent=timeTxt;
  const paused=altEffPaused()?"1":"0";
  if(mini.dataset.paused!==paused){mini.dataset.paused=paused;
   const pb=mini.querySelector(".miniPlay");
   if(pb)pb.innerHTML=altEffPaused()?ICO.play:ICO.pause;}
 }
 mini.classList.toggle("show",!player.classList.contains("show"));
}
mini.addEventListener("click",e=>{
 const b=e.target.closest("[data-mini]");
 if(b){e.stopPropagation();
  if(b.dataset.mini==="play")altTogglePlay();
  else audio.currentTime=Math.max(0,audio.currentTime+Number(b.dataset.mini));
  renderMini();return}
 openPlayer();
});
let altSheetKind="",altDescOpen=false,altDragEnd=0,altCloseTimer=null;
/* 播放页同音乐封面效果 v20261230-1960 (koh):同一封面放大模糊作背景
   (常驻节点,换集才换图,不闪),veil 渐变融到封面色 --apBg;
   封面明暗 toneLight/toneDark 同音乐 coverLight/coverDark 逻辑
   (均亮>165 黑字),远程封面无 CORS 取不到色时回退跟随系统。 */
let altArtEl=null,altVeilEl=null,altShadeEl=null,altTone="",altToneUrl="";
function applyAltTone(){
 player.classList.toggle("toneLight",altTone==="toneLight");
 player.classList.toggle("toneDark",altTone==="toneDark");
}
function syncAltTone(url){
 if(url===altToneUrl){applyAltTone();return}
 altToneUrl=url;altTone="";altCoverAccent=null;applyAltAccent();player.style.removeProperty("--apBg");applyAltTone();
 if(!url)return;
 const img=new Image();img.crossOrigin="anonymous";
 img.onload=()=>{
  if(altToneUrl!==url)return;
  try{
   const c=document.createElement("canvas");c.width=c.height=24;
   const x=c.getContext("2d");x.drawImage(img,0,0,24,24);
   const d=x.getImageData(0,0,24,24).data;
   let r=0,g=0,b=0,n=0,lumAll=0,lumN=0;
   for(let i=0;i<d.length;i+=16){const R=d[i],G=d[i+1],B=d[i+2];
    lumAll+=.299*R+.587*G+.114*B;lumN++;
    const mx=Math.max(R,G,B),mn=Math.min(R,G,B);
    if(mx>40&&mx<245&&mx-mn>14){r+=R;g+=G;b+=B;n++}}
   altTone=(lumN&&(lumAll/lumN)>165)?"toneLight":"toneDark";
   if(n){r/=n;g/=n;b/=n;
    const lum=.299*r+.587*g+.114*b,k=.68;
    const R=(lum+(r-lum)*k)*.82,G=(lum+(g-lum)*k)*.82,B=(lum+(b-lum)*k)*.82;
    const light=isLightMode();
    player.style.setProperty("--apBg",light
     ?`rgb(${244+(R-244)*.16|0},${244+(G-244)*.16|0},${246+(B-246)*.16|0})`
     :`rgb(${R*.42|0},${G*.42|0},${B*.42|0})`);
    /* 底栏主色=封面饱和均色,明度压到可读区(浅色偏深/深色偏亮) */
    const alum=.299*r+.587*g+.114*b;
    const ak=alum?(light?Math.min(alum,132):Math.max(alum,128))/alum:1;
    const ar=Math.min(255,r*ak)|0,ag=Math.min(255,g*ak)|0,ab=Math.min(255,b*ak)|0;
    altCoverAccent={c:`rgb(${ar},${ag},${ab})`,s:`rgba(${ar},${ag},${ab},.16)`};
    applyAltAccent();
   }
  }catch(e){altTone="";altCoverAccent=null;applyAltAccent()}
  applyAltTone();
 };
 img.onerror=()=>{if(altToneUrl!==url)return;altTone=isLightMode()?"toneLight":"toneDark";applyAltTone()};
 img.src=url;
}
try{window.addEventListener("tt-appearance-change",()=>{
 if(cur){const u=altToneUrl;altToneUrl="\u0001";syncAltTone(u)}})}catch(e){}
function ensureAltArt(){
 if(!altArtEl){
  altArtEl=document.createElement("div");altArtEl.className="altArt";
  altArtEl.setAttribute("aria-hidden","true");
  altArtEl.innerHTML='<img alt="">';
  altArtEl.querySelector("img").onerror=function(){this.removeAttribute("src")};
  altVeilEl=document.createElement("div");altVeilEl.className="altVeil";
  altVeilEl.setAttribute("aria-hidden","true");
  altShadeEl=document.createElement("div");altShadeEl.className="altShade";
  altShadeEl.setAttribute("aria-hidden","true");
 }
 if(altArtEl.parentNode!==player)player.prepend(altArtEl,altVeilEl,altShadeEl);
 const url=curImg(),im=altArtEl.querySelector("img");
 if(im&&im.dataset.src!==url){im.dataset.src=url;im.style.filter="";im.classList.remove("rawBlur");
  if(!url)im.removeAttribute("src");
  else{/* v0300 预模糊:封面缩到128px画布一次模糊成静态小图,
     CSS 不再对全屏大图实时 blur,鼠标移动/进度刷新不重绘滤镜 */
   const pre=new Image();pre.crossOrigin="anonymous";
   pre.onload=()=>{if(im.dataset.src!==url)return;
    try{const c=document.createElement("canvas");c.width=c.height=512;
     const x=c.getContext("2d");x.imageSmoothingEnabled=true;x.imageSmoothingQuality="high";
     const sc=Math.max(512/pre.naturalWidth,512/pre.naturalHeight);
     x.drawImage(pre,(512-pre.naturalWidth*sc)/2,(512-pre.naturalHeight*sc)/2,pre.naturalWidth*sc,pre.naturalHeight*sc);
     if(window._gaussCanvas)_gaussCanvas(c,34);
     im.style.filter="saturate(150%) brightness(.52)";
     im.src=c.toDataURL("image/jpeg",.92)}
    catch(e){im.src=url;im.classList.add("rawBlur")}};
   pre.onerror=()=>{if(im.dataset.src===url){im.src=url;im.classList.add("rawBlur")}};
   pre.src=url}}
 altArtEl.style.background=url?"":gradOf(curSub());
 syncAltTone(url);
}
function sleepLabel(){const v=prefs().sleep||0;
 return v==="end"?(cur&&cur.kind==="podcast"?"本集结束":"本讲结束"):Number(v)?(Number(v)>=60?"睡眠 1小时":"睡眠 "+v+"分"):"睡眠"}
/* v1970 封面/简介原地切换:只翻显隐+淡入,不重建整页。
   此前 toggle 走 openPlayer() 全量 innerHTML 重建:入场动画 altUp
   重跑、封面 img 重新加载露出渐变占位(紫),就是跳屏紫闪。 */
function toggleAltDesc(){
 altDescOpen=!altDescOpen;
 player.classList.toggle("descOpen",altDescOpen);
 const cz=$("altCoverZone"),dv=$("altDescView");
 const showEl=altDescOpen?dv:cz,hideEl=altDescOpen?cz:dv;
 if(hideEl)hideEl.style.display="none";
 if(showEl){showEl.style.display="flex";
  showEl.classList.remove("swapIn");void showEl.offsetWidth;
  showEl.classList.add("swapIn");
  if(altDescOpen){const sc=showEl.querySelector(".descScroll");if(sc)sc.scrollTop=0}}
}
function openPlayer(){
 if(!cur)return;
 /* v2010:重开先清上次下滑拖拽残留(transform/opacity/transition)
    与待执行的关闭定时器,否则新播放页会停在半截半透明、
    或被旧定时器误关(电脑首页->播放页瑕疵) */
 if(altCloseTimer){clearTimeout(altCloseTimer);altCloseTimer=null}
 player.style.transition="";player.style.transform="";player.style.opacity="";
 const wasOpen=player.classList.contains("show");
 player.className="show"+(cur.kind==="book"?" book":"")+(altDescOpen?" descOpen":"")+(altTone?" "+altTone:"")+(wasOpen?" noAnim":"");
 document.body.classList.add("altPlayerOpen");renderBottom();
 applyAltAccent();
 const desc=(cur.kind==="podcast"?((cur.ep.desc||"").trim()||"本集暂无简介"):"");
 player.innerHTML=`<button class="altPlayerBack" id="altPlayerBack" aria-label="返回上一页">‹ 返回</button><div class="wrap"><div class="grab" id="altGrab"></div>
  <div class="coverZone ${desc?"hasDesc":""}" id="altCoverZone" style="display:${altDescOpen&&desc?"none":"flex"}">
   ${coverHtml(curImg(),curSub(),"big",true)}
   <div class="pt">${esc(curTitle())}</div>
   <div class="psRow"><div class="ps">${esc(curSub())}${cur.kind==="book"?" · 第 "+(cur.index+1)+"/"+cur.list.length+" 讲":cur.ep.date?" · "+esc(String(cur.ep.date).slice(0,10)):""}</div>${desc?'<span class="descHint">点封面看简介</span>':""}</div>
  </div>
  ${desc?`<div class="descView" id="altDescView" style="display:${altDescOpen?"flex":"none"}">
   <div class="descHead"><span>单集简介</span><span class="descHint">点这里回封面</span></div>
   <div class="descScroll">${esc(desc)}</div>
   <div class="pt small">${esc(curTitle())}</div><div class="ps">${esc(curSub())}</div>
  </div>`:""}
  <input type="range" id="altSeek" min="0" max="1000" value="0" aria-label="播放进度">
  <div class="times"><span id="altCur">0:00</span><span id="altRem">-0:00</span></div>
  <div class="ctrls"><button class="side" data-ctl="prev" aria-label="上一集">${ICO.prev}</button>
  <button class="skip" data-ctl="-15" aria-label="后退15秒">${ICO.back15}</button>
  <button class="big" data-ctl="play" aria-label="播放或暂停">${audio.paused?ICO.play:ICO.pause}</button>
  <button class="skip" data-ctl="30" aria-label="前进30秒">${ICO.fwd30}</button>
  <button class="side" data-ctl="next" aria-label="下一集">${ICO.next}</button></div>
  <div class="tools">
   <button data-tool="speed" class="${altSheetKind==="speed"?"on":""}">${audio.playbackRate}×</button>
   <button data-tool="sleep" class="${altSheetKind==="sleep"?"on":""} ${prefs().sleep?"active":""}">${ICO.moon}<span>${sleepLabel()}</span></button>
   <button data-tool="mark" class="${altSheetKind==="mark"?"on":""}">${ICO.mark}<span>书签</span></button>
   <button data-tool="list" class="${altSheetKind==="list"?"on":""}">${ICO.list}<span>${cur.kind==="podcast"?"单集":"章节"}</span></button>
  </div>
  <div class="altSheet" id="altSheet"></div>
  </div>`;
 ensureAltArt();
 renderSheet();syncPlayer();
 $("altGrab").onclick=closePlayer;const pb=$("altPlayerBack");if(pb)pb.onclick=closePlayer;
 const seek=$("altSeek");
 seek.addEventListener("pointerdown",()=>scrubbing=true);
 seek.addEventListener("input",()=>{scrubbing=true;
  const v=seek.value/10;seek.style.setProperty("--p",v+"%");
  if(audio.duration){$("altCur").textContent=fmt(seek.value/1000*audio.duration);
   $("altRem").textContent="-"+fmt(audio.duration-seek.value/1000*audio.duration)}});
 seek.addEventListener("change",()=>{scrubbing=false;
  if(audio.duration)audio.currentTime=seek.value/1000*audio.duration;saveProgress()});
 player.querySelectorAll("[data-ctl]").forEach(b=>b.onclick=()=>{
  const v=b.dataset.ctl;
  if(v==="play")altTogglePlay();
  else if(v==="prev")step(-1);
  else if(v==="next")step(1);
  else audio.currentTime=Math.max(0,audio.currentTime+Number(v));
  syncPlayer();renderMini();
 });
 player.querySelectorAll("[data-tool]").forEach(b=>b.onclick=()=>{
  altSheetKind=altSheetKind===b.dataset.tool?"":b.dataset.tool;openPlayer();
 });
 const tapSwap=el=>{if(!el)return;let sx=0,sy=0,st=0;
  el.addEventListener("pointerdown",e=>{sx=e.clientX;sy=e.clientY;st=Date.now()});
  el.addEventListener("pointerup",e=>{
   if(Date.now()-altDragEnd>350&&Math.hypot(e.clientX-sx,e.clientY-sy)<=12&&Date.now()-st<500)
    toggleAltDesc()})};
 if(desc){tapSwap($("altCoverZone"));tapSwap($("altDescView"))}
 /* 下滑关闭对标音乐版 v0600(koh):整页触摸跟手(封面位置也灵,
    点封面看简介只认轻点不拦截滑动),阈值/速度/回弹同音乐:
    起拖 8px 且纵>横*1.2,关闭 dy>110 或速度>.45 或 >22%屏高。 */
 (function(){
  let sx=0,sy=0,dy=0,drag=false,active=false,raf=0,lastY=0,lastT=0,vel=0;
  const excluded=t=>t.closest("#altSeek,button,.altSheet,input")||
   (t.closest(".descScroll")&&t.closest(".descScroll").scrollTop>0);
  const paint=()=>{raf=0;player.style.transform=`translateY(${dy}px)`;
   player.style.opacity=String(Math.max(.92,1-dy/2600))};
  player.ontouchstart=e=>{
   if(e.touches.length!==1||excluded(e.target)){active=false;return}
   active=true;drag=false;dy=0;vel=0;
   sy=lastY=e.touches[0].clientY;sx=e.touches[0].clientX;lastT=performance.now();
   player.style.transition="none"};
  player.ontouchmove=e=>{
   if(!active)return;
   const t=e.touches[0],ndy=t.clientY-sy,dx=t.clientX-sx,now=performance.now();
   if(!drag){
    if(ndy>8&&ndy>Math.abs(dx)*1.2){drag=true;player.classList.add("altDragging")}
    else if(Math.abs(dx)>12||ndy<-12){active=false;return}
    else return}
   e.preventDefault();
   dy=Math.max(0,ndy);
   if(now>lastT)vel=.7*vel+.3*((t.clientY-lastY)/(now-lastT));
   lastY=t.clientY;lastT=now;
   if(!raf)raf=requestAnimationFrame(paint)};
  const end=cancelled=>{
   if(!active)return;active=false;
   if(raf){cancelAnimationFrame(raf);raf=0}
   if(!drag)return;drag=false;altDragEnd=Date.now();
   const h=player.clientHeight||innerHeight;
   player.style.transition="transform .32s cubic-bezier(.32,.72,.24,1),opacity .32s";
   if(!cancelled&&(dy>110||vel>.45||dy>h*.22)){
    player.style.transform="translateY(105%)";player.style.opacity="0";
    if(altCloseTimer)clearTimeout(altCloseTimer);
    altCloseTimer=setTimeout(()=>{altCloseTimer=null;
     player.classList.remove("altDragging");closePlayer()},300);
   }else{
    player.style.transform="";player.style.opacity="";
    setTimeout(()=>{player.classList.remove("altDragging");
     if(!player.style.transform)player.style.transition=""},340)}
   const swallow=ev=>{ev.stopPropagation();ev.preventDefault()};
   document.addEventListener("click",swallow,{capture:true,once:true});
   setTimeout(()=>document.removeEventListener("click",swallow,{capture:true}),350)};
  player.ontouchend=()=>end(false);
  player.ontouchcancel=()=>end(true);
 })();
 renderMini();
}
function renderSheet(){
 const el=$("altSheet");if(!el)return;
 if(!altSheetKind){el.innerHTML="";el.classList.remove("show");return}
 el.classList.add("show");
 if(altSheetKind==="speed"){
  el.innerHTML=`<div class="sheetT">播放速度</div><div class="sheetChips">`+
   [0.8,1,1.25,1.5,1.75,2,2.5,3].map(v=>`<button data-speed="${v}" class="${audio.playbackRate===v?"on":""}">${v}×</button>`).join("")+`</div>`;
  el.querySelectorAll("[data-speed]").forEach(b=>b.onclick=()=>{
   audio.playbackRate=Number(b.dataset.speed);prefs().speed=audio.playbackRate;
   savePrefs();altSheetKind="";openPlayer()});
 }else if(altSheetKind==="sleep"){
  el.innerHTML=`<div class="sheetT">睡眠定时</div><div class="sheetChips">`+
   [[0,"关闭"],[15,"15 分钟"],[30,"30 分钟"],[60,"1 小时"],["end",cur.kind==="podcast"?"本集结束":"本讲结束"]]
   .map(([v,n])=>`<button data-sleep="${v}" class="${String(prefs().sleep||0)===String(v)?"on":""}">${n}</button>`).join("")+`</div>`;
  el.querySelectorAll("[data-sleep]").forEach(b=>b.onclick=()=>{
   setSleep(b.dataset.sleep==="end"?"end":Number(b.dataset.sleep));
   altSheetKind="";openPlayer()});
 }else if(altSheetKind==="list"){
  if(cur.kind==="book"){
   const a=Math.max(0,cur.index-4),z=Math.min(cur.list.length,cur.index+8);
   el.innerHTML=`<div class="sheetT">章节 · 第 ${cur.index+1}/${cur.list.length} 讲</div>`+
    cur.list.slice(a,z).map((c,k)=>`<div class="altRow ${a+k===cur.index?"playing":""}" data-sheet-ch="${a+k}" style="padding:9px 8px">
     <div class="main"><div class="t" style="font-size:14.5px">${a+k+1}. ${esc(c.title)}</div></div>
     ${a+k===cur.index?`<span class="op altPlayIco">${audio.paused?ICO.play:ICO.pause}</span>`:""}</div>`).join("");
   el.querySelectorAll("[data-sheet-ch]").forEach(r=>r.onclick=()=>{
    const n=Number(r.dataset.sheetCh);
    if(n===cur.index){audio.paused?audio.play():audio.pause();openPlayer()}
    else playChapter(cur.book.id,n,0)});
  }else{
   const eps=(podEps[cur.show.id]||{}).episodes||[];
   const i=eps.findIndex(e=>e.id===cur.ep.id);
   if(i<0){el.innerHTML=`<div class="sheetT">单集</div><div class="sheetEmpty">单集列表还没加载，回节目页看看</div>`}
   else{
    const a=Math.max(0,i-4),z=Math.min(eps.length,i+8);
    el.innerHTML=`<div class="sheetT">单集</div>`+
     eps.slice(a,z).map((e,k)=>`<div class="altRow ${a+k===i?"playing":""}" data-sheet-ep="${a+k}" style="padding:9px 8px">
      <div class="main"><div class="t" style="font-size:14.5px">${esc(e.title)}</div></div>
      ${a+k===i?`<span class="op altPlayIco">${audio.paused?ICO.play:ICO.pause}</span>`:""}</div>`).join("");
    el.querySelectorAll("[data-sheet-ep]").forEach(r=>r.onclick=()=>{
     const n=Number(r.dataset.sheetEp);
     if(n===i){audio.paused?audio.play():audio.pause();openPlayer()}
     else{const p=(pod.progress||{})[eps[n].id];
      playEpisode(cur.show,eps[n],p&&p.pos>5&&(!p.dur||p.pos<p.dur-20)?p.pos:0)}});
   }
  }
 }else{
  const id=cur.kind==="podcast"?cur.ep.id:cur.ch.id;
  const list=(prefs().bookmarks||[]).filter(b=>b.id===id);
  el.innerHTML=`<div class="sheetT">书签</div><div class="sheetChips">
   <button class="on" data-add-mark>添加 ${fmt(audio.currentTime)}</button>
   ${list.map(b=>`<button data-bm="${b.pos}">${ICO.mark}<span>${fmt(b.pos)}</span></button><button data-bm-del="${b.ts||b.pos}" aria-label="删除书签">✕</button>`).join("")}
   </div>${list.length?"":'<div class="sheetEmpty">还没有书签，听到想标记的地方点添加</div>'}`;
  el.querySelector("[data-add-mark]").onclick=()=>{
   const all=prefs().bookmarks||(prefs().bookmarks=[]);
   all.push({kind:cur.kind,id,bookId:cur.kind==="book"?cur.book.id:null,
    showId:cur.kind==="podcast"?cur.show.id:null,showTitle:cur.kind==="podcast"?cur.show.title:null,
    audio:cur.kind==="podcast"?cur.ep.audio:null,desc:cur.kind==="podcast"?(cur.ep.desc||""):null,image:curImg(),
    title:curTitle(),pos:audio.currentTime,ts:Date.now()});
   savePrefs();renderSheet();toast("书签已加 "+fmt(audio.currentTime))};
  el.querySelectorAll("[data-bm]").forEach(b=>b.onclick=()=>{
   audio.currentTime=Number(b.dataset.bm);audio.play();altSheetKind="";openPlayer()});
  el.querySelectorAll("[data-bm-del]").forEach(b=>b.onclick=()=>{
   const all=prefs().bookmarks||[];
   const i=all.findIndex(x=>x.id===id&&String(x.ts||x.pos)===b.dataset.bmDel);
   if(i>=0)all.splice(i,1);savePrefs();renderSheet();toast("书签已删")});
 }
}
function closePlayer(){if(altCloseTimer){clearTimeout(altCloseTimer);altCloseTimer=null}altSheetKind="";altDescOpen=false;player.classList.remove("show","altDragging");player.style.transition="";player.style.transform="";player.style.opacity="";document.body.classList.remove("altPlayerOpen");renderBottom();renderMini()}
function syncPlayer(){
 const seek=$("altSeek");if(!seek||scrubbing)return;
 if(audio.duration){const v=Math.round(audio.currentTime/audio.duration*1000);
  if(+seek.value!==v){seek.value=v;
   seek.style.setProperty("--p",(audio.currentTime/audio.duration*100)+"%")}}
 const ct=fmt(audio.currentTime),rt=audio.duration?"-"+fmt(Math.max(0,audio.duration-audio.currentTime)):"--:--";
 if($("altCur").textContent!==ct)$("altCur").textContent=ct;
 if($("altRem").textContent!==rt)$("altRem").textContent=rt;
 const big=player.querySelector(".ctrls .big");
 if(big&&big.dataset.paused!==(altEffPaused()?"1":"0")){
  big.dataset.paused=altEffPaused()?"1":"0";
  big.innerHTML=altEffPaused()?ICO.play:ICO.pause;}
}
function step(dir){
 if(!cur)return;
 if(cur.kind==="book"){
  const n=cur.index+dir;
  if(n>=0&&n<cur.list.length)playChapter(cur.book.id,n,0);
 }else{
  const eps=(podEps[cur.show.id]||{}).episodes||[];
  const i=eps.findIndex(e=>e.id===cur.ep.id),n=i-dir; /* 列表新到旧，下一集是更旧 */
  if(n>=0&&n<eps.length)playEpisode(cur.show,eps[n],0);
 }
}
/* 播客/有声书跨设备同步 v0400:同音乐 Spotify 式——服务端按账号存当前
   单集/章节+进度+播放状态,SSE+轮询推送;另一端镜像显示正在播放,
   一端播另一端暂停,点播放接管、点暂停遥控暂停。 */
const altSyncId=(()=>{try{let v=localStorage.getItem("syncDeviceId");
  if(!v){v="d"+Math.random().toString(36).slice(2,10);localStorage.setItem("syncDeviceId",v)}return v}
  catch(e){return "d"+Math.random().toString(36).slice(2,10)}})();
const altSyncDevName=/iPhone|iPad/.test(navigator.userAgent)?"手机":
  (/Macintosh|Windows|Linux/.test(navigator.userAgent)?"电脑":"其他设备");
let altSyncRev=0,altSyncRole=null,altSyncSt=null,_altSyncApply=false;
function altPosNow(){
  if(altSyncRole==="remote"&&altSyncSt){
    let p=altSyncSt.position||0;
    if(altSyncSt.playing)p+=Math.max(0,(Date.now()-altSyncSt.updatedAt)/1000)*(altSyncSt.speed||1);
    const d=altSyncSt.duration||audio.duration;
    if(isFinite(d)&&d>0)p=Math.min(p,d);
    return p;
  }
  return audio.currentTime||0;
}
function altEffPaused(){return altSyncRole==="remote"&&altSyncSt?!altSyncSt.playing:audio.paused}
function altSyncBody(extra){
  if(!cur)return null;
  const b={deviceId:altSyncId,deviceName:altSyncDevName,
    activeDevice:extra.activeDevice||(altSyncRole==="remote"&&altSyncSt?altSyncSt.activeDevice:altSyncId),
    kind:cur.kind,position:extra.position!=null?extra.position:altPosNow(),
    duration:(isFinite(audio.duration)&&audio.duration)?audio.duration:((altSyncSt&&altSyncSt.duration)||0),
    playing:extra.playing!=null?extra.playing:(altSyncRole==="remote"&&altSyncSt?!!altSyncSt.playing:!audio.paused),
    speed:audio.playbackRate||1.25,heartbeat:!!extra.heartbeat,baseRev:altSyncRev};
  if(cur.kind==="podcast"){
    b.show={id:cur.show.id,title:cur.show.title,image:cur.show.image||"",url:cur.show.url||""};
    b.ep={id:cur.ep.id,title:cur.ep.title,audio:cur.ep.audio,image:cur.ep.image||"",
      desc:(cur.ep.desc||"").slice(0,2000),date:cur.ep.date||""};
  }else{
    b.book={id:cur.book.id,title:cur.book.title,cover:cur.book.cover||""};
    b.chIndex=cur.index;b.chId=cur.ch.id;b.chTitle=cur.ch.title;
  }
  return b;
}
function altSyncPush(extra={}){
  if(_altSyncApply||!cur)return;
  const body=altSyncBody(extra);if(!body)return;
  fetch("/api/alt-sync/state",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify(body)}).then(r=>r.json()).then(j=>{
      if(j&&j.rev)altSyncRev=Math.max(altSyncRev,j.rev);
      if(j&&j.ok===false&&j.state){altSyncApply(j.state);return}
      altSyncSt=Object.assign({},body,{rev:altSyncRev,origin:altSyncId,updatedAt:Date.now()});
      altSyncRole=body.activeDevice===altSyncId?"active":"remote";
    }).catch(()=>{});
}
function altTogglePlay(){
  if(altSyncRole==="remote"&&altSyncSt){
    if(altSyncSt.playing){ /* 遥控暂停正在播的另一端 */
      altSyncSt.playing=false;altSyncSt.position=altPosNow();altSyncSt.updatedAt=Date.now();
      altSyncPush({playing:false});renderMini();syncPlayer();return;
    }
    /* 接管到本端续播 */
    altSyncRole="active";
    if(audio.readyState>=1&&Math.abs(audio.currentTime-altPosNow())>2)
      try{audio.currentTime=altPosNow()}catch(e){}
    audio.play().catch(()=>{});
    altSyncPush({activeDevice:altSyncId,playing:true});
    renderMini();syncPlayer();return;
  }
  audio.paused?audio.play().catch(()=>{}):audio.pause();
}
async function altSyncSetCur(st,pos,playIt){
  _altSyncApply=true;
  try{
    if(st.kind==="podcast"){
      const same=cur&&cur.kind==="podcast"&&cur.ep.id===st.ep.id;
      if(!same){
        const main=$("audio");if(main&&!main.paused)main.pause();
        cur={kind:"podcast",show:st.show,ep:st.ep};lastActive="alt";
        audio.src=st.ep.audio;pendingSeek=pos;
        if(audio.readyState>=1)audio.currentTime=pos;
      }else if(audio.readyState>=1&&Math.abs(audio.currentTime-pos)>2.5){
        try{audio.currentTime=pos}catch(e){}
      }
    }else{
      const same=cur&&cur.kind==="book"&&cur.book.id===st.book.id&&cur.index===st.chIndex;
      if(!same){
        if(!bkChaps[st.book.id]){
          const j=await japi("/api/books/chapters?id="+encodeURIComponent(st.book.id));
          bkChaps[st.book.id]=j;
        }
        const j=bkChaps[st.book.id],idx=Math.min(st.chIndex,j.chapters.length-1);
        const main=$("audio");if(main&&!main.paused)main.pause();
        cur={kind:"book",book:j.book,ch:j.chapters[idx],index:idx,list:j.chapters};
        lastActive="alt";
        audio.src="/api/books/stream?id="+encodeURIComponent(st.book.id)+
          "&ch="+encodeURIComponent(j.chapters[idx].id);
        pendingSeek=pos;
        if(audio.readyState>=1)audio.currentTime=pos;
      }else if(audio.readyState>=1&&Math.abs(audio.currentTime-pos)>2.5){
        try{audio.currentTime=pos}catch(e){}
      }
    }
    if(st.speed)audio.playbackRate=st.speed;
    const _ss=window.__ttSessSt;
    const _blocked=_ss&&_ss.playing&&(_ss.activeDevice!==altSyncId||
      (_ss.kind!=="podcast"&&_ss.kind!=="book"));
    if(playIt&&audio.paused&&!_blocked)await audio.play().catch(()=>{});
    if((!playIt||_blocked)&&!audio.paused)audio.pause();
  }catch(e){}
  _altSyncApply=false;
  if(player.classList.contains("show"))openPlayer();
  renderMini();syncPlayer();
}
async function altSyncApply(st,force){
  if(!st||!st.rev||st.rev<=altSyncRev)return;
  altSyncRev=st.rev;
  const prevRole=altSyncRole;
  altSyncSt=st;
  if(st.origin===altSyncId&&!force){
    altSyncRole=st.activeDevice===altSyncId?"active":"remote";return}
  const pos=(st.position||0)+(st.playing?
    Math.max(0,(Date.now()-st.updatedAt)/1000)*(st.speed||1):0);
  if(st.activeDevice===altSyncId){
    altSyncRole="active";
    await altSyncSetCur(st,pos,!!st.playing);
  }else{
    altSyncRole="remote";
    await altSyncSetCur(st,pos,false);
    if(prevRole==="active"&&st.playing)
      toast("已在"+(st.deviceName||"其他设备")+"播放");
  }
  renderMini();syncPlayer();
}
async function altSyncInit(){
  try{
    const st=await japi("/api/alt-sync/state");
    if(st&&st.rev){
      const age=Date.now()-st.updatedAt;
      if(st.activeDevice===altSyncId){
        if(st.playing&&age>15000){st.playing=false;await altSyncApply(st,true);
          altSyncPush({playing:false,position:altPosNow()});}
        else await altSyncApply(st,true);
      }else if(st.playing&&age<1800000){
        await altSyncApply(st,true);
        toast("正在"+(st.deviceName||"其他设备")+"播放");
      }else if(!st.playing&&age<86400000){
        await altSyncApply(st,true);
      }else{altSyncRev=st.rev;altSyncSt=st}
    }
  }catch(e){}
  let esRetry=500;
  const connectES=()=>{try{
    const es=new EventSource("/api/alt-sync/events");
    es.onopen=()=>{esRetry=500;poll()};
    es.onmessage=e=>{try{altSyncApply(JSON.parse(e.data))}catch(_){}};
    es.onerror=()=>{try{es.close()}catch(_){}
      setTimeout(connectES,esRetry);esRetry=Math.min(8000,esRetry*2)};
  }catch(e){setTimeout(connectES,esRetry);esRetry=Math.min(8000,esRetry*2)}};
  connectES();
  setInterval(()=>{if(altSyncRole==="active"&&!audio.paused&&cur)
    altSyncPush({heartbeat:true})},5000);
  const poll=()=>{if(document.hidden||altSyncRole==="active")return;
    japi("/api/alt-sync/state").then(st=>altSyncApply(st)).catch(()=>{})};
  setInterval(poll,6000); /* SSE为主,轮询兜底降频防发热 */
  window.addEventListener("focus",poll);
  window.addEventListener("pageshow",poll);
  document.addEventListener("visibilitychange",()=>{
    if(document.hidden)return;
    if(altSyncRole==="active"&&!audio.paused)altSyncPush({heartbeat:true});
    else poll();
  });
  setInterval(()=>{if(altSyncRole==="remote"&&altSyncSt&&altSyncSt.playing&&
    !document.hidden){renderMini();syncPlayer()}},1000);
}
/* v2700 统一会话钩子:被其他端/其他库抢占时暂停本库;镜像 pill
   点按接管播客/有声书到本端;会话远程时角色置 remote 防迟到心跳抢回 */
window.__ttAltPause=()=>{if(!audio.paused)audio.pause()};
window.__ttAltSetRemote=()=>{if(cur)altSyncRole="remote"};
window.__ttAltTakeover=async(st)=>{
  if(!(cur&&altSyncRole==="remote")){
    try{const fresh=await japi("/api/alt-sync/state");
      if(fresh&&fresh.rev){altSyncRev=0;await altSyncApply(fresh,true)}}catch(e){}
  }
  if(altSyncRole==="remote"&&altSyncSt){altTogglePlay();return}
  altSyncRole="active";audio.play().catch(()=>{});
  altSyncPush({activeDevice:altSyncId,playing:true});
};
setTimeout(()=>{altSyncInit()},1500);
async function savePrefs(kind){
 const k=kind||(cur?cur.kind:(lib==="podcast"?"podcast":"book"));
 try{await post(k==="podcast"?"/api/podcasts/prefs":"/api/books/prefs",prefsFor(k))}catch(e){}
}
async function saveProgress(){
 if(!cur)return;
 try{
  if(cur.kind==="podcast"){
   pod.progress[cur.ep.id]={showId:cur.show.id,title:cur.ep.title,showTitle:cur.show.title,
    image:curImg(),audio:cur.ep.audio,desc:cur.ep.desc||"",pos:audio.currentTime,dur:audio.duration||cur.ep.dur||0,ts:Date.now()/1000};
   await post("/api/podcasts/progress",{epId:cur.ep.id,...pod.progress[cur.ep.id]});
  }else{
   const p={chId:cur.ch.id,chTitle:cur.ch.title,chIndex:cur.index,
    pos:audio.currentTime,dur:audio.duration||0,ts:Date.now()/1000};
   const b=bk.books.find(x=>x.id===cur.book.id);if(b)b.progress=p;
   cur.book.progress=p;
   await post("/api/books/progress",{bookId:cur.book.id,...p});
  }
 }catch(e){}
}
audio.addEventListener("loadedmetadata",()=>{
 if(pendingSeek!=null&&audio.duration){audio.currentTime=Math.min(pendingSeek,Math.max(0,audio.duration-1))}
 pendingSeek=null;syncPlayer();renderMini()});
audio.addEventListener("seeked",()=>{saveProgress();syncPlayer();if(!_altSyncApply&&altSyncRole==="active")altSyncPush({})});
let lastSyncSec=-1;
audio.addEventListener("timeupdate",()=>{
 /* v1990 发热:timeupdate 约4次/秒,此前每次写进度条/时间触发
    全屏模糊层重合成;长时收听整秒刷一次足够(暂停/拖动/seek
    仍走各自事件即时 syncPlayer) */
 const sec=Math.floor(audio.currentTime);
 if(sec!==lastSyncSec){lastSyncSec=sec;syncPlayer()}
 if(++saveTick%20===0){saveProgress();renderMini()}
 if(sleepDeadline&&!audio.paused&&Date.now()>=sleepDeadline){
  sleepDeadline=0;audio.pause();toast("睡眠定时到，已暂停");saveProgress()}
});
audio.addEventListener("play",()=>{lastActive="alt";const m=$("audio");if(m&&!m.paused)m.pause();syncPlayer();renderMini();if(!_altSyncApply){altSyncRole="active";altSyncPush({activeDevice:altSyncId,playing:true})}});
/* 音乐开始播:暂停播客/有声书,迷你窗切回音乐,只留一个 */
(function(){const m=$("audio");if(!m)return;
 m.addEventListener("play",()=>{lastActive="music";if(cur&&!audio.paused)audio.pause();renderMini()});
 m.addEventListener("pause",()=>renderMini())})();
audio.addEventListener("pause",()=>{saveProgress();syncPlayer();renderMini();if(!_altSyncApply&&altSyncRole==="active")altSyncPush({playing:false})});
audio.addEventListener("ended",()=>{
 saveProgress();
 if(sleepEnd){toast(cur&&cur.kind==="podcast"?"本集结束，已暂停":"本讲结束，已暂停");return}
 if(cur&&cur.kind==="book"&&(bk.prefs||{}).autoNext!==false)step(1);
 else if(cur&&cur.kind==="podcast")step(1);
});
document.addEventListener("visibilitychange",()=>{if(document.hidden)saveProgress()});
window.addEventListener("pagehide",()=>saveProgress());

/* ---- 键盘快捷键按当前库 v20261230-1850 (koh) ----
   此前空格/方向键等只绑音乐:播着有声书按空格想暂停,结果音乐响了。
   现在 capture 阶段先判当前库:播客/有声书正在播,或正看着播客/有声书库
   且当前集/讲属于该库 -> 快捷键控制播客/有声书并拦下,不让音乐处理;
   在音乐库(且播客/有声书没在播)则不拦,音乐快捷键原样。
   键位同音乐习惯:空格播放/暂停,←后退15秒,→快进30秒(长时收听步长),
   ↑↓音量,M静音,N/P下一集/讲·上一集/讲,S倍速循环,Esc关弹层/播放页。
   F/Q/L 是音乐专属(收藏/队列/歌词),在播客/有声书库拦下不误触音乐。 */
document.addEventListener("keydown",e=>{
 const ed=e.target.closest&&e.target.closest('textarea,select,[contenteditable="true"]')||
  (e.target.tagName==="INPUT"&&!/^(range|checkbox|radio|button)$/.test(e.target.type));
 if(ed)return;
 const altPlaying=!!cur&&!audio.paused;
 const inAltLib=lib!=="music";
 if(!altPlaying&&!inAltLib)return; /* 音乐库:交给音乐处理 */
 const k=e.key.length===1?e.key.toLowerCase():e.key;
 const isTransport=[" ","ArrowLeft","ArrowRight","ArrowUp","ArrowDown","m","n","p","s","f","q","l"].includes(k)||e.code==="Space";
 if(k==="Escape"){
  if(altSheetKind){e.preventDefault();e.stopPropagation();altSheetKind="";if(player.classList.contains("show"))openPlayer()}
  else if(player.classList.contains("show")){e.preventDefault();e.stopPropagation();closePlayer()}
  return}
 if((k==="/"&&!e.ctrlKey&&!e.metaKey&&!e.altKey)||((e.ctrlKey||e.metaKey)&&k==="k")){
  if(inAltLib){const inp=document.querySelector("[data-alt-search]");
   e.preventDefault();e.stopPropagation();if(inp)inp.focus()}
  return}
 if(e.ctrlKey||e.metaKey||e.altKey||!isTransport)return;
 /* 在播客/有声书库但还没播过该库内容、音乐却在响:空格等先暂停音乐 */
 const m=$("audio");
 if(!altPlaying&&inAltLib&&(!cur||cur.kind!==lib)&&m&&!m.paused&&m.src)return;
 e.preventDefault();e.stopPropagation();
 if(!cur||(!altPlaying&&inAltLib&&cur.kind!==lib)){
  if(!e.repeat)toast(lib==="book"?"先点一讲播放":"先点一集播放");return}
 if(k===" "||e.code==="Space"){
  if(!e.repeat){altTogglePlay();syncPlayer();renderMini()}
  return}
 if(k==="ArrowLeft"||k==="ArrowRight"){
  const d=k==="ArrowLeft"?-15:30;
  let t=Math.max(0,(audio.currentTime||0)+d);
  if(isFinite(audio.duration)&&audio.duration>0)t=Math.min(t,Math.max(0,audio.duration-0.5));
  try{audio.currentTime=t}catch(_){}
  syncPlayer();saveProgress();return}
 if(k==="ArrowUp"||k==="ArrowDown"){
  const v=Math.max(0,Math.min(1,(audio.volume||0)+(k==="ArrowUp"?0.1:-0.1)));
  try{audio.volume=v}catch(_){}
  toast("音量 "+Math.round(v*100)+"%");return}
 if(e.repeat)return;
 if(k==="m"){audio.muted=!audio.muted;
  toast(audio.muted?"已静音":"音量 "+Math.round((audio.volume||0)*100)+"%");return}
 if(k==="n"){step(1);return}
 if(k==="p"){step(-1);return}
 if(k==="s"){const speeds=[0.8,1,1.25,1.5,1.75,2,2.5,3];
  const i=speeds.findIndex(v=>Math.abs(v-audio.playbackRate)<0.01);
  audio.playbackRate=speeds[(i+1)%speeds.length];
  prefs().speed=audio.playbackRate;savePrefs(cur.kind);
  toast("倍速 "+audio.playbackRate+"×");
  if(player.classList.contains("show"))openPlayer();return}
 /* f/q/l 在播客/有声书库不做事(已拦下,不会误触音乐收藏/队列/歌词) */
},true);

/* v0300 长按/右键订阅封面取消订阅(三端) */
let altLpTimer=0,altLpFired=0;
function altUnsubAsk(id){const s=pod.subs.find(x=>x.id===id);if(!s)return;
 const b=document.createElement("button");b.dataset.unsub=id;
 b.style.display="none";altLib.appendChild(b);b.click();b.remove()}
altLib.addEventListener("contextmenu",e=>{const tile=e.target.closest("[data-show]");
 if(tile&&pod.subs.some(x=>x.id===tile.dataset.show)){e.preventDefault();altUnsubAsk(tile.dataset.show)}});
altLib.addEventListener("pointerdown",e=>{const tile=e.target.closest("[data-show]");
 if(!tile||e.pointerType==="mouse")return;
 clearTimeout(altLpTimer);
 altLpTimer=setTimeout(()=>{altLpFired=Date.now();altUnsubAsk(tile.dataset.show)},560)});
["pointerup","pointercancel","pointermove"].forEach(ev=>
 altLib.addEventListener(ev,()=>clearTimeout(altLpTimer),{passive:true}));
/* ---- clicks ---- */
altLib.addEventListener("click",async e=>{
 const t=e.target;
 if(t.closest("[data-alt-back]")){if(altRestoreNav())return;view=(prevView&&prevView!==view)?prevView:(lib==="book"?"shelf":"home");altLib.scrollTop=0;render();return}
 if(t.closest("[data-retry-lib]")){libLoaded[lib]=false;switchLib(lib);return}
 if(t.closest("[data-ep-more]")){const j=podEps[detail];
  if(j&&j.hasMore){t.closest("[data-ep-more]").textContent="加载中…";
   try{const n=await japi(podPageUrl(j,j.episodes.length));
    j.episodes=j.episodes.concat(n.episodes);j.total=n.total;j.hasMore=n.hasMore;
    podLsSet(detail,{show:j.show,episodes:j.episodes.slice(0,100),total:j.total,hasMore:j.hasMore});
   }catch(e){toast(e.message)}}
  epLimit+=100;render(true);return}
 if(t.closest("[data-ep-order]")){pod.prefs=pod.prefs||{};
  pod.prefs.epOrder=pod.prefs.epOrder==="asc"?"desc":"asc";epLimit=100;
  savePrefs("podcast");
  const j0=podEps[detail];
  if(j0){try{const n=await japi(podPageUrl(j0,0));podEps[detail]=n;
   podLsSet(detail,{show:n.show,episodes:n.episodes,total:n.total,hasMore:n.hasMore})}catch(e){}}
  render(true);return}
 if(t.closest("[data-chap-prev]")){chapStart=Math.max(0,chapStart-200);chapLimit+=200;render(true);return}
 if(t.closest("[data-chap-jump]")){const j=bkChaps[detail],p=j.book.progress||{};
  chapStart=Math.max(0,(p.chIndex||0)-20);chapLimit=200;render();return}
 const go=t.closest("[data-goto]");
 if(go){altNavStack=[];view=go.dataset.goto;altLib.scrollTop=0;render();return}
 const lat=t.closest("[data-latest]");
 if(lat&&latestCache){const {show,ep}=latestCache[Number(lat.dataset.latest)];
  const p=(pod.progress||{})[ep.id];
  playEpisode(show,ep,p&&p.pos>5&&(!p.dur||p.pos<p.dur-20)?p.pos:0);return}
 const mk=t.closest("[data-mark]");
 if(mk){const list=(prefs().bookmarks||[]).filter(b=>b.kind===lib).slice().sort((a,b)=>(b.ts||0)-(a.ts||0));
  const b=list[Number(mk.dataset.mark)];if(!b)return;
  if(b.kind==="book"&&b.bookId){
   if(!bkChaps[b.bookId])await openBook(b.bookId);
   const chs=(bkChaps[b.bookId]||{}).chapters||[];
   const idx=Math.max(0,chs.findIndex(c=>c.id===b.id));
   playChapter(b.bookId,idx,b.pos||0);
  }else if(b.audio){
   playEpisode({id:b.showId,title:b.showTitle||"",image:b.image},
    {id:b.id,title:b.title,audio:b.audio,image:b.image,desc:b.desc||""},b.pos||0);
  }else{
   const p=(pod.progress||{})[b.id];
   if(p)playEpisode({id:p.showId,title:p.showTitle,image:p.image},
    {id:b.id,title:b.title,audio:p.audio,image:p.image,desc:p.desc||""},b.pos||0);
   else toast("这条旧书签缺音频信息，打开对应节目再点一次");
  }return}
 const cont=t.closest("[data-cont]");
 if(cont){const p=pod.progress[cont.dataset.cont];
  const show=pod.subs.find(s=>s.id===p.showId)||{id:p.showId,title:p.showTitle,image:p.image};
  playEpisode(show,{id:cont.dataset.cont,title:p.title,audio:p.audio,image:p.image,dur:p.dur,desc:p.desc||""},p.pos);return}
 const hot=t.closest("[data-hot]");
 if(hot&&!t.closest("[data-sub-url]")){openPreview(hot.dataset.hot);return}
 const show=t.closest("[data-show]");if(show&&!t.closest("[data-unsub],[data-refresh]")){if(Date.now()-altLpFired<700)return;openShow(show.dataset.show);return}
 const ep=t.closest("[data-ep]");
 if(ep){const j=podEps[detail],item=j.episodes[Number(ep.dataset.ep)];
  if(cur&&cur.kind==="podcast"&&cur.ep.id===item.id){openPlayer();return}
  const p=(pod.progress||{})[item.id];
  playEpisode(j.show,item,p&&p.pos>5&&(!p.dur||p.pos<p.dur-20)?p.pos:0);return}
 const ref=t.closest("[data-refresh]");
 if(ref){try{const cur0=podEps[ref.dataset.refresh];
   const j=pod.subs.some(x=>x.id===ref.dataset.refresh)
    ?await japi("/api/podcasts/episodes?id="+ref.dataset.refresh+"&refresh=1")
    :await japi("/api/podcasts/preview?refresh=1&url="+encodeURIComponent((cur0&&cur0.show.url)||""));
   podEps[ref.dataset.refresh]=j;latestCache=null;render(true);toast("已刷新")}catch(err){toast(err.message)}return}
 const bookCont=t.closest("[data-book-cont]");
 if(bookCont){if(bkChaps[bookCont.dataset.bookCont]){
   const b=bk.books.find(x=>x.id===bookCont.dataset.bookCont),p=b&&b.progress;
   playChapter(bookCont.dataset.bookCont,p?p.chIndex||0:0,p?p.pos:0);
  }else openBook(bookCont.dataset.bookCont,true);return}
 const book=t.closest("[data-book]");if(book){openBook(book.dataset.book);return}
 const ch=t.closest("[data-ch]");
 if(ch){const n=Number(ch.dataset.ch);
  if(cur&&cur.kind==="book"&&cur.book.id===detail&&cur.index===n){openPlayer();return}
  playChapter(detail,n,0);return}
 if(t.id==="chapMore"){chapLimit+=200;render(true);return}
 const sub=t.closest("[data-sub-url]");
 if(sub){sub.disabled=true;sub.textContent="订阅中…";
  try{const j=await post("/api/podcasts/subscribe",{url:sub.dataset.subUrl});
   pod=await japi("/api/podcasts");latestCache=null;
   toast("已订阅「"+j.show.title+"」"+j.count+" 集");render(true);
  }catch(err){toast(err.message);sub.disabled=false;sub.textContent="订阅"}return}
 const unsub=t.closest("[data-unsub]");
 if(unsub){const s=pod.subs.find(x=>x.id===unsub.dataset.unsub);
  if(!confirm("取消订阅「"+(s?s.title:"这个节目")+"」？收听进度和书签会保留，重新订阅可继续听。"))return;
  await post("/api/podcasts/unsubscribe",{id:unsub.dataset.unsub});
  pod=await japi("/api/podcasts");latestCache=null;toast("已取消订阅");render(true);return}
 if(t.id==="rssAdd"){
  const url=$("rssUrl").value.trim();if(!url){toast("先粘贴 RSS 链接");return}
  t.disabled=true;t.textContent="添加中…";
  try{const j=await post("/api/podcasts/subscribe",{url});
   pod=await japi("/api/podcasts");latestCache=null;toast("已订阅「"+j.show.title+"」");render(true);
  }catch(err){toast(err.message);t.disabled=false;t.textContent="添加订阅"}return}
 const hide=t.closest("[data-hide-book]");
 if(hide){const id=hide.dataset.hideBook,on=!(bk.hidden||[]).includes(id);
  await post("/api/books/hidden",{bookId:id,hidden:on});
  bk.hidden=on?[...(bk.hidden||[]),id]:(bk.hidden||[]).filter(x=>x!==id);render(true);return}
 const pref=t.closest("[data-pref]");
 if(pref){const [kind,key,v]=pref.dataset.pref.split(":");
  const target=kind==="pod"?pod.prefs:bk.prefs;
  target[key]=key==="autoNext"?v==="1":(v==="end"?"end":Number(v));
  if(key==="sleep"&&cur&&cur.kind===(kind==="pod"?"podcast":"book"))
   setSleep(target.sleep);
  else savePrefs(kind==="pod"?"podcast":"book");
  if(cur&&cur.kind===(kind==="pod"?"podcast":"book"))applyPrefs();
  render(true);return}
 const foldersSave=t.closest("[data-src-folders-save]");
 if(foldersSave){
  const id=foldersSave.dataset.srcFoldersSave;
  const ta=document.querySelector(`[data-src-folders="${id}"]`);
  const folders=ta.value.split("\n").map(x=>x.trim()).filter(Boolean).map(line=>{
   const [subpath,cat]=line.split("=");return{subpath:(subpath||"").trim(),cat:(cat||"").trim()}});
  await saveSourceCategory(id,"mixed",folders);return}
});
let searchTimer=0;
altLib.addEventListener("input",e=>{
 const inp=e.target.closest&&e.target.closest("[data-alt-search]");
 if(!inp)return;
 clearTimeout(searchTimer);
 searchTimer=setTimeout(async()=>{
  searchQ=inp.value;epLimit=100;
  const j0=podEps[detail];
  if(j0&&view==="show"){try{const n=await japi(podPageUrl(j0,0));podEps[detail]=n}catch(e){}}
  render(true);
  const n=document.querySelector("[data-alt-search]");
  if(n){n.focus();n.setSelectionRange(n.value.length,n.value.length)}
 },180);
});
altLib.addEventListener("keydown",e=>{
 if(e.key==="Enter"&&e.target.id==="rssUrl"){e.preventDefault();const b=$("rssAdd");if(b)b.click()}
});
altLib.addEventListener("change",async e=>{
 const sel=e.target.closest("[data-src-cat]");
 if(sel)await saveSourceCategory(sel.dataset.srcCat,sel.value,null);
});
async function saveSourceCategory(id,category,folders){
 const s=(sourcesCache&&sourcesCache.sources||[]).find(x=>x.id===id);
 if(!s)return;
 try{
  await post("/api/sources/save",{...s,category,folders:folders||s.folders||[]});
  toast("归类已保存，正在重新扫描");
  sourcesCache=await japi("/api/sources");render();
 }catch(err){toast(err.message)}
}

/* account menu entries */
function injectMenu(){
 const menu=$("menu");if(!menu||$("mPodSubs"))return;
 const mk=(id,label,fn)=>{const b=document.createElement("button");b.id=id;
  b.innerHTML=`<svg class="ico" viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 9 9h-2a7 7 0 1 1-7-7V3Zm-1 6 6 3-6 3z"/></svg>${label}`;
  b.onclick=()=>{menu.classList.remove("show");fn()};
  const logout=$("mLogout");menu.insertBefore(b,logout);return b};
 mk("mPodSubs","播客订阅管理",async()=>{await switchLib("podcast");view="settings";render()});
 mk("mBookSet","有声书设置",async()=>{await switchLib("book");view="settings";render()});

}
let bootBusy=false;
const bootObs=new MutationObserver(()=>{
 if(bootBusy)return;bootBusy=true;
 try{bindSwitchers();injectMenu()}finally{bootBusy=false}
 if($("mPodSubs")&&document.querySelector("#topbar h1")?.dataset.libBound)bootObs.disconnect();
});
bootObs.observe(document.body,{childList:true,subtree:true});
bindSwitchers();injectMenu();
const _bsIv=setInterval(()=>{bindSwitchers();if(document.querySelector('#topbar h1')?.dataset.libBound)clearInterval(_bsIv)},2000);
/* v1880 空闲预取书架+封面,第一次切有声书也秒开(只读接口,失败静默) */
setTimeout(()=>{if(libLoaded.book&&bk.books.length){bk.books.forEach(b=>{if(b.cover){const i=new Image();i.src=b.cover}});return}
 japi("/api/books").then(j=>{bk=j;libLoaded.book=true;saveBkCache();
  (bk.books||[]).forEach(b=>{if(b.cover){const i=new Image();i.src=b.cover}});
 }).catch(()=>{})},2500);
setInterval(()=>{
 if(cur&&mini.classList.contains("show")&&!audio.paused)renderMini();
 if(sleepDeadline&&player.classList.contains("show")){
  const lab=player.querySelector('[data-tool="sleep"] span');
  if(lab)lab.textContent="睡眠 "+fmt(Math.max(0,(sleepDeadline-Date.now())/1000));
 }
},1000);
})();
