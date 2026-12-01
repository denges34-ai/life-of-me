"""Build flair-perso.html (personal, simplified app) from flair.html (full prototype).

Run: python3 build_perso.py
Shares all match data and analyses with flair.html; removes the presentation page,
the game layer (levels, missions, tokens, challenges, fan votes and chat), the
onboarding / tour / pitch, the subscription screens, and the demo ticket history.
Everything Premium is unlocked. Tickets you follow are saved in the browser.
"""
import re, pathlib

src = pathlib.Path(__file__).with_name('flair.html').read_text()
h = src


def sub(old, new, count=1):
    global h
    assert old in h, old[:80]
    h = h.replace(old, new, count)


def cut(start, end, new=''):
    """Replace text from start (inclusive) to end (exclusive)."""
    global h
    a = h.index(start)
    b = h.index(end, a)
    h = h[:a] + new + h[b:]


# ---- page: only the app, full screen -------------------------------------------------
a = h.index('<section class="band hero">')
b = h.index('<script', a)
h = h[:a] + '''<main class="app">
  <div class="phone" aria-label="Flair">
   <div class="scr">
    <div class="view" id="view"></div>
    <div class="tabs" id="tabs"></div>
   </div>
   <div class="sheet" id="sheet"></div>
   <div class="toast" id="toast" role="status"></div>
  </div>
</main>
''' + h[b:]
sub('</style>', '''
/* personal version: the app fills the screen */
body{background:var(--app)}
.app{min-height:100dvh;display:flex;justify-content:center}
.app .phone{width:100%;max-width:520px;height:100dvh;border:0;border-radius:0;box-shadow:none;margin:0}
@media(min-width:560px){.app{padding:16px 0}.app .phone{height:calc(100dvh - 32px);border-radius:24px;border:1px solid var(--line)}}
.app .scr{padding-top:env(safe-area-inset-top)}
</style>''')
sub('<title>', '<title>Flair perso · ', 1) if '<title>' in h else None
h = re.sub(r'<title>[^<]*</title>', '<title>Flair perso</title>', h, count=1)

# ---- state: everything unlocked, no onboarding, real stakes only -----------------------
sub("const S={tab:'home',det:null,prem:false,", "const S={tab:'home',det:null,prem:true,")
sub("mseg:'prog',", "mseg:'acc',")
sub("ob:0,tour:null,", "ob:null,tour:null,")
sub("mode:'coins',", "mode:'real',")
sub("slip:[...COMBO],", "slip:[],")
# missing elements of the removed presentation page become harmless dummies
sub("const $=id=>document.getElementById(id);", "const NOEL=document.createElement('div');const $=id=>document.getElementById(id)||NOEL;")

# ---- tickets: start empty, saved in the browser, settled by hand -------------------------
a = h.index('const TK=[')
b = h.index('];', a) + 2
h = h[:a] + "const TK=(()=>{try{return JSON.parse(localStorage.getItem('flair-tk')||'[]')}catch(e){return []}})();\nconst saveTK=()=>{try{localStorage.setItem('flair-tk',JSON.stringify(TK))}catch(e){}};" + h[b:]
sub("sels:c.ps.map(p=>['live',p.m,when(p)+' '+p.t])});", "sels:c.ps.map(p=>['live',p.m,`${p.h[0]} – ${p.a[0]} · ${when(p)} ${p.t}`])});saveTK();")
sub("let tkn=1043;", "let tkn=Date.now()%90000+1000;")  # unique ids after reload
a = h.index('function track(){')
b = h.index('\nconst cbar', a)
h = h[:a] + '''function track(){
 const settled=TK.filter(t=>t.s!=='live'),won=settled.filter(t=>t.s==='win'),staked=settled.reduce((m,t)=>m+t.stk,0);
 const net=settled.reduce((m,t)=>m+(t.s==='win'?t.stk*(t.od-1):-t.stk),0);
 if(!TK.length)return `<div class="card empty"><b>Aucun ticket suivi</b><p>Compose un ticket, indique ta mise puis touche « Suivre ce ticket ». Il reste enregistré sur cet appareil.</p><button class="btn bp" data-a="seg" data-v="build">Créer un ticket avec Flair</button></div>`;
 return `<div class="kpi"><div><small>Résultat net</small><span class="num ${net>=0?'up':'dn'}">${net>=0?'+':''}${chf(net)}</span></div><div><small>ROI</small><span class="num ${net>=0?'up':'dn'}">${staked?(net>=0?'+':'')+Math.round(net/staked*100)+' %':'–'}</span></div><div><small>Réussite</small><span class="num">${settled.length?won.length+'/'+settled.length:'–'}</span></div></div>
 ${TK.map((t,i)=>{const col={live:'var(--live)',win:'var(--win)',lose:'var(--lose)'}[t.s],lab={live:'En cours',win:'Gagné',lose:'Perdu'}[t.s],cls={live:'plv',win:'pw',lose:'pl'}[t.s];
 return `<div class="card tk" style="--c:${col}"><div class="top"><span><b>${t.ty}</b> <small style="color:var(--mute)">${t.id} · ${t.d}</small></span><span class="pill ${cls}">${lab}</span></div>
 <ul>${t.sels.map(x=>`<li><span class="st" style="background:var(--mute)">•</span><span><b>${x[1]}</b><small>${x[2]||''}</small></span></li>`).join('')}</ul>
 <div style="display:flex;justify-content:space-between;gap:8px;font-size:14px;border-top:1px solid var(--line);padding-top:8px"><span>Cote <b class="num" style="font-size:17px">${f2(t.od)}</b> · Mise ${chf(t.stk)}</span><b class="${t.s==='lose'?'dn':t.s==='win'?'up':''}" style="white-space:nowrap">${t.s==='lose'?'−'+chf(t.stk):'Gain '+chf(t.stk*t.od)}</b></div>
 <div class="cta" style="margin-top:10px">${t.s==='live'?`<button class="btn bsec" data-a="tkset" data-v="${i}:win">Gagné</button><button class="btn bsec" data-a="tkset" data-v="${i}:lose">Perdu</button>`:`<button class="btn bsec" data-a="tkset" data-v="${i}:live">Remettre en cours</button><button class="btn bsec" data-a="tkset" data-v="${i}:del">Supprimer</button>`}</div></div>`}).join('')}`}
''' + h[b:]
sub("else if(a==='save'){", "else if(a==='tkset'){const [i,s]=v.split(':');if(s==='del')TK.splice(+i,1);else TK[+i].s=s;saveTK();keep=1}\n else if(a==='save'){")

# ---- game layer out --------------------------------------------------------------------
sub("function progress(id){", "function progress(id){return;")
sub("function reward(r){", "function reward(r){return;")
# top bar: no token chip
h = re.sub(r'<button class="coin" id="coinchip"[^>]*>\$\{ico\(\'coin\'\)\}\$\{fmtC\(S\.coins\)\}</button>', '', h, count=1)
# home: no level card, no missions, no challenge tile
sub(" ${hud()}\n <div class=\"sec\" style=\"margin-top:4px\"><h4>Missions du jour</h4><span>${done}/${MIS.length} réussies</span></div>${missions()}\n <div class=\"sec\" style=\"margin-top:20px\"><h4>Prono star du jour</h4></div>",
    " <div class=\"sec\" style=\"margin-top:4px\"><h4>Prono star du jour</h4></div>")
cut('<button class="tile t4" data-a="goto" data-v="me:prog"', '</div>\n <p class="legal">',
    '<button class="tile t4" data-a="tab" data-v="picks">${ico(\'target\')}<span><span class="big">${P.length}</span><br><b>Pronos analysés</b></span></button>')
# Moi = settings only
a = h.index('function me(){')
b = h.index('\nfunction prog(){', a)
h = h[:a] + "function me(){return `${topbar('Réglages')}${account()}`}" + h[b:]
cut('<div class="sec" style="margin-top:4px"><h4>Abonnement</h4>', '<div class="sec"><h4>Mes critères</h4>')
cut('<div class="sec"><h4>Parrainage</h4></div>', '<div class="sec"><h4>Jeu responsable</h4>')
sub("${tg('paper','Mode entraînement','tout en jetons, aucun lien vers un opérateur')}", '')
sub('<button class="btn bsec" style="width:100%;margin-top:4px" data-a="tourstart">Revoir la visite guidée</button>', '')
# account header card: no plan line
h = h.replace("${S.prem?'Membre Premium':'Compte gratuit'} · ", '', 1)
# fan votes and match chat out
sub(" <div class=\"sec\"><h4>Qui va gagner ?</h4><span>vote des fans</span></div><div class=\"card\">${voteBlock(p.id,p.sp==='foot'?[p.h[0],'Match nul',p.a[0]]:[p.h[0],p.a[0]])}</div>", '')
sub("<div class=\"sec\"><h4>Et toi ?</h4><span>vote des fans</span></div><div class=\"card\">${voteBlock(l.id,l.wp.length===3?[l.h[0],'Match nul',l.a[0]]:[l.h[0],l.a[0]])}</div>", '')
sub(",['salon','Salon']]", "]")
# slip: real stakes only, no tokens switch
h = re.sub(r'<div class="seg" style="margin-bottom:12px"><button class="\$\{co\?\'on\':\'\'\}" data-a="mode" data-v="coins">Jouer en jetons</button><button class="\$\{co\?\'\':\'on\'\}" data-a="mode" data-v="real">Suivre un pari réel</button></div>', '', h, count=1)
# no Premium badges or locks anywhere
h = h.replace("${p.tier?' <span class=\"pill pd\">Premium</span>':''}", '')
h = h.replace("<span class=\"pill pd\">${ico('star')}Premium</span>", '')
h = h.replace("<span class=\"pill pd\">${ico('star')}Pro</span>", '')
# render(): the page switches are gone
h = h.replace("$('ptg').classList.toggle('on',S.prem);$('ttg').classList.toggle('on',S.theme==='dark');", '')
# no presentation mode
h = h.replace("if(location.hash==='#presentation')pitchStart();", '')
# remembered theme
sub("theme:document.documentElement.dataset.theme||", "theme:(()=>{try{return localStorage.getItem('flair-theme')}catch(e){return null}})()||document.documentElement.dataset.theme||")
sub("function applyTheme(", "function applyTheme(){try{localStorage.setItem('flair-theme',S.theme)}catch(e){}return applyTheme0.apply(null,arguments)}\nfunction applyTheme0(")

# account header card and the "play with tokens" combo button out
a = h.index('<div class="card" style="display:flex;justify-content:space-between;align-items:center;gap:10px"><span><b style="font-size:16px">${S.user.name?esc(S.user.name)')
b = h.index('</div>', a) + 6
h = h[:a] + h[b:]
sub('<button class="btn bsec" data-a="ccoins">${ico(\'coin\')} Jouer en jetons</button>', '')

# settings page rewritten: criteria, appearance, what is real, responsible gambling
a = h.index('function account(){')
b = h.index('\nfunction setStake', a)
acc = h[a:b]
ca = acc.index('<div class="sec"><h4>Mes critères</h4>')
cb = acc.index('<div class="sec"><h4>Pays et langue</h4>')
crit = acc[ca:cb]
h = h[:a] + """function account(){
 return `""" + crit + """<div class="sec"><h4>Apparence</h4></div>
 <div class="card" style="padding:4px 14px"><div class="sw2"><span>Thème</span><span class="seg" style="margin:0;width:150px"><button class="${S.theme==='light'?'on':''}" data-a="theme" data-v="light">Clair</button><button class="${S.theme==='dark'?'on':''}" data-a="theme" data-v="dark">Sombre</button></span></div></div>
 <div class="sec"><h4>D'où viennent les données</h4></div>
 <div class="card" style="font-size:14px"><ul class="fx"><li><b>Matchs et horaires</b> : réels.</li><li><b>Analyses</b> : absences, forme, contexte et face-à-face tirés des avant-matchs publiés ; les sources sont en bas de chaque analyse.</li><li><b>Cotes</b> : calculées par le modèle de Flair et calées sur les cotes publiées quand elles existent. Vérifie toujours la cote réelle chez l'opérateur avant de jouer.</li><li><b>Direct</b> : horloge réelle, scores et statistiques simulés.</li></ul></div>
 <div class="sec"><h4>Jeu responsable</h4><span>18+</span></div>
 <div class="card" style="font-size:14px"><p style="margin:0">Ne mise que ce que tu acceptes de perdre. Un prono, même bien analysé, peut perdre.</p><p style="margin:8px 0 0">SOS Jeu Suisse : <b>0800 040 080</b>, gratuit, anonyme, 24 h/24.</p></div>`}""" + h[b:]
# ticket lines readable, real date, no fake features
h = h.replace("<span><b>${x[1]}</b><small>${x[2]||''}</small></span>", "<span><b>${x[1]}</b><br><small style=\"color:var(--mute)\">${x[2]||''}</small></span>")
sub("TK.unshift({id:'T-'+(tkn++),d:\"Aujourd'hui\",", "TK.unshift({id:'T-'+(tkn++),d:fmtDay(new Date(nowT())),")
h = h.replace("toast(S.toggles.paper?'Ticket virtuel ajouté au suivi':'Ticket ajouté au suivi, tu seras notifié du résultat')", "toast('Ticket enregistré dans ton suivi')")
h = h.replace("""+`<button class="btn bsec" style="width:100%;margin-bottom:12px;display:flex;gap:8px;justify-content:center;align-items:center" data-a="scan">${ico('scan')}Scanner un ticket papier</button>`""", '')
h = re.sub(r'<button class="ibtn" aria-label="Notifications"[^>]*>\$\{ico\(\'bell\'\)\}<span class="bdgc">3</span></button>', '', h, count=1)

# ---- ticket tracking with typed scores, live ticket view, cash-out advice -------------------
frag = pathlib.Path(__file__).with_name('perso_tickets.js').read_text()
i = h.rindex('\nrender();')
h = h[:i] + '\n' + frag + h[i:]
a = h.index('function track(){')
b = h.index('\nconst cbar', a)
h = h[:a] + 'function track(){return tkTrack()}' + h[b:]
sub("(myLive()||`<div class=\"card empty\"><b>Aucun pari en cours</b><p>Joue un ticket pour le suivre ici en direct.</p></div>`)", "tkLive()")
sub('data-a="lseg" data-v="bets">Mes paris (${nb})', 'data-a="lseg" data-v="bets">Suivi de ticket (${TK.filter(t=>t.s===\'live\').length})')
sub("else if(a==='tkset'){", "else if(tkClick(a,v)){keep=1}\n else if(a==='tkset'){")
a = h.index("else if(a==='save'){")
b = h.index('\n', a)
h = h[:a] + """else if(a==='save'){if(!S.slip.length)return;if(!S.stake){toast('Indique une mise');return}const c=slipCalc();TK.unshift({id:'T-'+(tkn++),d:fmtDay(new Date(nowT())),ty:c.ps.length>1?'Combiné x'+c.ps.length:'Simple',stk:S.stake,s:'live',sels:c.ps.map(p=>({m:p.mid||p.id,c:codeOf(p),lab:p.m,sub:`${p.h[0]} – ${p.a[0]} · ${when(p)} ${p.t}`,od:c.sb==='ch'?p.ch:p.o[c.sb],st:null}))});saveTK();S.seg='track';toast('Ticket enregistré dans ton suivi')}""" + h[b:]
sub('</style>', """
.inp{display:block;width:100%;box-sizing:border-box;font:inherit;font-size:16px;padding:10px 12px;border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--ink);margin:4px 0 8px}
select.inp{appearance:auto}
.tkc{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0 6px}.tkc small{display:block;color:var(--mute);font-size:12.5px}.tkc .num{font-size:26px}
.tsel{border-top:1px solid var(--line);padding:10px 0}.tsh{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}.tsh small{color:var(--mute);font-size:12.5px}.tsh .pill{flex:none}
.sbx{margin-top:8px;background:var(--seg);border-radius:12px;padding:8px 10px}
.sbt{display:grid;grid-template-columns:1fr 54px auto 54px 1fr;gap:6px;align-items:center;font-size:14px;font-weight:600}.sbt span:last-child{text-align:right}.sbt span:nth-child(3){text-align:center}
.inp.sc{margin:0;text-align:center;padding:6px 4px;font-weight:700}
.sbm{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px;font-size:13px}.sbm small{flex:1 1 100%;color:var(--mute)}.sbm label{display:flex;gap:6px;align-items:center}
.inp.mn{width:64px;margin:0;padding:6px 8px}.btn.sm{padding:7px 14px;font-size:14px}
.coh{margin:8px 0 0;font-size:13.5px;color:var(--mute)}
</style>""")

sub(" ${SIMOFF?`<div class=\"alert\">", " ${S.lseg==='bets'?'':SIMOFF?`<div class=\"alert\">")
sub("<p class=\"legal\">Matchs et horaires réels. En direct, les scores sont simulés tant que l'appli n'est pas branchée à un flux de données.</p>",
    "<p class=\"legal\">${S.lseg==='bets'?'Les chances sont calculées à partir du score que tu entres et du modèle de Flair. Ce ne sont pas des garanties.':'Matchs et horaires réels. Dans cet onglet, les scores du direct sont simulés : pour tes paris, entre le vrai score dans « Suivi de ticket ».'}</p>")

out = pathlib.Path(__file__).with_name('flair-perso.html')
out.write_text(h)
print('written', out, len(h))
