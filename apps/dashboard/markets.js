/* Lightweight daily view. The classic database is fetched only on explicit navigation. */
(() => {
'use strict';
const params = new URLSearchParams(location.search);
if (params.has('classic')) return;
const root = document.getElementById('markets');
document.body.classList.add('market-mode');
const el = id => document.getElementById('mk-'+id);
const safe = v => String(v ?? '—').replace(/[&<>"']/g, c =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const num = (v,d=2) => Number.isFinite(v) ? v.toFixed(d) : '—';
const signed = v => (v>0?'+':'')+num(v);
const pct = v => v==null?'—':num(v)+'%';
const tone = v => v>0?'pos':v<0?'neg':'';
const amount = (v,unit='%') => `<b class="${tone(v)}">${v==null?'—':signed(v)+unit}</b>`;
const months = ['ม.ค.','ก.พ.','มี.ค.','เม.ย.','พ.ค.','มิ.ย.','ก.ค.','ส.ค.','ก.ย.','ต.ค.','พ.ย.','ธ.ค.'];
const dateText = d => `${Number(d.slice(8,10))} ${months[Number(d.slice(5,7))-1]} ${d.slice(0,4)}`;
const zoned = d => new Date(+new Date(d)+7*3600000).toISOString();
const clock = (d,seconds=false) => d ? zoned(d).slice(11,seconds?19:16) : '—';
const fixtureClock = t => clock(t)+(zoned(t).slice(0,10)>day?' +1':'');
const parts = {design:'ก.ย.–ต.ค. · ฝึก',validation:'พ.ย. · ตรวจสอบ',replay:'ธ.ค. · ย้อนหลัง',late:'พ.ย.–ธ.ค. · หลังช่วงฝึก',forward:'บันทึกล่วงหน้า',monitor:'ติดตามหลังช่วงทดสอบ'};
const labels = {FULL_WIN:'ได้เต็ม',HALF_WIN:'ได้ครึ่ง',PUSH:'คืนทุน',HALF_LOSS:'เสียครึ่ง',FULL_LOSS:'เสียเต็ม'};
const reasons = {window:'ไม่มีราคาในช่วงตัดสินใจ',support:'ฐานไลน์เล็ก หรือราคาและส่วนต่างไม่เข้าเกณฑ์',
  threshold:'WR หรือผลตอบแทนประเมินต่ำกว่าเกณฑ์',limit:'ครบ 5 คู่แล้ว',selected:'ผ่านเกณฑ์จำลอง',
  conflict:'พักข้อมูลที่ขัดแย้งกัน',missing:'ขาดบันทึกก่อนเตะ',
  AMBIGUOUS_OR_MISSING_1X2:'ราคา 1X2 ไม่ครบหรือมีหลายชุด',AMBIGUOUS_OR_MISSING_MAIN_AH:'ยืนยันไลน์ AH หลักไม่ได้',
  AMBIGUOUS_OR_MISSING_MAIN_OU:'ยืนยันไลน์ O/U หลักไม่ได้',NOT_PREMATCH_WITH_ODDS:'ไม่มีราคาก่อนแข่ง',
  BOOKMAKER_NOT_ACTIVE:'เจ้ามือปิดราคา',MASTER_CLUB_UNMAPPED:'ยังยืนยันรหัสทีมไม่ได้',
  KICKOFF_NOT_FUTURE:'ถึงเวลาแข่งแล้ว',API_REQUEST_FAILED:'รับข้อมูลไม่สำเร็จ',NO_VERIFIED_PREMATCH_QUOTES:'ไม่มีราคาที่ผ่าน',
  ZERO_USABLE_FIXTURES:'ไม่มีคู่ในขอบเขต',RESEARCH_V2_OBSERVED:'เก็บราคาแล้ว'};
const marketNames = {ft:'ผลเต็มเวลา',ou:'สูงต่ำเต็มเวลา',ah:'AH เต็มเวลา',btts:'ทั้งสองทีมทำประตู',home:'ประตูเจ้าบ้าน',
  away:'ประตูทีมเยือน',ht:'สูงต่ำครึ่งแรก',ha:'AH ครึ่งแรก',corners:'เตะมุมเต็มเวลา',cards:'ใบลงโทษเต็มเวลา'};
const columns = key => key==='ft'?['เหย้า','เสมอ','เยือน']:key==='btts'?['ใช่','ไม่']:['ah','ha'].includes(key)?['เหย้า','เยือน']:['สูง','ต่ำ'];
const sideText = v => v==='O'?'สูง':'ต่ำ';
const opt = (value,label,on) => `<option value="${safe(value)}" ${on?'selected':''}>${safe(label)}</option>`;
const splitNames = ['ได้เต็ม','ได้ครึ่ง','คืนทุน','เสียครึ่ง','เสียเต็ม'];
const paths = {
  pitch:'M2 5h20v14H2z M12 5v14 M2 9h3v6H2 M22 9h-3v6h3 M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  chart:'M3 3v18h18 M7 15l4-5 4 2 6-7 M16 5h5v5',
  list:'M8 5h13M8 12h13M8 19h13 M3 5h.5 M3 12h.5 M3 19h.5',
  day:'M3 5h18v16H3z M7 3v4m10-4v4 M3 10h18 M8 15h2m4 0h2',
  arrow:'M5 12h14m-6-6 6 6-6 6',
  down:'M5 9l7 7 7-7', left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',
  download:'M12 3v12 M7 10l5 5 5-5 M3 16v5h18v-5',time:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M12 7v5l3 2'
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
const table = (heads,rows) => `<div class="grid-scroll"><table><thead><tr>${heads.map(t=>`<th>${t}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(v=>`<td>${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const pill = (v,k='') => `<span class="tag ${k}">${safe(v)}</span>`;
const groupName = g => [g.country,g.league].filter(Boolean).join(' · ');
const title = g => `${safe(g.home)} <small>พบ</small> ${safe(g.away)}`;
const getPick = g => g.signals?.[index.primary];
const grade = s => s ? `<span class="${tone(s[1])}">${labels[s[0]]} ${signed(s[1])}</span>` : 'รอ FT';
const panel = (name,body,open=false) => `<details class="panel" ${open?'open':''}><summary>${name}${icon('down')}</summary><div class="inner">${body}</div></details>`;
const fair = prices => {const inv=prices.map(p=>1/p),sum=inv.reduce((a,b)=>a+b,0);return {p:inv.map(x=>100*x/sum),margin:100*(sum-1)}};
let index, day, section, current, serial=0, focus='', mode='all', stage='late', compare='replay', cache=new Map();
const get = async path => {
  const response=await fetch('markets/'+path+'.json'+(index?'?build='+encodeURIComponent(index.built):''),{cache:'no-store'});
  if(!response.ok)throw Error('missing resource');
  return response.json();
};
function dates() {
  const i=index.days.findIndex(r=>r.day===day);
  return `<div class="calendar"><button aria-label="วันก่อน" data-day="${index.days[i+1]?.day||''}" ${i+1>=index.days.length?'disabled':''}>${icon('left')}</button>
    <select id="mk-date" aria-label="วันฟุตบอล">${index.days.map(r=>opt(r.day,dateText(r.day),day===r.day)).join('')}</select>
    <button aria-label="วันถัดไป" data-day="${index.days[i-1]?.day||''}" ${i<1?'disabled':''}>${icon('right')}</button></div>`;
}
function series(window) {
  return index.ledger.filter(t=>window==='late'?['validation','replay'].includes(t.stage):t.stage===window);
}
function spark(window) {
  const points=[0];
  for(const t of series(window)) if(t.result)points.push(points.at(-1)+t.result[1]);
  if(points.length<2)return '<p>รอผลยืนยัน</p>';
  const lo=Math.min(...points),hi=Math.max(...points);
  const y=v=>+(64-(v-lo)/(hi-lo||1)*56).toFixed(2);
  const line=points.map((v,i)=>num(i*300/(points.length-1),1)+','+y(v)).join(' ');
  return `<svg role="img" aria-label="กำไรสะสมตามลำดับราคาที่ล็อก" viewBox="0 0 300 70" preserveAspectRatio="none" class="spark">
   <defs><linearGradient id="fill" x2="0" y2="1"><stop stop-color="#46e4bd" stop-opacity=".35"/><stop offset="100%" stop-color="#46e4bd" stop-opacity=".01"/></linearGradient></defs>
   <line x1="0" x2="300" y1="${y(0)}" y2="${y(0)}" stroke="#94aebe" stroke-dasharray="4 4"/>
   <polygon points="0,70 ${line} 300,70" fill="url(#fill)"/><polyline points="${line}" stroke="#5ce8c3" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round" fill="none"/></svg>`;
}
function statsBox(window) {
  const s=index.diagnostics[window];
  const unit=(k,v)=>`<div><small>${k}</small><strong>${v}</strong></div>`;
  return `<div class="overview"><div class="lead-row"><strong>${index.version} · ${['forward','monitor'].includes(window)?'ผลทดสอบล่วงหน้า':'ผลจำลองย้อนหลัง'} · ${parts[window]}</strong>${pill('ทดสอบเท่านั้น','ghost')}</div>
   <div class="totals">${unit('อัตราชนะ',pct(s.wr))}${unit('ROI',amount(s.roi))}${unit('ทราบผล',s.n+' คู่')}
   <div class="mini"><small>กำไรสะสม ${s.n?signed(s.pnl):'—'} หน่วย</small>${spark(window)}</div></div>
   <div class="scope">${s.ci?'ช่วง ROI 95% จากการสุ่มซ้ำรายวัน '+signed(s.ci[0])+'% ถึง '+signed(s.ci[1])+'%':'ยังมีวันแข่งขันไม่พอประเมินช่วง ROI'} · รอผล ${s.missing} คู่ · สูง ${s.over} / ต่ำ ${s.n-s.over}</div></div>`;
}
function nav() {
  root.innerHTML=`<header><div class="wrap"><a class="brand" href="./"><span>${icon('pitch')}</span>Football Odds <b>Scanner</b></a>
    <nav>${[['daily','day','รายวัน'],['lab','chart','ทดสอบเงื่อนไข'],['log','list','ประวัติคัด']].map(([k,i,l])=>`<button data-nav="${k}" aria-pressed="${section===k}">${icon(i)}${l}</button>`).join('')}</nav>
    <a class="classic" href="?classic=1&day=${day}">S1–S4 ${icon('arrow')}</a></div></header>
    <main class="wrap"><div class="stamp"><span>PINNACLE &nbsp; / &nbsp; O/U &nbsp; · &nbsp; เวลาไทย</span><span>${icon('time')} สร้างรายงาน ${dateText(zoned(index.built))} · ${clock(index.built)}</span></div><div id="mk-view" aria-live="polite"></div>
    <footer>ราคา Pinnacle ก่อนแข่งจาก OddsPapi · จำนวน ${index.fixtures.toLocaleString('en')} คู่ ${index.observations.toLocaleString('en')} รายการ · <a href="monitor.html">สถานะระบบ</a> · <a href="research-lab.html">Research Lab</a>
    <p>ข้อมูลเพื่อการวิจัย ราคาสแกนล่าสุดอาจต่างจากราคาปิดและราคาที่ทำรายการได้จริง</p></footer></main>`;
}
function explainExtras(rows) {
  if(!rows.some(r=>r.extra))return '<p class="hint">ยังไม่มีราคาเสริมที่ตรวจสอบได้สำหรับคู่นี้</p>';
  return `<details class="refs"><summary>เปิดตลาดเสริมและเวลาที่ราคาเปลี่ยน ${icon('down')}</summary>
  <p>เรียงตามเวลาไทย เครื่องหมาย ● หมายถึงไลน์หลักที่ระบุครบทั้งสองฝั่ง เวลาเจ้ามือและเวลาฟีดเป็นเวลาที่มีการเปลี่ยนราคา</p>${rows.filter(r=>r.extra).map(r=>
    `<details><summary>${clock(r.at,true)} · ${Object.keys(r.extra).length} ตลาด</summary>${Object.entries(r.extra).filter(([k])=>marketNames[k]).map(([k,quotes])=>`<h4>${marketNames[k]}</h4>${table(['ไลน์',...columns(k),'เจ้ามือเปลี่ยน','ฟีดเปลี่ยน'],quotes.map(q=>[
      (q.main?'● ':'')+(['btts','ft'].includes(k)?'—':safe(q.line)),...q.prices.map(v=>num(v,3)),
      ...[q.book_ms,q.feed_ms].map(ts=>ts.map(d=>d?zoned(d).slice(5,10)+' '+clock(d,true):'—').join(' / '))]))}`).join('')}</details>`).join('')}</details>`;
}
function timeline(g) {
  const scans=g.scans, entry=scans.find(s=>s.at===g.decision), pick=getPick(g);
  const sel = s => `${s===entry?'◆ ':''}${clock(s.at,true)}`;
  const one = s => fair(s.x);
  const move=(s,i,k)=> {
    if(!i||g.conflict)return '—';
    const prev=scans[i-1];
    if(s.ou[0]!==prev.ou[0])return 'ต่างไลน์';
    const delta=s.ou[k]-prev.ou[k];
    return '<b class="'+tone(delta)+'">'+(delta>0?'+':'')+num(delta,3)+'</b>';
  };
  return `<div class="note"><b>${safe(reasons[g.why])}</b> ${entry?'· รอบตัดสินใจ '+clock(entry.at,true)+' น. '+(pick?pill(sideText(pick)+' '+entry.ou[0]+' @ '+num(entry.ou[pick==='O'?1:2],3),'teal'):''):''}
    ${Object.entries(g.estimates||{}).map(([k,e])=>`<span>${sideText(k)} · WR ประเมิน ${pct(e.wr)} · EV เผื่อราคาลด ${pct(e.ev)}</span>`).join('')}</div>
  <h4>สูงต่ำเต็มเวลา · เปรียบเทียบเฉพาะไลน์เดียวกัน</h4>
  ${table(['เก็บจริง','ก่อนเตะ (นาที)','ไลน์','สูง','ต่ำ','Δ สูง','Δ ต่ำ','ส่วนต่าง','ผลสูง (u)','ผลต่ำ (u)'],scans.map((s,i)=>[
    sel(s),num(s.lead,1),s.ou[0],num(s.ou[1],3),num(s.ou[2],3),move(s,i,1),move(s,i,2),pct(fair(s.ou.slice(1)).margin),grade(s.settled?.[0]),grade(s.settled?.[1])]))}
  <h4>แฮนดิแคปทั้งสองฝั่ง · AH</h4>
  ${table(['เก็บจริง','ไลน์เหย้า','น้ำเหย้า','ไลน์เยือน','น้ำเยือน','ส่วนต่าง','เวลาเป้าหมาย'],scans.map(s=>[sel(s),signed(s.ah[0]),num(s.ah[1],3),signed(-s.ah[0]),num(s.ah[2],3),pct(fair(s.ah.slice(1)).margin),clock(s.target)]))}
  <h4>1X2 · สัดส่วนหลังหักส่วนต่างเจ้ามือ</h4>
  ${table(['เก็บจริง','เหย้า','เสมอ','เยือน','% เหย้า','% เสมอ','% เยือน','ส่วนต่าง','เต็ง'],scans.map(s=>[sel(s),...s.x.map(v=>num(v,3)),...one(s).p.map(pct),pct(one(s).margin),s.x[0]===s.x[2]?'เท่ากัน':s.x[0]<s.x[2]?'เหย้า':'เยือน']))}
  <p class="hint">◆ รอบตัดสินใจ · เลื่อนตารางเพื่อดูครบทุกช่อง · ผลได้เสียต่อ 1 หน่วย</p>
  ${explainExtras(scans)}
  <p class="hint">รหัสคู่ ${safe(g.fixture_id)} · สโมสร ${safe(g.home_club_id)} / ${safe(g.away_club_id)} · Flashscore ${safe(g.flashscore_id)}</p>
  <a href="?classic=1&day=${day}&team=${encodeURIComponent(g.home)}">สถิติสะสมและตัวกรอง S1–S4 ↗</a>`;
}

function changes(g){
  if(g.conflict||g.scans.length<2)return [];
  const a=g.scans[0],b=g.scans.at(-1),f=[];
  if(a.ou[0]!==b.ou[0])f.push('line');
  else if(a.ou[1]===b.ou[1]&&a.ou[2]!==b.ou[2])f.push('under');
  if((a.x[0]-a.x[2])*(b.x[0]-b.x[2])<0)f.push('flip');
  return f;
}
function fixture(g) {
  const last=g.scans.at(-1),p=getPick(g),r=g.scans.find(x=>x.at===g.decision);
  const mark=changes(g).map(k=>pill({line:'ไลน์ขยับ',under:'น้ำต่ำขยับ',flip:'เปลี่ยนทีมเต็ง'}[k])).join(' ');
  return `<details class="match ${p?'chosen':''}" data-fid="${safe(g.fixture_id)}">
   <summary><span class="when">${fixtureClock(g.kickoff)}<small>${g.ft?'FT '+g.ft.join('–'):g.scans.length+' รอบ'}</small></span>
    <span class="names">${title(g)}<small>${safe(groupName(g))} · ${clock(last.at)} น. ${mark}</small></span>
    <span class="prices"><span>ไลน์ <b>${last.ou[0]}</b></span><span>สูง <b>${num(last.ou[1],3)}</b></span><span>ต่ำ <b>${num(last.ou[2],3)}</b></span></span>
    <span class="status">${p?pill('จำลอง '+sideText(p)+' '+r.ou[0]+' @ '+num(r.ou[p==='O'?1:2],3),'teal'):g.why==='conflict'?pill('ข้อมูลขัดแย้ง','warn'):'ดูราคา'}</span>${icon('down')}</summary><div class="inner"></div></details>`;
}
function drawMatches(){
  if(!current||!el('games'))return;
  const search=el('search').value.trim().toLowerCase();
  const league=el('league').value;
  const ms=current.fixtures.filter(g=>{
    if(![g.home,g.away,g.country,g.league,g.fixture_id].join(' ').toLowerCase().includes(search))return false;
    if(league&&league!==groupName(g))return false;
    if(mode==='all')return true;
    if(mode==='early')return Date.parse(g.kickoff)>Date.now();
    if(mode==='extra')return g.scans.some(s=>s.extra);
    if(mode==='picked')return !!getPick(g);
    if(mode==='O'||mode==='U')return getPick(g)===mode;
    return changes(g).includes(mode);
  });
  el('count').textContent=ms.length+' / '+current.matches+' คู่';
  el('games').innerHTML=ms.map(fixture).join('')||'<div class="empty">ไม่มีคู่ตรงตัวกรองนี้</div>';
  if(focus){
    const node=[...el('games').children].find(x=>x.dataset.fid===focus);
    if(node){node.open=true;node.scrollIntoView({block:'start'})}
    focus='';
  }
}
function showDay(d){
  const prior=index.days.find(v=>v.matches&&v.day<day);
  const count=d.paper.n+d.paper.missing;
  const list=d.fixtures.filter(getPick);
  const currentLabel=['forward','monitor'].includes(d.period)?'บันทึกล่วงหน้า':'จำลองย้อนหลัง';
  const slot=d.slots.at(-1);
  const emptyText=d.rejected?'ราคาไม่ผ่านการตรวจสอบ':'ยังไม่มีราคาในขอบเขต';
  const excluded=d.excluded.map(g=>`<div class="excluded"><div><strong>${title(g)}</strong><small>${safe(groupName(g))} · เตะ ${g.kickoff&&Number.isFinite(Date.parse(g.kickoff))?fixtureClock(g.kickoff):'—'} · สแกน ${clock(g.at)}</small></div>${pill(reasons[g.why]||g.why,'warn')}${g.extra?explainExtras([g]):''}</div>`).join('');
  const stale=day===index.days[0].day && day!==new Date(Date.now()+3600000).toISOString().slice(0,10);
  const status=`<div class="summarybox"><div class="lead-row"><h2>${d.matches?'ผลคัดประจำวัน':emptyText}</h2>${pill('ยังไม่มีคู่ผ่านเกณฑ์เงินจริง','warn')}</div>
    <div class="counters"><span>ราคาครบ <b>${d.matches}</b> คู่</span><span>รายการราคา <b>${d.observations}</b></span><span>FT ยืนยัน <b>${d.ft}</b></span><span>${currentLabel} <b>${count}</b> คู่</span></div>
    ${list.length?`<div class="selections">${list.map(g=>{
      const s=g.scans.find(r=>r.at===g.decision),k=getPick(g)==='O'?0:1;
      return `<button data-fix="${safe(g.fixture_id)}"><b>${title(g)}</b><span>${sideText(getPick(g))} ${s.ou[0]} @ ${num(s.ou[k+1],3)} · ${clock(g.decision)}</span><span>${grade(s.settled?.[k])}</span></button>`;
    }).join('')}</div>`:''}
    ${count>list.length?'<p>มีรายการพักตรวจสอบตัวตนหรือผลแข่ง</p>':''}
    ${!d.matches&&prior?`<button class="linkbtn" data-day="${prior.day}">ดูวันก่อนที่มีราคา · ${dateText(prior.day)} ${icon('arrow')}</button>`:''}
    <div class="subline">${slot?'รอบท้าย '+clock(slot.actual_observed_at||slot.scheduled_target_at)+' · '+safe(reasons[slot.reason]||slot.reason||slot.state):'ไม่มีบันทึกรอบสแกน'}${stale?' · ยังไม่มีรายงานของวันฟุตบอลปัจจุบัน':''}</div></div>`;
  const availableLeagues=[...new Set(d.fixtures.map(groupName))].sort();
  const filters=`<div class="matchbox"><div class="lead-row"><h2>ราคาล่าสุดรายคู่</h2><small id="mk-count"></small></div>
    <div class="controls"><input type="search" id="mk-search" aria-label="ค้นหาชื่อทีมหรือประเทศ" placeholder="ค้นหาทีม ประเทศ หรือรหัสคู่">
      <select id="mk-league" aria-label="ลีก"><option value="">ทุกลีก</option>${availableLeagues.map(l=>opt(l,l)).join('')}</select>
      <select id="mk-mode" aria-label="เงื่อนไข">${Object.entries({all:'ทุกคู่',early:'ยังไม่เตะ',picked:'ผ่านเกณฑ์จำลอง',O:'จำลองสูง',U:'จำลองต่ำ',line:'ไลน์ O/U เปลี่ยน',under:'น้ำต่ำขยับฝั่งเดียว',flip:'สลับทีมเต็ง',extra:'มีตลาดเสริม'}).map(([k,v])=>opt(k,v,k===mode)).join('')}</select>
    <button class="soft" data-action="reset">ล้างตัวกรอง</button></div><div id="mk-games"></div></div>`;
  el('view').innerHTML=`<div class="pagehead"><h1>ตลาดบอลรายวัน</h1>${dates()}</div>
    <div class="dashrow">${status}${statsBox(index.diagnostics.monitor.n?'monitor':index.diagnostics.forward.n?'forward':'late')}</div>
    ${d.matches?filters:''}
    ${excluded?panel('ราคาไม่ผ่านในบางรอบ · '+d.rejected+' คู่ รวม '+d.excluded.length+' รายการ',excluded,!d.matches):''}
    ${d.slots.length?panel('ตรวจรอบสแกน · '+d.slots.length+' รอบ',table(['รอบไทย','พบ','ราคาครบ','สถานะ'],d.slots.map(s=>[clock(s.actual_observed_at||s.scheduled_target_at,true),s.football_day_fixtures??'—',s.strict_snapshots??'—',safe(reasons[s.reason]||s.reason||s.state)])),!d.matches):''}
    <p class="hint">วันฟุตบอลนับรวมคู่หลังเที่ยงคืนถึงก่อน 06.00 น. สัญลักษณ์ +1 คือวันถัดไป · ดูรายคู่เพื่อเทียบราคาทุกรอบ</p>`;
  drawMatches();
}
function method(){
  return `<div class="guide"><h3>เลือกคู่จากข้อมูลที่รู้ก่อนแข่ง</h3><ol>
    <li>ใช้ราคา Pinnacle ที่ยืนยันครบ 1X2, AH และ O/U รอบแรกที่เหลือ 30–240 นาทีก่อนเตะ ล็อกหนึ่งครั้งต่อคู่</li>
    <li>ฝึกแบบจำลองด้วย 1,659 คู่ถึงสิ้น ต.ค. 2026 ใช้ความน่าจะเป็นหลังหักส่วนต่าง การเปลี่ยนไลน์ ค่าน้ำสองฝั่ง โอกาสเสมอและระดับความเป็นต่อ ปรับตามสัดส่วนได้ครึ่ง เสียครึ่ง และคืนทุนของไลน์นั้น</li>
    <li>ต้องมีตัวอย่างฝึกอย่างน้อย 150 คู่ที่ไลน์นั้น ค่าน้ำ 1.80–2.20 ส่วนต่าง O/U 0–4.5% อัตราชนะประเมินอย่างน้อย 52% และผลตอบแทนคาดหมายอย่างน้อย 1% หลังลดค่าน้ำ 0.02</li>
    <li>ล็อกตามเวลาที่พบก่อน หากเวลาเดียวกันเลือกผลตอบแทนประเมินสูงกว่าก่อน จำกัด 5 คู่ต่อวันสำหรับแบบจำลองเท่านั้น วิธีเทียบอื่นแสดงทุกคู่ที่เข้าเงื่อนไข</li>
  </ol><p>สัดส่วนชนะนับได้เต็มและได้ครึ่ง หารทุกคู่ที่ทราบผลรวมคืนทุน ROI คิดกำไรสุทธิที่ราคาจริงต่อเงินจำลอง 1 หน่วยต่อคู่ที่ทราบผล</p>
  <p>ข้อมูลถึง 24 ธ.ค. 2026 เคยใช้สำรวจแล้ว ช่วงตรวจสอบใช้ข้อมูล พ.ย. หลังฝึก และช่วงทบทวนใช้ ธ.ค. บันทึกนัดใหม่แยกตั้งแต่ ${dateText(index.start)} ถึง ${dateText(index.end)} โดยไม่เติมคู่ที่ไม่มีบันทึกตอนสแกน</p>
  <p>ยังไม่มีสิทธิ์คัดเงินจริง ต้องผ่านการทดสอบตัวอย่างใหม่ ความคงที่ข้ามลีกและฤดูกาล ความเสี่ยง และการยืนยันราคาซื้อได้จริงก่อน</p></div>`;
}
function research(){
  const primary=index.research[index.primary];
  const cols=['แนวทาง','ทราบผล','รอ','WR','ROI','สุทธิ (u)','ช่วง ROI 95%','ลีกบวก','ขาดทุนสูงสุด (u)','แพ้ติดกัน',...splitNames];
  if(compare==='validation')cols.push('q');
  const keys=[index.primary,...Object.keys(index.rules).filter(k=>k!==index.primary)];
  const rows=keys.map(k=>{
    const r=index.research[k][compare];
    return [safe(index.rules[k]),r.n,r.missing,pct(r.wr),amount(r.roi),r.n?signed(r.pnl):'—',r.ci?r.ci.map(signed).join(' ถึง '):'—',r.positive+'/'+r.leagues,num(r.dd),r.losses,...r.split,...(compare==='validation'?[num(r.q,3)]:[])];
  });
  el('view').innerHTML=`<div class="pagehead"><h1>ทดสอบเงื่อนไข</h1>${pill('วิจัยเท่านั้น','warn')}</div>
    <div class="sheet"><h2>ผลแบบจำลอง ${safe(index.version)} แยกตามเวลา</h2>
    ${table(['ช่วง','ทราบผล','รอ','WR','ROI','กำไร (u)','สูง / ต่ำ','ROI เมื่อลดน้ำ 0.02'],['design','validation','replay','forward','monitor'].map(k=>{
      const t=index.diagnostics[k];return [parts[k],t.n,t.missing,pct(t.wr),amount(t.roi),t.n?signed(t.pnl):'—',t.over+' / '+(t.n-t.over),amount(t.stress)]
    }))}
    <p>คู่จำลองช่วงฝึก ${primary.design.n}/150 · ตรวจสอบ ${primary.validation.n}/80 · นัดใหม่ ${primary.forward.n}/40 · จำนวนขั้นต่ำเป็นเพียงหนึ่งในเกณฑ์ตรวจสอบ</p>
    <p>ทดสอบหลายวิธีพร้อมกัน · q ของแบบจำลองเดือน พ.ย. ${num(primary.validation.q,3)} เทียบกับเกณฑ์ 0.10 · รูปแบบที่ผ่านขั้นต้น ${Object.values(index.research).filter(v=>v.screen).length}/${keys.length}</p></div>
    <div class="sheet"><div class="lead-row"><h2>เปรียบเทียบ ${keys.length} วิธี</h2><select id="mk-compare" aria-label="ช่วงทดสอบ">${['design','validation','replay','forward','monitor'].map(k=>opt(k,parts[k],k===compare)).join('')}</select></div>
    ${table(cols,rows)}<p>เลื่อนดูผลทั้งห้าแบบ · หลายวิธีอาจเลือกคู่เดียวกัน ห้ามรวมจำนวนข้ามแถว · ช่วง 95% สุ่มซ้ำตามวันฟุตบอล อาจกว้างเมื่อมีข้อมูลน้อย</p></div>
    ${panel('วิธีคัดและเกณฑ์ก่อนใช้งาน',method(),true)}
    ${panel('แหล่งข้อมูลและข้อจำกัด',`<p>${index.counts.reference_rows} รายการมีราคาเสริมครบอย่างน้อยหนึ่งตลาด แยกจากไลน์หลัก ข้อมูลเก่าที่เทียบได้จำกัดเฉพาะรอบที่เก็บคำตอบดิบไว้</p><p>ข้อมูลขัดแย้ง ${index.counts.conflict||0} คู่ · รายการขาดบันทึกหรือพ้นช่วงทดสอบ ${index.counts.unrecorded||0} · รูปแบบในทะเบียนที่อนุมัติ ${index.registry??'ตรวจไม่ได้'}</p>
    <p>ผลราคาเทียบรอบสุดท้ายใช้ไลน์เดิมเท่านั้น อาจห่างจากเวลาเตะ ไม่มีการนำราคาในอนาคตมาใช้คัด</p>`)}`;
}
function logPage(){
  const s=index.diagnostics[stage],ts=series(stage).reverse();
  el('view').innerHTML=`<div class="pagehead"><h1>ประวัติคัดจำลอง</h1><select aria-label="ช่วงบันทึก" id="mk-stage">${['late','design','validation','replay','forward','monitor'].map(k=>opt(k,parts[k],k===stage)).join('')}</select></div>
  <div class="dashrow logrow">${statsBox(stage)}<div class="summarybox"><h2>ผลได้เสียแยกตามราคา</h2>
    <div class="split">${splitNames.map((k,i)=>`<span>${k}<b>${s.split[i]}</b></span>`).join('')}</div>
    <p>ขาดทุนจากจุดสูงสุด ${num(s.dd)} หน่วย · แพ้ติดกันสูงสุด ${s.losses} คู่</p>
    <small>ส่วนต่างเฉลี่ยเทียบราคาสแกนรอบท้ายที่ไลน์เดิม ${s.repriced} คู่ ${amount(s.proxy)} · ยังยืนยันราคาปิดไม่ได้</small>
  </div></div>
  <div class="sheet"><div class="lead-row"><h2>รายการคัด ${ts.length} คู่</h2><button data-action="export" class="soft" ${!ts.length?'disabled':''}>${icon('download')} CSV</button></div>
  ${ts.length?table(['วันฟุตบอล','คู่แข่งขัน','ฝั่ง','น้ำ','ล็อก','FT','ผลต่อ 1 หน่วย','WR ประเมิน','EV ประเมิน','เทียบรอบท้าย'],ts.map(t=>[
    `<button class="linkbtn" data-day="${t.day}" data-focus="${safe(t.fixture_id)}">${dateText(t.day)}</button>`,title(t),sideText(t.side)+' '+t.line,num(t.price,3),clock(t.at),t.ft?.join('–')||'—',grade(t.result),pct(t.estimate.wr),pct(t.estimate.ev),amount(t.proxy)])):'<p>ยังไม่มีรายการทดสอบล่วงหน้า ช่วงเก็บผล '+dateText(index.start)+' ถึง '+dateText(index.end)+'</p>'}
  <p>แตะวันที่เพื่อดูราคาก่อนเตะ · เลื่อนตารางด้านข้างเพื่อดูผลเพิ่มเติม · ผลช่วงฝึกอาจสูงเกินจริง</p></div>`;
}

function csv(){
  const header=['football_day','fixture_id','home','away','country','league','kickoff_BKK','period','pre_recorded','observed_BKK','side','line','odds','FT','settlement','profit_units','expected_WR_pct','stressed_EV_pct','last_same_line_move_pct'];
  const rows=series(stage).map(t=>[t.day,t.fixture_id,t.home,t.away,t.country,t.league,zoned(t.kickoff).slice(0,19),t.stage,t.locked,zoned(t.at).slice(0,19),t.side,t.line,t.price,t.ft?.join('-'),t.result?.[0],t.result?.[1],t.estimate.wr,t.estimate.ev,t.proxy]);
  const cell=x=>'"'+(typeof x==='string'&&/^\s*[-+=@]/.test(x)?"'":"")+String(x??'').replaceAll('"','""')+'"';
  const data=[header,...rows].map(row=>row.map(cell).join(',')).join('\r\n');
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob(['\uFEFF'+data],{type:'text/csv;charset=utf-8;'}));
  a.download='ou-p2-'+stage+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
async function render(){
  const token=++serial;
  current=null;
  nav();
  history.replaceState(null,'','?view='+section+'&day='+day);
  if(section==='lab')return research();
  if(section==='log')return logPage();
  el('view').innerHTML='<div class="loadbox">กำลังอ่านรอบสแกน…</div>';
  try{
    const data=cache.get(day)||await get(day);
    if(serial!==token)return;
    if(data.built!==index.built||data.day!==day)throw Error('version mismatch');
    if(cache.size>=5)cache.delete(cache.keys().next().value);
    cache.set(day,data);current=data;showDay(data);
  }catch(err){
    if(serial===token)el('view').innerHTML='<p class="loadbox">ไฟล์รายวันไม่พร้อมหรือคนละรุ่น <a href="">โหลดใหม่</a></p>';
  }
}
function go(d, fid=''){
  if(!fid)window.scrollTo(0,0);
  section='daily';day=d;focus=fid;mode='all';render();
}
root.addEventListener('toggle',e=>{
  const m=e.target;
  if(!m.open||!m.dataset.fid||!current||!m.isConnected)return;
  const box=m.querySelector('.inner');
  if(!box.childElementCount)box.innerHTML=timeline(current.fixtures.find(g=>g.fixture_id===m.dataset.fid));
},true);
root.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(!b||b.disabled)return;
  const d=b.dataset;
  if(d.nav){section=d.nav;render();window.scrollTo(0,0)}
  if(d.day)go(d.day,d.focus);
  if(d.fix){focus=d.fix;mode='all';showDay(current)}
  if(d.action==='reset'){mode='all';showDay(current)}
  if(d.action==='export')csv();
});
root.addEventListener('input',e=>{if(e.target===el('search'))drawMatches()});
root.addEventListener('change',e=>{
  const t=e.target;
  if(t===el('date'))go(t.value);
  if(t===el('mode')){mode=t.value;drawMatches()}
  if(t===el('league'))drawMatches();
  if(t===el('compare')){compare=t.value;research()}
  if(t===el('stage')){stage=t.value;logPage()}
});
async function checkUpdate(){
  if(!index || document.hidden || el('update'))return;
  try{
    const response=await fetch('markets/index.json',{cache:'no-store'});
    if(!response.ok)return;
    const latest=await response.json();
    if(Date.parse(latest.built)>Date.parse(index.built)){
      el('view').insertAdjacentHTML('afterbegin','<a id="mk-update" class="note" style="display:block" href="./">มีรอบใหม่แล้ว · เปิดรายงานล่าสุด ↗</a>');
    }
  }catch{ /* Keep the timestamped prior report visible during transient outages. */ }
}
setInterval(checkUpdate,300000);
document.addEventListener('visibilitychange',checkUpdate);
get('index').then(data=>{
  if(data.version!=='OU-P2'||!data.days?.length||data.production_allowed!==false)throw Error('invalid market index');
  index=data;
  if(index.ledger.some(t=>t.locked))stage=index.ledger.at(-1).stage;
  day=index.days.find(x=>x.day===params.get('day'))?.day||index.days[0].day;
  section=['log','lab'].includes(params.get('view'))?params.get('view'):'daily';
  return render();
}).catch(()=>{
  root.innerHTML='<div class="loadbox">ยังโหลดข้อมูลรายวันไม่ได้ <a href="">ลองใหม่</a> · <a href="?classic=1">เปิด S1–S4</a></div>';
});
})();
