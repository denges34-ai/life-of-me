/* ===== Personal version: ticket tracking with real scores entered by hand =====
   Injected into flair-perso.html by build_perso.py.
   A ticket: {id,d,stk,s:'live'|'win'|'lose',co (cash-out offer),sels:[{m (match id or null),c (market code),lab,sub,od,st (manual state or null)}]}
   Live state of a match, typed by the user: LS[matchId] = {h,a,min,at (time the minute was typed),fin} */
const MATCHES=P.filter(p=>PRICE[p.id]);
const MOF=id=>MATCHES.find(p=>p.id===id);
const GMIN={foot:90,nhl:60,nba:48},GREAL={foot:107,nhl:150,nba:140};
const LS=(()=>{try{return JSON.parse(localStorage.getItem('flair-live')||'{}')}catch(e){return {}}})();
const saveLS=()=>{try{localStorage.setItem('flair-live',JSON.stringify(LS))}catch(e){}};
/* old tickets saved as arrays: convert */
TK.forEach(t=>{t.sels=t.sels.map(x=>Array.isArray(x)?{m:null,c:null,lab:x[1],sub:x[2]||'',od:null,st:null}:x);if(!t.ty)t.ty=t.sels.length>1?'Combiné x'+t.sels.length:'Simple'});
const tkOdds=t=>t.sels.reduce((m,x)=>m*(x.od||1),1);
const codeOf=p=>{const q=PRICE[p.mid||p.id];if(!q)return null;return p.alt===2?harder(p.sp,q.alt[0]):p.alt?q.alt[0]:q.c};
const okLive=(c,h,a)=>c==='D'?h===a:c.split('&').every(t=>t==='D'?h===a:okScore(t,h,a));
/* minute of play now: typed minute + time since, otherwise estimated from the real clock */
function liveMin(p){const s=LS[p.id],G=GMIN[p.sp],k=GREAL[p.sp]/G;
 if(s&&s.fin)return G;
 if(s&&s.min!=null&&s.at)return Math.min(G,s.min+(Date.now()-s.at)/6e4/k);
 const e=(Date.now()-p.k)/6e4;if(e<0)return null;
 if(p.sp==='foot')return e<=46?e:e<61?45:Math.min(90,e-15);
 return Math.min(G,e/k)}
function matchPhase(p){const s=LS[p.id];if(s&&s.fin)return 'end';const m=liveMin(p);if(m===null)return 'pre';return (Date.now()-p.k)/6e4>GREAL[p.sp]+40&&!(s&&s.min!=null)?'end?':'live'}
/* chance that a market code wins, given the score and the time left */
function probLive(p,c){const [x,y]=PRICE[p.id].fl,s=LS[p.id]||{h:0,a:0},m=liveMin(p),G=GMIN[p.sp],r=s.fin?0:m===null?1:Math.max(0,1-m/G),sh=+s.h||0,sa=+s.a||0;
 if(p.sp==='nba'){const sd=12.5*Math.sqrt(r)+1e-6,st=18*Math.sqrt(r)+1e-6,mu=sh-sa+x*r,T=(m===null?0:sh+sa)+y*r;
  return c.split('&').reduce((acc,t)=>{const n=parseFloat(t.replace(/^[A-Z]+/,''));
   return acc*(t==='H'?1-PHI(-mu/sd):t==='A'?PHI(-mu/sd):t.startsWith('HM')?1-PHI((n-mu)/sd):t.startsWith('AM')?PHI((-n-mu)/sd):t[0]==='O'?1-PHI((n-T)/st):PHI((n-T)/st))},1)}
 let q=0;for(let i=0;i<12;i++)for(let j=0;j<12;j++){const w=pmf(x*r,i)*pmf(y*r,j),H=sh+i,A=sa+j;
  if(p.sp==='nhl'&&H===A&&r>0){const ph=x/(x+y);q+=w*(ph*okLive(c,H+1,A)+(1-ph)*okLive(c,H,A+1))}else if(p.sp==='nhl'&&H===A)q+=w*.5*(okLive(c,H+1,A)+okLive(c,H,A+1));else q+=w*okLive(c,H,A)}
 return Math.min(1,Math.max(0,q))}
function selChance(x){if(x.st==='win')return 1;if(x.st==='lose')return 0;const p=x.m&&MOF(x.m);if(p&&x.c)return probLive(p,x.c);return x.od?Math.min(.97,.95/x.od):.5}
const tkChance=t=>t.sels.reduce((m,x)=>m*selChance(x),1);
/* market choices for the add form */
function marketsFor(p){const H=p.h[0],A=p.a[0],u=p.sp==='nba'?'points':'buts',L=[];
 const q=PRICE[p.id];L.push([q.c,'Prono Flair : '+p.m]);L.push([q.alt[0],'Flair boosté : '+q.alt[1]]);
 L.push(['H','Victoire '+H]);if(p.sp==='foot')L.push(['D','Match nul']);L.push(['A','Victoire '+A]);
 L.push(['O*','Plus de … '+u]);L.push(['U*','Moins de … '+u]);if(p.sp==='foot')L.push(['BTTS','Les deux équipes marquent']);
 L.push(['HM*',H+' gagne avec un écart de plus de …']);L.push(['AM*',A+' gagne avec un écart de plus de …']);return L}
const lab2=(p,c)=>c==='D'?'Match nul':codeLabel(p,c);
let ADD=null; /* {tk: index or 'new', sels:[], m:'', c:''} */
function addForm(){const f=ADD,p=f.m&&f.m!=='other'?MOF(f.m):null,need=f.c&&f.c.endsWith('*');
 return `<div class="card" id="tkadd"><b style="font-size:16px">${f.tk==='new'?'Nouveau ticket':'Ajouter une sélection'}</b>
 ${f.tk==='new'&&f.sels.length?`<ul class="fx" style="margin:10px 0">${f.sels.map(x=>`<li>${esc(x.lab)} · <b>${f2(x.od)}</b><br><small style="color:var(--mute)">${esc(x.sub)}</small></li>`).join('')}</ul>`:''}
 <label class="lab" for="tsM">Match</label><select id="tsM" class="inp"><option value="">Choisir un match</option>${['foot','nhl','nba'].map(sp=>`<optgroup label="${SP[sp]}">${MATCHES.filter(m=>m.sp===sp).map(m=>`<option value="${m.id}" ${f.m===m.id?'selected':''}>${m.h[0]} – ${m.a[0]} · ${m.t}</option>`).join('')}</optgroup>`).join('')}<option value="other" ${f.m==='other'?'selected':''}>Autre match (texte libre)</option></select>
 ${f.m==='other'?`<label class="lab" for="tsT">Ta sélection</label><input id="tsT" class="inp" maxlength="80" placeholder="ex. Lugano gagne">`:p?`<label class="lab" for="tsC">Pari</label><select id="tsC" class="inp"><option value="">Choisir un pari</option>${marketsFor(p).map(([c,l])=>`<option value="${c}" ${f.c===c?'selected':''}>${esc(l)}</option>`).join('')}</select>
 ${need?`<label class="lab" for="tsL">Ligne (ex. 2,5)</label><input id="tsL" class="inp" type="number" step="0.5" min="0" inputmode="decimal">`:''}`:''}
 ${f.m?`<label class="lab" for="tsO">Cote prise chez l'opérateur</label><input id="tsO" class="inp" type="number" step="0.01" min="1.01" inputmode="decimal" placeholder="ex. 1.85">`:''}
 <div class="cta" style="margin-top:12px"><button class="btn bsec" data-a="tsx">Annuler</button><button class="btn bp" data-a="tsadd">${f.tk==='new'?'Ajouter au ticket':'Ajouter la sélection'}</button></div>
 ${f.tk==='new'&&f.sels.length?`<label class="lab" for="tsS">Mise (CHF)</label><input id="tsS" class="inp" type="number" min="1" step="1" inputmode="decimal" value="10"><button class="btn bp" style="width:100%;margin-top:10px" data-a="tssave">Enregistrer le ticket (${f.sels.length} sélection${f.sels.length>1?'s':''}, cote ${f2(f.sels.reduce((m,x)=>m*x.od,1))})</button>`:''}</div>`}
function tkAdd(){const f=ADD,val=id=>{const e=document.getElementById(id);return e?e.value.trim():''};
 const od=parseFloat(val('tsO').replace(',','.'));if(!f.m){toast('Choisis un match');return false}if(!(od>1)){toast('Indique la cote prise');return false}
 let sel;if(f.m==='other'){const t=val('tsT');if(!t){toast('Décris ta sélection');return false}sel={m:null,c:null,lab:t,sub:'Autre match',od,st:null}}
 else{const p=MOF(f.m);let c=val('tsC');if(!c){toast('Choisis un pari');return false}
  if(c.endsWith('*')){const n=parseFloat(val('tsL').replace(',','.'));if(!(n>=0)){toast('Indique la ligne');return false}c=c.slice(0,-1)+(Math.floor(n)+.5)}
  sel={m:p.id,c,lab:lab2(p,c),sub:`${p.h[0]} – ${p.a[0]} · ${when(p)} ${p.t}`,od,st:null}}
 if(f.tk==='new')f.sels.push(sel);else{const t=TK[f.tk];t.sels.push(sel);t.ty='Combiné x'+t.sels.length;saveTK();ADD=null;toast('Sélection ajoutée')}
 f.m='';f.c='';return true}
/* ---- Ticket > Suivi ---- */
function tkTrack(){
 const settled=TK.filter(t=>t.s!=='live'),won=settled.filter(t=>t.s==='win'),staked=settled.reduce((m,t)=>m+t.stk,0),net=settled.reduce((m,t)=>m+(t.s==='win'?t.stk*(tkOdds(t)-1):-t.stk),0);
 const top=`<div class="cta" style="margin-bottom:12px"><button class="btn bp" data-a="tsnew">${ico('slip')} Ajouter un ticket</button><button class="btn bsec" data-a="goto" data-v="live:bets">${ico('live')} Suivi en direct</button></div>`;
 const form=ADD?addForm():'';
 if(!TK.length)return top+form+(ADD?'':`<div class="card empty"><b>Aucun ticket suivi</b><p>Ajoute un ticket que tu as joué (match, pari, cote, mise), ou compose-le avec Flair puis touche « Suivre ce ticket ». Il reste enregistré sur cet appareil.</p></div>`);
 return top+(ADD&&ADD.tk==='new'?form:'')+`<div class="kpi"><div><small>Résultat net</small><span class="num ${net>=0?'up':'dn'}">${net>=0?'+':''}${chf(net)}</span></div><div><small>ROI</small><span class="num ${net>=0?'up':'dn'}">${staked?(net>=0?'+':'')+Math.round(net/staked*100)+' %':'–'}</span></div><div><small>Réussite</small><span class="num">${settled.length?won.length+'/'+settled.length:'–'}</span></div></div>
 ${TK.map((t,i)=>{const od=tkOdds(t),col={live:'var(--live)',win:'var(--win)',lose:'var(--lose)'}[t.s],lab={live:'En cours',win:'Gagné',lose:'Perdu'}[t.s],cls={live:'plv',win:'pw',lose:'pl'}[t.s];
 return `<div class="card tk" style="--c:${col}"><div class="top"><span><b>${t.ty}</b> <small style="color:var(--mute)">${t.id} · ${t.d}</small></span><span class="pill ${cls}">${lab}</span></div>
 <ul>${t.sels.map(x=>`<li><span class="st" style="background:${x.st==='win'?'var(--win)':x.st==='lose'?'var(--lose)':'var(--mute)'}">${x.st==='win'?'✓':x.st==='lose'?'×':'•'}</span><span><b>${esc(x.lab)}</b>${x.od?` <span class="num" style="font-size:15px">${f2(x.od)}</span>`:''}<br><small style="color:var(--mute)">${esc(x.sub||'')}</small></span></li>`).join('')}</ul>
 <div style="display:flex;justify-content:space-between;gap:8px;font-size:14px;border-top:1px solid var(--line);padding-top:8px"><span>Cote <b class="num" style="font-size:17px">${f2(od)}</b> · Mise ${chf(t.stk)}</span><b class="${t.s==='lose'?'dn':t.s==='win'?'up':''}" style="white-space:nowrap">${t.s==='lose'?'−'+chf(t.stk):'Gain '+chf(t.stk*od)}</b></div>
 ${ADD&&ADD.tk===i?addForm():''}
 <div class="cta" style="margin-top:10px">${t.s==='live'?`<button class="btn bsec" data-a="tsmore" data-v="${i}">+ Sélection</button><button class="btn bsec" data-a="tkset" data-v="${i}:win">Gagné</button><button class="btn bsec" data-a="tkset" data-v="${i}:lose">Perdu</button>`:`<button class="btn bsec" data-a="tkset" data-v="${i}:live">Remettre en cours</button><button class="btn bsec" data-a="tkset" data-v="${i}:del">Supprimer</button>`}</div></div>`}).join('')}`}
/* ---- Live > Suivi de ticket ---- */
const pct=x=>Math.round(x*100)+' %';
function scoreBox(p){const s=LS[p.id]||{},ph=matchPhase(p),m=liveMin(p),G=GMIN[p.sp];
 const st=ph==='pre'?`Coup d'envoi ${p.t}`:ph==='end'?'Terminé':ph==='end?'?'Sans doute terminé : indique le score final':p.sp==='foot'?`${Math.floor(m)}'`:p.sp==='nhl'?`${Math.floor(m)}e min (P${Math.min(3,Math.floor(m/20)+1)})`:`${Math.floor(m)}e min (QT${Math.min(4,Math.floor(m/12)+1)})`;
 return `<div class="sbx"><div class="sbt"><span>${p.h[0]}</span><input id="sh-${p.id}" class="inp sc" type="number" min="0" inputmode="numeric" value="${s.h??0}" aria-label="Score ${p.h[0]}"><span>–</span><input id="sa-${p.id}" class="inp sc" type="number" min="0" inputmode="numeric" value="${s.a??0}" aria-label="Score ${p.a[0]}"><span>${p.a[0]}</span></div>
 <div class="sbm"><small>${st}</small><label>Minute <input id="sm-${p.id}" class="inp mn" type="number" min="0" max="${G}" inputmode="numeric" value="${m===null?'':Math.floor(m)}"></label><label class="fin"><input id="sf-${p.id}" type="checkbox" ${s.fin?'checked':''}> Fini</label><button class="btn bp sm" data-a="lsset" data-v="${p.id}">OK</button></div></div>`}
function coAdvice(t,ch,pay){const fv=pay*ch;if(!t.co)return `<p class="coh">Valeur juste de ton ticket maintenant : <b>${chf(fv)}</b>. N'accepte pas de cash-out nettement en dessous.</p>`;
 const r=t.co/fv;return `<div class="alert" style="margin:8px 0 0">${ico(r>=.95?'check':'info')}<span>${r>=1?`<b>Encaisse.</b> L'offre (${chf(t.co)}) vaut plus que ton ticket selon Flair (${chf(fv)}).`:r>=.9?`<b>À toi de voir.</b> L'offre (${chf(t.co)}) est proche de la valeur de ton ticket (${chf(fv)}). Encaisse si tu veux sécuriser.`:`<b>Garde ton ticket.</b> L'offre (${chf(t.co)}) est ${Math.round((1-r)*100)} % sous sa valeur selon Flair (${chf(fv)}).`}</span></div>`}
function tkLive(){const lt=TK.map((t,i)=>[t,i]).filter(([t])=>t.s==='live');
 const head=`<div class="info">${ico('info')}<span>Entre le score réel de tes matchs (appli de l'opérateur, TV, Sofascore) : Flair recalcule la chance de chaque sélection et te dit s'il vaut mieux encaisser. La minute avance seule avec l'horloge.</span></div>`;
 if(!lt.length)return head+`<div class="card empty"><b>Aucun ticket en cours</b><p>Ajoute le ticket que tu as joué pour le suivre ici.</p><button class="btn bp" data-a="goto" data-v="slip:track">Ajouter un ticket</button></div>`;
 return head+lt.map(([t,i])=>{const od=tkOdds(t),pay=t.stk*od,ch=tkChance(t),seen=new Set();
  return `<div class="card tkl"><div class="top"><span><b>${t.ty}</b> <small style="color:var(--mute)">${t.id} · cote ${f2(od)} · mise ${chf(t.stk)}</small></span></div>
  <div class="tkc"><div><small>Chance que le ticket passe</small><span class="num">${pct(ch)}</span></div><div><small>Gain si ça passe</small><span class="num">${chf(pay)}</span></div></div>
  <div class="conf" style="margin:4px 0 10px"><i style="width:${ch*100}%;background:${ch>=.6?'var(--win)':ch>=.3?'var(--gold)':'var(--lose)'}"></i></div>
  ${t.sels.map((x,k)=>{const p=x.m&&MOF(x.m),c=selChance(x),showBox=p&&!seen.has(p.id);if(p)seen.add(p.id);
   return `<div class="tsel"><div class="tsh"><span><b>${esc(x.lab)}</b> <span class="num" style="font-size:14px">${x.od?f2(x.od):''}</span><br><small>${esc(x.sub||'')}</small></span><span class="pill ${x.st==='win'||c>=.999?'pw':x.st==='lose'||c<=.001?'pl':c>=.6?'pw':c>=.3?'pm':'pl'}">${x.st==='win'||c>=.999?'Passée':x.st==='lose'||c<=.001?'Perdue':pct(c)}</span></div>
   ${showBox?scoreBox(p):''}
   ${!p&&!x.st?`<div class="cta" style="margin-top:6px"><button class="btn bsec sm" data-a="sst" data-v="${i}:${k}:win">Passée</button><button class="btn bsec sm" data-a="sst" data-v="${i}:${k}:lose">Perdue</button></div>`:''}</div>`}).join('')}
  <label class="lab" for="co-${i}">Offre de cash-out de l'opérateur (CHF)</label><div class="stake" style="margin-top:0"><input id="co-${i}" type="number" min="0" step="0.1" inputmode="decimal" value="${t.co||''}" placeholder="ex. 24.50"><button data-a="coset" data-v="${i}" style="flex:none;padding:0 14px">Analyser</button></div>
  ${coAdvice(t,ch,pay)}</div>`}).join('')}
/* clicks */
function tkClick(a,v){
 if(a==='tsnew'){ADD={tk:'new',sels:[],m:'',c:''};return 1}
 if(a==='tsmore'){ADD={tk:+v,sels:[],m:'',c:''};return 1}
 if(a==='tsx'){ADD=null;return 1}
 if(a==='tsadd'){tkAdd();return 1}
 if(a==='tssave'){const f=ADD,e=document.getElementById('tsS'),stk=parseFloat((e?e.value:'').replace(',','.'));if(!(stk>0)){toast('Indique ta mise');return 0}
  TK.unshift({id:'T-'+(tkn++),d:fmtDay(new Date(nowT())),ty:f.sels.length>1?'Combiné x'+f.sels.length:'Simple',stk,s:'live',sels:f.sels});saveTK();ADD=null;toast('Ticket enregistré');return 1}
 if(a==='lsset'){const g=id=>document.getElementById(id+'-'+v),p=MOF(v),h=parseInt(g('sh').value)||0,aw=parseInt(g('sa').value)||0,mv=g('sm').value,fin=g('sf').checked;
  LS[v]={h,a:aw,min:mv===''?null:Math.min(GMIN[p.sp],+mv),at:mv===''?null:Date.now(),fin};saveLS();toast('Score enregistré : '+p.h[0]+' '+h+'-'+aw+' '+p.a[0]);return 1}
 if(a==='coset'){const e=document.getElementById('co-'+v),x=parseFloat((e?e.value:'').replace(',','.'));TK[+v].co=x>0?x:null;saveTK();return 1}
 if(a==='sst'){const [i,k,s]=v.split(':');TK[+i].sels[+k].st=s;saveTK();return 1}
 return 0}
document.addEventListener('change',e=>{if(!ADD)return;if(e.target.id==='tsM'){ADD.m=e.target.value;ADD.c='';render(1)}else if(e.target.id==='tsC'){ADD.c=e.target.value;const o=document.getElementById('tsO');render(1)}});
/* live view refresh every 30 s (minute and chances move with the clock) */
setInterval(()=>{if(S.tab==='live'&&S.lseg==='bets'&&!document.activeElement.matches('input,select'))render(1)},30000);
