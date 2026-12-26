/**
 * Lostvayne's look. One bold thing: the dragon. Everything else is quiet and cut on
 * the same slant as its blades. Type is Bahnschrift, which every Windows 10 and 11 PC
 * already has, so nothing is fetched from the internet.
 */
export const CSS = `
.jv{--void:#07050c;--char:#160a1e;--bone:#f8e9e2;--ash:#cbb4cf;--molten:color-mix(in srgb,var(--acc) 45%,#ffb35c);
  --line:color-mix(in srgb,var(--acc) 34%,transparent);--veil:color-mix(in srgb,var(--acc) 9%,transparent);
  --ink:color-mix(in srgb,var(--acc) 82%,#fff);--icon-back:var(--void);
  --display:Bahnschrift,"DIN Alternate","Roboto Condensed","Segoe UI",sans-serif;
  --out:cubic-bezier(.16,1,.3,1);--cut:14px;
  position:fixed;inset:0;display:flex;flex-direction:column;overflow:hidden;isolation:isolate;color:var(--bone);background:var(--void);
  font:16px/1.55 "Segoe UI Variable Text","Segoe UI",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
.jv *{box-sizing:border-box}
.jv button{font:inherit;color:inherit}

/* the heat behind it, which rises and falls with what it is doing */
.lv-scene{position:absolute;inset:0;z-index:-2;overflow:hidden}
.lv-scene>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 100%}
.lv-scene .lv-night{inset:-3%;width:106%;height:106%;animation:lv-drift 60s ease-in-out infinite alternate}
/* the figure of the sin that is on (Figure.tsx). It stands on the lower edge, behind the panel of the PC */
.lv-figure{position:absolute;right:clamp(0px,2.5vw,60px);bottom:-8%;height:97%;animation:lv-stand .9s var(--out) both}
.lv-figure:where(.lv-figure-envy,.lv-figure-lust,.lv-figure-gluttony){right:clamp(30px,6vw,130px);bottom:-9%;height:95%}
.lv-figure:where(.lv-figure-greed,.lv-figure-sloth){right:clamp(10px,3.5vw,90px);bottom:-9%;height:95%}
@media (min-width:1600px){.lv-figure{right:-3.5vw}.lv-figure:where(.lv-figure-envy,.lv-figure-greed,.lv-figure-sloth,.lv-figure-lust,.lv-figure-gluttony){right:3vw}}
.lv-figure canvas{position:absolute;left:var(--room);top:-12.5%;width:125%;height:125%}
.lv-figure img{width:100%;height:100%;object-fit:contain}
@keyframes lv-stand{from{translate:26px 0}}
.lv-shade{position:absolute;inset:0;background:linear-gradient(90deg,rgba(7,5,12,.78),rgba(7,5,12,.24) 30%,transparent 46%),linear-gradient(0deg,rgba(7,5,12,.94) 3%,rgba(7,5,12,.42) 20%,transparent 38%),linear-gradient(180deg,rgba(7,5,12,.72),transparent 20%)}
@keyframes lv-drift{from{transform:translateX(-1.4%)}to{transform:translateX(1.4%) scale(1.02)}}
/* lettering that slides behind the dragon */
.lv-type{position:absolute;left:-12%;right:-12%;top:50%;transform:translateY(-52%) rotate(-7deg);opacity:.62;transition:opacity .6s}
.lv-type p{display:flex;width:max-content;margin:0;font:800 clamp(84px,17.5vh,190px)/.94 Bahnschrift,"Arial Narrow",Impact,sans-serif;font-stretch:condensed;letter-spacing:-.02em;white-space:nowrap;animation:lv-slide 90s linear infinite}
.lv-type p.slow{animation-duration:130s;animation-direction:reverse}
.lv-type span{padding-right:.28em;color:transparent;-webkit-text-stroke:1.6px color-mix(in srgb,var(--night) 46%,transparent)}
.lv-type .full{color:color-mix(in srgb,var(--night) 22%,transparent);-webkit-text-stroke:0}
.jv-thinking .lv-type,.jv-speaking .lv-type{opacity:1}
@keyframes lv-slide{to{transform:translateX(-50%)}}
/* a page from the manga: ink on paper in the colour of the mode, the panels slam in one after the other */
.jv-log-body:has(.lv-start){padding-top:4px;mask-image:none}
.lv-page{position:relative;margin:0 0 14px;height:clamp(140px,27vh,330px);max-width:348px}
.lv-page span{position:absolute;overflow:hidden;background:linear-gradient(118deg,color-mix(in srgb,var(--acc) 34%,#fff1e2),color-mix(in srgb,var(--acc) 82%,#fff) 46%,color-mix(in srgb,var(--acc) 64%,#1a0508));animation:lv-slam .55s calc(.15s + var(--n)*.16s) cubic-bezier(.2,1.2,.3,1) both}
.lv-page .eyes{--n:0;left:0;right:0;top:0;height:29%;clip-path:polygon(0 0,100% 0,97.5% 78%,0 100%)}
.lv-page .bust{--n:1;left:0;top:26%;width:62%;bottom:0;clip-path:polygon(0 7.5%,100% 0,86% 100%,0 100%)}
.lv-page .blade{--n:2;right:0;top:23.500%;width:45.5%;bottom:0;clip-path:polygon(25% 3.500%,95.5% 0,88% 100%,4% 100%)}
.lv-page img{display:block;width:100%;height:100%;object-fit:cover;mix-blend-mode:multiply;animation:lv-pan 16s ease-in-out infinite alternate}
.lv-page .eyes img{object-position:50% 45%;animation-name:lv-stare}
.lv-page .bust img{object-position:50% 30%}
.lv-page .blade img{animation-direction:alternate-reverse}
.lv-page figcaption{position:absolute;left:0;bottom:0;padding:3px 26px 4px 11px;font:600 14.5px/1.25 var(--display);color:var(--bone);background:#07050c;clip-path:polygon(0 0,100% 0,calc(100% - 13px) 100%,0 100%);animation:lv-fade .5s .75s both}
@keyframes lv-slam{from{opacity:0;transform:translateX(calc((var(--n) - 1)*46px)) scale(1.25)}}
@keyframes lv-pan{from{transform:scale(1.02)}to{transform:scale(1.13) translateY(-1.5%)}}
@keyframes lv-stare{from{transform:scale(1.03) translateX(-1%)}to{transform:scale(1.1) translateX(1.5%)}}
/* the seven seals: modes */
.lv-seals{display:flex;gap:2px;margin:0 16px 0 0}
.lv-seals button{position:relative;display:grid;place-items:center;width:34px;height:40px;padding:0;border:0;background:none;cursor:pointer}
.lv-seals button::before{content:"";position:absolute;inset:4px 1px;border-radius:50%;background:rgba(7,5,12,.78);box-shadow:inset 0 0 0 1px rgba(150,96,210,.55);transition:box-shadow .25s,transform .35s var(--out)}
.lv-seals svg{position:relative;width:23px;height:23px;fill:#a487cc;transition:fill .25s,transform .35s var(--out)}
.lv-seals button:hover::before,.lv-seals button:focus-visible::before{box-shadow:inset 0 0 0 2px var(--sin),0 0 12px color-mix(in srgb,var(--sin) 50%,transparent);transform:scale(1.12)}
.lv-seals button:hover svg{fill:var(--sin);transform:scale(1.12)}
.lv-seals [aria-checked=true]::before{background:color-mix(in srgb,var(--sin) 26%,#0a0510);box-shadow:inset 0 0 0 2px var(--sin),0 0 16px color-mix(in srgb,var(--sin) 75%,transparent)}
.lv-seals [aria-checked=true] svg{fill:#fff1dc}
.lv-tip{position:absolute;top:calc(100% + 6px);right:50%;z-index:12;width:max-content;max-width:230px;padding:9px 14px 10px;transform:translateX(50%);background:#07050c;border-top:2px solid var(--sin);font:400 14px/1.35 "Segoe UI",sans-serif;text-align:left;opacity:0;visibility:hidden;transition:opacity .15s;pointer-events:none}
.lv-tip b{display:block;font:600 17px/1.2 var(--display);color:var(--sin)}
.lv-tip i{display:block;font-style:normal;color:var(--ash)}
.lv-seals button:hover .lv-tip,.lv-seals button:focus-visible .lv-tip{opacity:1;visibility:visible}
.lv-mode-list{display:grid;gap:4px}
.lv-mode-list button{display:flex;align-items:center;gap:12px;min-height:50px;padding:5px 12px;border:0;border-left:3px solid transparent;background:rgba(255,255,255,.03);text-align:left;cursor:pointer;color:var(--bone)}
.lv-mode-list button:hover{background:color-mix(in srgb,var(--sin) 14%,transparent)}
.lv-mode-list [aria-pressed=true]{border-left-color:var(--sin);background:color-mix(in srgb,var(--sin) 20%,transparent)}
.lv-mode-list svg{flex:none;width:28px;height:28px;fill:var(--sin)}
.lv-mode-list b{display:block;font:600 16px/1.2 var(--display)}
.lv-mode-list small{font-size:13.5px;color:var(--ash)}
.lv-mode-now{margin:14px 0 2px;font:600 17px/1.3 var(--display);color:var(--bone)}
.lv-modes .lv-row{flex-direction:row;align-items:center;justify-content:space-between}
.lv-modes input[type=color]{width:72px;height:38px;padding:3px;border:1px solid var(--line);border-radius:3px;background:#1a0f22;cursor:pointer}
.lv-modes textarea{padding:10px 12px;border:1px solid var(--line);border-radius:3px;background:#1a0f22;color:var(--bone);font:inherit;font-size:15px;resize:vertical}
/* a panel that cuts across */
.lv-cut{position:absolute;left:-4%;right:-4%;top:32%;height:34%;z-index:6;overflow:hidden;pointer-events:none;background:#07050c;-webkit-mask:url(/scene/brush.webp) 50% 50%/100% 100%;mask:url(/scene/brush.webp) 50% 50%/100% 100%;animation:lv-cutin 1.15s cubic-bezier(.2,.9,.2,1) both}
.lv-cut img{width:100%;height:100%;object-fit:cover;object-position:50% 46%;animation:lv-push 1.15s linear both}
.lv-cut-strike img{object-position:50% 30%}
.lv-cut-mode{background:color-mix(in srgb,var(--acc) 60%,#12061c)}
.lv-cut-mode img{mix-blend-mode:multiply;opacity:.85}
.lv-cut-mode svg{position:absolute;left:12%;top:50%;height:78%;transform:translateY(-50%) rotate(-6deg);fill:#07050c;filter:drop-shadow(0 0 1px var(--bone))}
.lv-cut small{display:block;font:600 .34em/1.1 var(--display);-webkit-text-stroke:0;letter-spacing:0}
.lv-cut b{position:absolute;right:9%;bottom:24%;font:800 clamp(44px,9.5vh,104px)/1 Bahnschrift,Impact,sans-serif;font-stretch:condensed;color:var(--bone);-webkit-text-stroke:2px #07050c;paint-order:stroke;transform:rotate(-4deg)}
@keyframes lv-cutin{0%{transform:translateX(-104%)}22%{transform:none}74%{transform:none;opacity:1}100%{transform:translateX(60%);opacity:0}}
@keyframes lv-push{from{transform:scale(1.18) translateX(3%)}to{transform:scale(1.04)}}
.lv-sky{position:absolute;inset:0;width:100%;height:100%;z-index:-1;pointer-events:none}
.lv-heat{position:absolute;inset:0;z-index:-1;pointer-events:none;opacity:.55;transition:opacity 1.2s var(--out);
  background:radial-gradient(circle at 50% 46%,color-mix(in srgb,var(--acc) 34%,transparent) 0%,color-mix(in srgb,var(--acc) 12%,transparent) 20%,transparent 42%)}
.jv-listening .lv-heat{opacity:.8}
.jv-thinking .lv-heat{opacity:.95}
.jv-speaking .lv-heat{opacity:1}
.jv-link-off .lv-heat,.jv-link-waking .lv-heat{opacity:.12}
.jv-link-off .jv-status,.jv-link-waking .jv-status{color:var(--bone)}

/* top */
.jv-top{position:relative;z-index:5;display:flex;justify-content:space-between;align-items:center;gap:24px;padding:20px 28px 8px}
.lv-word{position:relative;width:min(318px,62vw);margin-top:-6px}
.lv-word svg{display:block;width:100%;height:auto;overflow:visible;fill:var(--acc)}
.lv-word .glow{position:absolute;inset:0;z-index:-1;filter:blur(7px);opacity:.42;will-change:opacity;animation:lv-heatup 5.200s ease-in-out infinite}
.jv-thinking .lv-word .glow,.jv-speaking .lv-word .glow{animation-duration:1.500s}
.lv-word .edge{fill:color-mix(in srgb,var(--acc) 30%,#fff3e6);transform-origin:0 0;animation:lv-draw .7s cubic-bezier(.7,0,.1,1) both}
.lv-word .glint{fill:none;stroke:#fff;stroke-width:3.500;stroke-linecap:round;stroke-dasharray:70 1200;stroke-dashoffset:80;filter:drop-shadow(0 0 4px var(--molten));animation:lv-run-edge 7s 1.200s ease-in infinite}
.lv-word .shine{animation:lv-shine 7s 1.500s ease-in-out infinite}
.lv-word i{position:absolute;bottom:14%;width:4px;height:4px;background:var(--molten);opacity:0;will-change:transform,opacity;animation:lv-spark 4.600s calc(1.4s + var(--i)*.93s) ease-out infinite}
.jv-link-off .lv-word :is(.glint,.shine,i),.jv-link-off .lv-word .glow{animation:none}
@keyframes lv-heatup{50%{opacity:.85}}
@keyframes lv-draw{from{transform:scaleX(0)}}
@keyframes lv-run-edge{0%{stroke-dashoffset:80}16%,100%{stroke-dashoffset:-1010}}
@keyframes lv-shine{0%{transform:skewX(-18deg) translateX(0)}20%,100%{transform:skewX(-18deg) translateX(980px)}}
@keyframes lv-spark{0%{opacity:0;transform:rotate(45deg)}12%{opacity:1}70%,100%{opacity:0;transform:translate(9px,-44px) rotate(200deg) scale(.3)}}
.lv-sin{margin:5px 0 0 3px;font:400 15px/1 var(--display);color:var(--ash);animation:lv-fade .8s .9s ease-out both}
.lv-letter{animation:lv-rise .75s var(--out) both;animation-delay:calc(.38s + var(--i)*62ms)}
.lv-ring{transform-box:fill-box;transform-origin:center;animation:lv-curl 1.5s var(--out) both}
.lv-ring circle{fill:#ffdca8;opacity:.35;transition:opacity .4s}
.jv-listening .lv-ring circle{opacity:1}
.jv-thinking .lv-ring circle,.jv-speaking .lv-ring circle{animation:lv-run 1.1s linear infinite;animation-delay:calc(var(--k)*100ms - 1.1s)}
.jv-top-right{display:flex;align-items:center;gap:4px}
.jv-clock{display:flex;align-items:baseline;gap:12px;margin-right:16px;font-family:var(--display)}
.jv-clock span{font-size:32px;font-weight:300;line-height:1;font-variant-numeric:tabular-nums}
.jv-clock small{font-size:15px;color:var(--ash)}
.jv-icon{position:relative;display:grid;place-items:center;width:46px;height:46px;padding:0;border:0;background:none;color:var(--bone);cursor:pointer;transition:color .2s}
.jv-icon::before{content:"";position:absolute;inset:3px 0;z-index:-1;background:color-mix(in srgb,var(--acc) 24%,transparent);clip-path:polygon(24% 0,100% 0,76% 100%,0 100%);opacity:0;transform:scaleX(.6);transition:opacity .2s,transform .35s var(--out)}
.jv-icon:hover:not(:disabled)::before,.jv-icon:focus-visible::before{opacity:1;transform:none}
.jv-icon:disabled{opacity:.38;cursor:default}
.jv :is(button,input,select,a):focus-visible{outline:2px solid var(--molten);outline-offset:2px}

/* icons act out what they do */
.lv-i{overflow:visible}
.lv-i path{transition:transform .35s var(--out)}
.lv-i-log path{transform-origin:9px 12px}
button:hover .lv-i-log .a{transform:scaleX(.62)}
button:hover .lv-i-log .b{transform:scaleX(1.25)}
button:hover .lv-i-log .c{transform:scaleX(.8)}
button:hover .lv-i-tune .a{transform:translateX(-7px)}
button:hover .lv-i-tune .b{transform:translateX(7px)}
button:hover .lv-i-close path{transform:rotate(90deg);transform-origin:12px 12px}
button:hover:not(:disabled) .lv-i-send path{transform:translateX(3px)}
.on .lv-i-mic .a{animation:lv-hear 1.1s ease-in-out infinite;transform-origin:12px 9.5px}
.lv-i-stop path{animation:lv-hear 1.4s ease-in-out infinite;transform-origin:center}

/* the stage */
.jv-stage{flex:1;min-height:0;display:grid;grid-template-columns:minmax(250px,1fr) minmax(0,min(calc(100vh - 292px),44vw)) minmax(230px,1fr);gap:28px;padding:0 28px 26px}
.jv-core-wrap{grid-column:2;align-self:end;display:flex;flex-direction:column;align-items:center}
.jv-core{position:relative;width:100%;aspect-ratio:1;padding:0;border:0;border-radius:50%;background:none;cursor:pointer}
.jv-canvas{position:absolute;inset:-22%;width:144%;height:144%;pointer-events:none}
.jv-canvas.flat{inset:0;width:100%;height:100%}
.jv-status{position:relative;margin-top:4px;font:600 24px/1.2 var(--display);color:var(--ink);transition:color .4s}
.jv-status span{display:inline-block;animation:lv-say .45s var(--out)}
.jv-status .lv-counter{color:var(--bone);animation:lv-strike .5s var(--out)}
.jv-live{position:relative;min-height:1.6em;max-width:min(520px,86vw);margin:4px 0 0;text-align:center;color:var(--ash)}
.jv-live q{color:var(--bone);font-size:18px}

/* what was said: words, not boxes. Older lines fade into the dark */
.jv-log{grid-column:1;grid-row:1;display:flex;flex-direction:column;min-height:0;padding:10px 0 4px}
.jv-log-body{flex:1;min-height:0;overflow-y:auto;display:flex;flex-direction:column;gap:16px;padding:44px 14px 6px 0;scrollbar-width:thin;scrollbar-color:var(--line) transparent;
  mask-image:linear-gradient(transparent 0,#000 64px)}
.jv-log-body>:first-child{margin-top:auto}
.jv-line{margin:0;max-width:62ch;overflow-wrap:anywhere;animation:lv-say .5s var(--out)}
.jv-line b{display:block;font:600 14px/1.5 var(--display);color:var(--ash)}
.jv-ultron{font-size:17px}
.jv-ultron b{color:var(--ink)}
.jv-user{color:#dcc6be}
.jv-system{font-size:14px;color:var(--ash)}
.jv-system b{display:none}
.jv-dots{display:inline-flex;gap:7px;padding:6px 2px}
.jv-dots i{width:7px;height:7px;background:var(--acc);transform:rotate(45deg);animation:lv-dot 1s ease-in-out infinite}
.jv-dots i:nth-child(2){animation-delay:.14s}
.jv-dots i:nth-child(3){animation-delay:.28s}
.lv-start h2{margin:0 0 4px;font:600 25px/1.2 var(--display);text-wrap:balance}
.lv-start p{margin:0 0 14px;color:var(--ash)}
.lv-start ul{list-style:none;margin:0 0 6px;padding:0}
.lv-start li button{display:flex;align-items:center;gap:12px;width:100%;min-height:44px;padding:8px 12px 8px 0;border:0;background:none;text-align:left;cursor:pointer;transition:transform .35s var(--out),color .2s}
.lv-start li{animation:lv-say .55s calc(.1s + var(--i,0)*80ms) var(--out) both}
.lv-start li button span{min-width:0}
.lv-start li small{margin-left:auto;padding-left:8px;flex:none;font-size:13px;color:var(--ash)}
.lv-start li button::before{content:"";flex:none;width:7px;height:7px;background:var(--acc);transform:rotate(45deg);transition:transform .35s var(--out)}
.lv-start li button:hover{transform:translateX(8px);color:var(--ink)}
.lv-start li button:hover::before{transform:rotate(225deg) scale(1.35)}

/* the PC and how Lostvayne is running */
.jv-sys{grid-column:3;grid-row:1;align-self:end;justify-self:end;display:grid;grid-template-columns:1fr 1.06fr;gap:18px;width:min(360px,100%);max-height:100%;padding:13px 16px 14px 26px;overflow-y:auto;scrollbar-width:none;background:rgba(7,5,12,.84);clip-path:polygon(16px 0,100% 0,100% 100%,0 100%);border-top:2px solid color-mix(in srgb,var(--acc) 70%,transparent)}
.jv-sys h2{margin:0 0 7px;font:600 15px/1.2 var(--display)}
.jv-sys section{min-width:0;font-size:13.5px}

.jv-sys dl{display:grid;grid-template-columns:auto 1fr;gap:4px 10px;margin:0;font-size:13.5px}
.jv-sys dt{color:var(--ash)}
.jv-sys dd{margin:0;text-align:right;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.jv-hint{margin:0;color:var(--ash);font-size:15px}
.lv-apps{list-style:none;margin:0;padding:0;display:grid;gap:12px;font-size:15px}
.lv-apps div{display:flex;justify-content:space-between;gap:12px}
.lv-apps span:last-child{color:var(--ash);font-variant-numeric:tabular-nums;white-space:nowrap}
.lv-apps i{display:block;height:5px;margin-top:5px;background:linear-gradient(90deg,var(--acc),var(--molten));clip-path:polygon(0 0,100% 0,calc(100% - 5px) 100%,0 100%);transform:scaleX(var(--v));transform-origin:0 0;transition:transform .9s var(--out)}
.jv-sev-row{display:flex;flex-wrap:wrap;gap:6px 14px;margin:2px 0 10px;font-size:14px}
.jv-sev{white-space:nowrap}
.jv-finds{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:7px;max-height:180px;overflow-y:auto;scrollbar-width:thin;scrollbar-color:var(--line) transparent}
.jv-find{display:grid;grid-template-columns:10px 1fr auto;align-items:center;gap:8px;font-size:14px}
.jv-find-title{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.jv-find-target{color:var(--ash);max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.jv-sev-dot{width:8px;height:8px;background:currentColor;transform:rotate(45deg)}
.jv-sev-critical{color:#ff5a4d}
.jv-sev-high{color:#ff7f4a}
.jv-sev-medium{color:#ffb13d}
.jv-sev-low{color:#ffe14d}
.jv-sev-info{color:#a9c6d2}

/* say or type: Lostvayne itself. The microphone sits in the dragon on its hilt */
.jv-bar{position:relative;display:flex;align-items:center;gap:6px;width:min(820px,calc(100% - 40px));height:64px;margin:8px auto 28px;padding:0 62px 0 148px;isolation:isolate}
.lv-blade{position:absolute;z-index:-1;left:104px;top:0;width:calc(100% - 104px);height:100%;overflow:visible}
.lv-blade path{vector-effect:non-scaling-stroke}
.lv-blade .spine,.lv-blade .edge,.lv-blade .temper,.lv-blade .glint{fill:none}
.lv-blade .spine{stroke:var(--line);stroke-width:1.5;transition:stroke .3s}
.lv-blade .edge{stroke:#a9c4b2;stroke-width:1.75;opacity:.75}
.lv-blade .temper{stroke:#7f9c8a;stroke-width:1;opacity:.32}
.lv-blade .glint{stroke:#fff;stroke-width:3;stroke-linecap:round;stroke-dasharray:60 2000;stroke-dashoffset:80;filter:drop-shadow(0 0 5px var(--molten))}
.jv-bar:focus-within .spine{stroke:var(--acc)}
.jv-bar:focus-within .glint{animation:lv-glint .9s var(--out)}
.lv-hilt{position:absolute;z-index:-1;left:0;top:-14px;width:150px;height:92px;overflow:visible}
.lv-hilt .grip{fill:#170607;stroke:var(--line);stroke-width:1.5}
.lv-hilt .wrap{fill:none;stroke:color-mix(in srgb,var(--acc) 55%,#1a0405);stroke-width:2.200}
.lv-hilt .guard{fill:#1d0809;stroke:color-mix(in srgb,var(--acc) 70%,transparent);stroke-width:1.5;stroke-linejoin:miter}
.jv-bar input{flex:1;min-width:0;height:100%;padding:0 12px;border:0;background:none;color:var(--bone);font:17px/1 "Segoe UI Variable Text","Segoe UI",system-ui,sans-serif}
.jv-bar input::placeholder{color:var(--ash);opacity:1}
.jv-bar input:focus-visible{outline:none}
.jv-mic{position:absolute;left:62px;top:-8px;display:grid;place-items:center;width:80px;height:80px;padding:0;border:0;border-radius:50%;cursor:pointer;color:var(--bone);background:radial-gradient(circle,color-mix(in srgb,var(--acc) 34%,#0d0304) 30%,#0b0303 62%,transparent 64%);transition:color .3s}
.jv-mic>.lv-i{position:relative;top:3px}
.lv-emblem{position:absolute;inset:-3px;width:86px;height:86px;fill:color-mix(in srgb,var(--acc) 72%,#1a0405);overflow:visible;transform-origin:50% 54%;transition:transform .8s var(--out),fill .4s}
.lv-emblem circle{fill:#ffdca8;opacity:.5}
.jv-mute{width:auto;display:inline-flex;align-items:center;gap:7px;padding:0 14px;font-size:14px}
.jv-mute.on{color:#fff;background:color-mix(in srgb,var(--acc) 46%,#120405)}
.jv-mic:hover .lv-emblem{transform:rotate(-24deg)}
.jv-mic.on{color:#fff}
.jv-mic.on .lv-emblem{fill:var(--acc);animation:lv-turn 9s linear infinite}
.jv-mic.on .lv-emblem circle{opacity:1}

/* drawers */
.jv-scrim{position:fixed;inset:0;z-index:10;display:flex;justify-content:flex-end;background:rgba(2,0,0,.66);animation:lv-fade .2s ease-out}
.jv-drawer{width:min(400px,100%);height:100%;overflow-y:auto;display:flex;flex-direction:column;gap:20px;padding:22px 26px 32px;background:#120818;--icon-back:#120818;border-left:1.5px solid var(--line);animation:lv-in .4s var(--out);scrollbar-width:thin;scrollbar-color:var(--line) transparent}
.jv-drawer-head{display:flex;justify-content:space-between;align-items:center;isolation:isolate}
.jv-drawer h2{margin:0;font:600 26px/1.1 var(--display)}
.jv-actions{width:min(560px,100%)}
.jv-actions ol{list-style:none;margin:0;padding:0}
.jv-actions li{display:flex;flex-direction:column;gap:3px;padding:12px 0;border-top:1px solid var(--veil);font-size:15px;color:var(--ash);overflow-wrap:anywhere}
.jv-actions li div{display:flex;justify-content:space-between;gap:12px}
.jv-actions b{font-family:var(--display);font-weight:600;color:var(--bone)}
.jv-actions time{font-size:14px;white-space:nowrap}
.jv-actions code{font:inherit;color:#dcc6be;white-space:pre-wrap}
.jv-drawer label,.jv-drawer fieldset{display:flex;flex-direction:column;gap:7px;margin:0;padding:0;border:0;font-size:15px;color:var(--ash)}
.jv-drawer legend{margin-bottom:8px}
.jv-drawer label{position:relative}
.jv-drawer label>output{position:absolute;right:0;top:0;color:var(--bone)}
.jv-drawer select,.jv-drawer label>input:not([type]){height:46px;padding:0 12px;border:1px solid var(--line);border-radius:3px;background:#1a0f22;color:var(--bone);font-size:16px}
.jv-drawer option{background:#1a0708;color:var(--bone)}
.jv-drawer input[type=range]{accent-color:var(--acc);height:30px}
.jv-check{flex-direction:row!important;align-items:center;gap:12px!important;min-height:44px;color:var(--bone)!important}
.jv-check input{flex:none;width:20px;height:20px;accent-color:var(--acc)}
.jv-swatches{display:flex;flex-wrap:wrap;gap:6px}
.jv-swatches button{position:relative;width:44px;height:44px;padding:0;border:0;background:none;cursor:pointer}
.jv-swatches button::before{content:"";position:absolute;inset:10px;background:var(--sw);transform:rotate(45deg);transition:transform .35s var(--out)}
.jv-swatches button:hover::before{transform:rotate(45deg) scale(1.15)}
.jv-swatches button.on::after{content:"";position:absolute;inset:5px;border:2px solid var(--bone);transform:rotate(45deg)}
.jv-reset{min-height:46px;border:1px solid var(--line);border-radius:3px;background:none;color:var(--ash)!important;cursor:pointer;transition:border-color .2s}
.jv-reset:hover{color:var(--bone)!important;border-color:var(--acc)}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}

/* arriving: the ring curls up, the letters are cut in, then the rest steps forward */
.jv-top-right,.jv-log,.jv-sys,.jv-bar,.jv-status,.jv-live{animation:lv-fade .8s .7s ease-out both}
@keyframes lv-rise{from{clip-path:inset(110% -20% -10% -20%);transform:translateY(46px)}to{clip-path:inset(-20% -20% -10% -20%)}}
@keyframes lv-curl{from{opacity:0;transform:rotate(-200deg) scale(.4)}}
@keyframes lv-glint{from{stroke-dashoffset:60}to{stroke-dashoffset:-1000}}
@keyframes lv-turn{to{transform:rotate(-360deg)}}
@keyframes lv-strike{0%{transform:scale(1.7);opacity:0;letter-spacing:.2em}35%{opacity:1}100%{transform:none;letter-spacing:0}}
@keyframes lv-run{0%{opacity:1}55%,100%{opacity:.25}}
/* settings: on the left, so that the character and the dragon show every change at once */
.jv-scrim.lv-left{justify-content:flex-start;background:linear-gradient(90deg,rgba(2,0,0,.72),rgba(2,0,0,.12) 62%)}
.lv-left .jv-drawer{width:min(430px,100%);padding-top:0;border-left:0;border-right:1.5px solid var(--line);animation-name:lv-in-left}
.lv-set-head{position:sticky;top:0;z-index:3;margin:0 -26px;padding:18px 26px 0;background:#120818;border-bottom:1px solid var(--line)}
.lv-tabs{display:flex;gap:2px;margin-top:10px}
.lv-tabs button{flex:1;min-height:46px;padding:0 8px;border:0;border-bottom:3px solid transparent;background:none;font:600 17px/1 var(--display);color:var(--ash);cursor:pointer;transition:color .2s,border-color .2s}
.lv-tabs button:hover{color:var(--bone)}
.lv-tabs [aria-selected=true]{color:var(--bone);border-bottom-color:var(--acc)}
.lv-cards{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.lv-cards button{position:relative;height:96px;padding:0;border:0;overflow:hidden;background:#07050c;text-align:left;cursor:pointer;clip-path:polygon(0 0,100% 0,calc(100% - 12px) 100%,0 100%);box-shadow:inset 0 0 0 1px var(--line)}
.lv-cards img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transition:transform .5s var(--out)}
.lv-cards .who{left:auto;right:-8px;top:-4px;width:112px;height:150px;object-position:50% 0}
.lv-cards i{position:absolute;right:26px;top:14px;width:52px;height:52px;border:7px solid var(--acc);border-radius:50%;box-shadow:0 0 18px var(--acc),inset 0 0 12px var(--acc)}
.lv-cards button::after{content:"";position:absolute;inset:0;background:linear-gradient(0deg,rgba(7,5,12,.92) 12%,rgba(7,5,12,.5) 48%,transparent 74%);transition:box-shadow .2s}
.lv-cards button:hover img{transform:scale(1.06)}
.lv-cards button:hover::after{box-shadow:inset 0 0 0 1px var(--molten)}
.lv-cards button[aria-pressed=true]::after{box-shadow:inset 0 0 0 2px var(--acc),inset 5px 0 0 var(--acc)}
.lv-cards b,.lv-cards small{position:absolute;left:13px;z-index:1}
.lv-cards b{bottom:26px;font:600 17px/1.1 var(--display);color:var(--bone)}
.lv-cards small{bottom:8px;font-size:13px;line-height:1.2;color:#dccbe0}
.lv-surprise,.lv-new,.lv-go{color:var(--bone)!important;border-color:var(--acc)}
.lv-surprise:hover,.lv-new:hover,.lv-go:hover{background:color-mix(in srgb,var(--acc) 22%,transparent)}
.lv-choice{display:grid;gap:7px;font-size:15px;color:var(--ash)}
.lv-choice [role=radiogroup]{display:flex;flex-wrap:wrap;gap:6px}
.lv-choice [role=radio]{flex:1 1 auto;min-height:44px;padding:0 9px;white-space:nowrap;border:1px solid var(--line);background:#1a0f22;color:var(--ash);cursor:pointer;transition:background .2s,color .2s}
.lv-choice [role=radio]:hover{color:var(--bone)}
.lv-choice [aria-checked=true]{background:color-mix(in srgb,var(--acc) 30%,#1a0f22);border-color:var(--acc);color:var(--bone)}
.lv-nights{display:flex;align-items:center;gap:4px}
.lv-nights output{margin-left:8px;color:var(--bone)}
.lv-nights button{position:relative;width:44px;height:44px;padding:0;border:0;background:none;cursor:pointer}
.lv-nights button::before{content:"";position:absolute;inset:7px;border-radius:50%;background:radial-gradient(circle at 34% 30%,color-mix(in srgb,var(--sw) 70%,#fff),var(--sw) 45%,#0b0612);transition:transform .3s var(--out)}
.lv-nights .mode::before{border-radius:0;inset:10px;transform:rotate(45deg)}
.lv-nights [aria-pressed=true]::after{content:"";position:absolute;inset:2px;border:2px solid var(--bone);border-radius:50%}
.lv-own{display:grid;gap:12px;padding:14px;background:rgba(255,255,255,.03);border-left:3px solid var(--acc)}
.lv-own p{margin:0;font-size:15px;color:#ffb0a4}
.lv-beasts{display:flex;justify-content:space-between}
.lv-beasts button{display:grid;place-items:center;width:46px;height:46px;padding:0;border:1px solid transparent;border-radius:50%;background:#1a0f22;cursor:pointer}
.lv-beasts svg{width:28px;height:28px;fill:#a487cc}
.lv-beasts button:hover svg{fill:var(--bone)}
.lv-beasts [aria-pressed=true]{border-color:var(--acc);background:color-mix(in srgb,var(--acc) 26%,#0a0510)}
.lv-beasts [aria-pressed=true] svg{fill:#fff1dc}
.jv-log,.jv-status,.jv-live,.jv-drawer{zoom:var(--text,1)}
.jv-sys{zoom:min(var(--text,1),1.12)}
.lv-say{margin:0;font-size:15px;color:var(--ash)}
.lv-wrong{margin:0;color:#ffb0a4}
.lv-folders{list-style:none;margin:0;padding:0;display:grid;gap:2px}
.lv-folders li{display:grid;grid-template-columns:1fr auto;gap:0 12px;padding:9px 12px;background:rgba(255,255,255,.03);border-left:3px solid color-mix(in srgb,var(--acc) 60%,transparent)}
.lv-folders .in{margin-left:18px}
.lv-folders b{font:600 16px/1.3 var(--display);color:var(--bone)}
.lv-folders span,.lv-folders small{color:var(--ash);font-size:14px}
.lv-folders small{grid-column:1/-1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.jv-reset:disabled{opacity:.45;cursor:default}
.lv-voices{display:grid;flex:none;gap:6px;max-height:296px;overflow-y:auto;padding-right:4px}
.lv-voices>div{display:flex;background:rgba(255,255,255,.03);border-left:3px solid transparent}
.lv-voices>.on{border-color:var(--acc);background:color-mix(in srgb,var(--acc) 14%,transparent)}
.lv-voices button{background:none;border:0;color:inherit;cursor:pointer;text-align:left;font:inherit}
.lv-voices button[role=radio]{flex:1;padding:9px 12px;min-height:44px}
.lv-voices b{display:block;font:600 16px/1.3 var(--display);color:var(--bone)}
.lv-voices small{color:var(--ash);font-size:14px}
.lv-hear{width:48px;display:flex;align-items:center;justify-content:center;gap:3px}
.lv-hear i{width:3px;height:10px;background:var(--ash);transform:scaleY(.5);transition:transform .2s,background .2s}
.lv-hear i:nth-child(2){transform:scaleY(1.4)}
.lv-hear:hover i,.lv-hear.on i{background:var(--acc)}
.lv-hear.on i{animation:lv-talk .5s ease-in-out infinite alternate}
.lv-hear.on i:nth-child(2){animation-delay:.15s}.lv-hear.on i:nth-child(3){animation-delay:.3s}
@keyframes lv-talk{from{transform:scaleY(.4)}to{transform:scaleY(1.9)}}
@media (prefers-reduced-motion:reduce){.lv-hear.on i{animation:none}}
.lv-found{position:fixed;z-index:6;left:50%;bottom:104px;width:min(560px,calc(100vw - 32px));transform:translateX(-50%);padding:16px 20px;background:rgba(12,9,11,.96);border-top:3px solid var(--acc);clip-path:polygon(0 0,100% 0,100% calc(100% - 14px),calc(100% - 14px) 100%,0 100%);animation:lv-rise .28s cubic-bezier(.2,.8,.2,1)}
.lv-found p{margin:0}
.lv-heard{color:var(--ash);font-size:15px}
.lv-heard q{color:var(--bone)}
.lv-verdict{margin:4px 0 10px!important;font:600 20px/1.25 var(--display);color:var(--bone)}
.lv-blocked .lv-verdict{color:#ffb0a4}
.lv-found ol{list-style:none;margin:0 0 10px;padding:0;display:grid;gap:6px}
.lv-found li button{width:100%;min-height:44px;display:flex;align-items:center;gap:12px;padding:8px 12px;background:rgba(255,255,255,.05);border:0;color:inherit;font:inherit;text-align:left;cursor:pointer}
.lv-found li button:hover,.lv-found li button:focus-visible{background:color-mix(in srgb,var(--acc) 24%,transparent)}
.lv-found li i{font:700 18px/1 var(--display);color:var(--acc);min-width:14px}
.lv-found li b{color:var(--bone);overflow-wrap:anywhere}
.lv-found code{display:block;margin-top:2px;font-size:14px;color:var(--ash);overflow-wrap:anywhere;user-select:all}
.lv-found footer{display:flex;justify-content:space-between;align-items:center;gap:12px}
.lv-found small{color:var(--ash);font-size:14px}
.lv-found footer button{min-height:44px;padding:0 14px;background:none;border:0;color:var(--bone);font:600 15px var(--display);cursor:pointer;text-decoration:underline;text-underline-offset:4px}
@keyframes lv-rise{from{opacity:0;transform:translate(-50%,16px)}}
@media (prefers-reduced-motion:reduce){.lv-found{animation:none}}
.lv-pet{position:relative;width:min(820px,calc(100% - 40px));height:0;margin:0 auto;z-index:4}
.lv-pet canvas{position:absolute;left:0;bottom:-14px;width:120px;height:120px;touch-action:none;cursor:grab;clip-path:inset(14px 18px 0 18px)}
.lv-pet canvas:active{cursor:grabbing}
.lv-pet canvas:focus-visible{outline:2px solid var(--acc);outline-offset:-24px}
.lv-ember{position:absolute;left:0;top:0;width:44px;height:44px;padding:0;border:0;border-radius:50%;cursor:pointer;visibility:hidden;touch-action:none;background:radial-gradient(circle at 42% 38%,#fff6de 0 12%,#ffc65c 30%,var(--acc) 58%,transparent 72%);filter:drop-shadow(0 0 9px var(--acc))}
.lv-ember.on{visibility:visible}
.lv-score{position:absolute;left:50%;bottom:86px;transform:translateX(-50%);font:700 22px var(--display);color:var(--bone);text-shadow:0 1px 6px #000;white-space:nowrap;pointer-events:none}
.lv-fold{grid-column:1/-1;justify-self:end;display:flex;align-items:center;gap:9px;min-height:44px;margin:-13px -16px -12px 0;padding:0 16px;background:none;border:0;color:var(--ash);font:600 15px var(--display);cursor:pointer;transition:color .2s}
.lv-fold:hover,.lv-fold:focus-visible{color:var(--bone)}
.lv-fold i{width:8px;height:8px;border:solid var(--acc);border-width:0 2px 2px 0;transform:translateY(-2px) rotate(45deg);transition:transform .3s var(--out)}
.shut .lv-fold i{transform:translateY(2px) rotate(225deg)}
.jv-sys.shut{display:block;width:auto;padding:0;background:none;clip-path:none;border:0}
.shut .lv-fold{margin:0}
@keyframes lv-in-left{from{transform:translateX(-60px);opacity:0}}
@keyframes lv-hear{50%{transform:scale(.72)}}
@keyframes lv-dot{50%{transform:rotate(45deg) scale(.45)}}
@keyframes lv-say{from{opacity:0;transform:translateY(8px)}}
@keyframes lv-fade{from{opacity:0}}
@keyframes lv-in{from{transform:translateX(60px);opacity:0}}

@media (max-width:1100px){
  .lv-word{width:232px}
  .jv-clock{white-space:nowrap}
  .jv-clock small{display:none}
  .jv-stage{grid-template-columns:minmax(230px,1fr) minmax(0,min(calc(100vh - 292px),46vw)) minmax(190px,.8fr);gap:18px;padding:0 22px 26px}
  .jv-top{padding:18px 22px 6px}
  .jv-sys{grid-template-columns:1fr;width:230px}
  .jv-sys section+section{display:none}
}
@media (max-width:860px),(max-aspect-ratio:1/1){
  .jv-stage{grid-template-columns:1fr;grid-template-rows:auto minmax(0,1fr);gap:4px;padding:0 18px 18px}
  .jv-core-wrap{grid-column:1;grid-row:1}
  .jv-core{width:min(72vw,40vh)}
  .jv-log{grid-row:2}
  .jv-sys,.jv-clock{display:none}
  .lv-word{height:34px}
  .lv-sin{font-size:14px}
  .lv-figure{height:70%;opacity:.5}
  .lv-page{display:none}
  .lv-seals{margin:0;gap:0}
  .jv-bar{padding:0 52px 0 96px;width:calc(100% - 24px)}
  .lv-hilt{left:-56px}
  .jv-mic{left:6px}
  .lv-blade{left:48px;width:calc(100% - 48px)}
  .lv-start p,.lv-start li:nth-child(n+3){display:none}
  .jv-top{padding:14px 18px 4px;gap:10px}
}
/* the off switch */
.lv-figure-mine{right:clamp(10px,4vw,100px);bottom:-3%;height:93%;max-width:44vw}
.lv-mark{position:relative;width:26px;height:26px;object-fit:contain;transition:transform .35s var(--out)}
.lv-seals button:hover .lv-mark{transform:scale(1.12)}
.lv-mode-list .lv-mark{flex:none;width:30px;height:30px}
.lv-cut-mode .lv-mark{position:absolute;left:12%;top:11%;width:auto;height:78%;transform:rotate(-6deg);mix-blend-mode:normal;opacity:1}
.lv-medal{position:absolute;inset:31%;perspective:900px;pointer-events:none}
.lv-medal>span{position:absolute;inset:0;transform-style:preserve-3d;animation:lv-medal 14s linear infinite;will-change:transform}
.lv-medal>span>span{position:absolute;inset:0;transform:translateZ(var(--z));filter:brightness(.34) saturate(1.3)}
.lv-medal>span>.face{filter:none}
.lv-medal img{width:100%;height:100%;object-fit:contain}
.jv-thinking .lv-medal>span{animation-duration:4.500s}
.jv-speaking .lv-medal>span,.jv-listening .lv-medal>span{animation:lv-medal-face 3.200s ease-in-out infinite alternate}
@keyframes lv-medal{from{transform:rotateX(10deg) rotateY(0)}50%{transform:rotateX(-8deg) rotateY(180deg)}to{transform:rotateX(10deg) rotateY(360deg)}}
@keyframes lv-medal-face{from{transform:rotateX(7deg) rotateY(-24deg)}to{transform:rotateX(-6deg) rotateY(24deg) scale(1.05)}}
@media (prefers-reduced-motion:reduce){.lv-medal>span{animation:none!important}}
.lv-pictures{margin-top:22px;padding-top:4px;border-top:1px solid var(--line)}
.lv-pictures>p:not(.lv-mode-now){margin:0 0 12px;font-size:14px;line-height:1.5;color:var(--ash)}
.lv-pick{display:flex;gap:14px;margin:0 0 14px}
.lv-pick .seen{position:relative;flex:none;display:grid;place-items:center;width:84px;height:112px;border:1px solid var(--line);background:#0d0713}
.lv-pick .seen img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}
.lv-pick button.seen{padding:0;cursor:crosshair}
.lv-pick button.seen:hover{border-color:var(--acc)}
.lv-pick .seen i{width:16px;height:16px;transform:rotate(45deg);border:1px solid var(--ash);opacity:.6}
.lv-pick b,.lv-pick small{display:block}
.lv-pick small{margin:3px 0 9px;font-size:13px;line-height:1.4;color:var(--ash)}
.lv-pick .jv-reset{margin:0 8px 6px 0;padding:0 14px}
.lv-pick p{min-height:1.300em;margin:0;font-size:14px;color:var(--ash)}
.lv-off{margin-top:22px;padding-top:16px;border-top:1px solid var(--line)}
.lv-off button{width:100%;min-height:46px}
.lv-off [data-sure=true]{color:#fff;background:color-mix(in srgb,#ff3b2a 58%,#120405)}
.lv-off p{margin:8px 0 0;font-size:14px;color:var(--ash)}
@media (max-width:1010px){.lv-start small,.lv-start p{display:none}.lv-start li button{font-size:15px}}
@media (max-height:720px){.lv-page{height:19vh;min-height:104px}}
@media (max-height:800px){.lv-page{margin-bottom:10px}.lv-start h2{font-size:22px}.lv-start p{margin-bottom:6px}.lv-start li button{min-height:38px;padding-block:5px}}
@media (max-height:640px) and (min-width:861px){.jv-bar{margin-bottom:18px}}
.jv[data-resting] .lv-scene *{animation-play-state:paused}
.lv-storm-off .lv-scene *{animation:none}
@media (prefers-reduced-motion:reduce){.jv *,.jv *::before,.jv *::after{animation:none!important;transition:none!important}}
`;
