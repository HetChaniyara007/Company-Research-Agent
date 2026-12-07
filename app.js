const $=s=>document.querySelector(s)
const field=$('input'), result=$('#result'), info=$('#status'), options=$('#options')
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const link=(url,label)=>/^https?:\/\//i.test(url)?'<a target="_blank" rel="noopener noreferrer" href="'+esc(url)+'">'+esc(label)+'</a>':esc(label)
const clean=s=>s.replace(/\[[^\]]*]/g,'').replace(/\s+/g,' ').trim()
const cut=(s,n)=>s.length>n?s.slice(0,n).replace(/\s+\S*$/,'')+'…':s
let version=0
const menu=$('#suggestions')
const storageKey='fieldnote.recent.v1'
const companies=['Infosys','Microsoft','Tata Motors','FuelON Bharat','Reliance Industries','Apple Inc.','Google','Amazon','Tesla, Inc.','Nvidia','Meta Platforms','OpenAI','Tata Consultancy Services','Tata Steel','Tata Power','Wipro','HCLTech','Tech Mahindra','Mahindra & Mahindra','HDFC Bank','ICICI Bank','State Bank of India','Axis Bank','Adani Group','Bharti Airtel','Jio','Zomato','Swiggy','Flipkart','Paytm','Indian Oil Corporation','Bharat Petroleum','Hindustan Petroleum','Bajaj Finance','Maruti Suzuki','ITC Limited','Samsung Electronics','Netflix','Adobe Inc.','IBM','Intel','Salesforce','Oracle Corporation','Accenture','Deloitte','Uber','Spotify']
let recent=[],active=-1
try{
 const saved=JSON.parse(localStorage.getItem(storageKey))
 if(Array.isArray(saved))recent=saved.filter(x=>typeof x==='string'&&x.trim()).slice(0,10)
}catch{/* Browsers may disable local storage. */}
function remember(name){
 recent=[name,...recent.filter(x=>x.toLowerCase()!==name.toLowerCase())].slice(0,10)
 try{localStorage.setItem(storageKey,JSON.stringify(recent))}catch{/* Session only. */}
}
function closeMenu(){
 active=-1
 menu.hidden=true
 field.setAttribute('aria-expanded','false')
 field.removeAttribute('aria-activedescendant')
}
function suggest(){
 closeMenu()
 const query=field.value.trim().toLowerCase()
 const seen=new Set()
 const matches=[...recent,...companies].filter(name=>{
  const key=name.toLowerCase()
  if(seen.has(key)||!key.includes(query))return false
  seen.add(key)
  return true
 }).sort((a,b)=>Number(b.toLowerCase().startsWith(query))-Number(a.toLowerCase().startsWith(query)))
 menu.replaceChildren()
 for(const name of matches.slice(0,6)){
  const item=document.createElement('button')
  item.type='button'
  item.tabIndex=-1
  item.id='choice-'+menu.children.length
  item.setAttribute('role','option')
  item.setAttribute('aria-selected','false')
  item.textContent=name
  item.onmousedown=e=>e.preventDefault()
  item.onclick=()=>search(name)
  menu.append(item)
 }
 if(menu.childElementCount){
  menu.hidden=false
  menu.scrollTop=0
  field.setAttribute('aria-expanded','true')
 }
}
field.oninput=field.onfocus=field.onmouseenter=field.onclick=suggest
$('form').onmouseleave=()=>{if(document.activeElement!==field)closeMenu()}
document.addEventListener('pointerdown',e=>{if(!e.target.closest('form'))closeMenu()})
field.onkeydown=e=>{
 if(e.key==='Escape'||e.key==='Tab'){closeMenu();return}
 if(e.key==='Enter'&&active>=0){e.preventDefault();menu.children[active].click();return}
 if(!['ArrowDown','ArrowUp'].includes(e.key))return
 e.preventDefault()
 if(menu.hidden)suggest()
 const count=menu.childElementCount
 if(!count)return
 const down=e.key==='ArrowDown'
 active=active<0?(down?0:count-1):(active+(down?1:-1)+count)%count
 Array.from(menu.children).forEach((el,i)=>el.setAttribute('aria-selected',String(i===active)))
 const selected=menu.children[active]
 field.setAttribute('aria-activedescendant',selected.id)
 selected.scrollIntoView({block:'nearest'})
}
$('#home').onclick=e=>{
 if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return
 e.preventDefault()
 version++
 closeMenu()
 field.value=''
 result.replaceChildren()
 options.replaceChildren()
 info.textContent=''
 document.body.classList.remove('ready')
 document.title='Fieldnote | Company research'
 window.scrollTo(0,0)
}
async function search(q){
 closeMenu()
 const current=++version
 document.body.classList.add('ready')
 field.value=q
 result.innerHTML=options.innerHTML=''
 info.textContent='Searching profiles and news, checking company pages and ranking evidence…'
 try{
  const response=await fetch('/api/research?company='+encodeURIComponent(q))
  const report=await response.json()
  if(current!==version)return
  if(!response.ok)throw Error(report.detail)
  info.textContent=''
  options.innerHTML='<details><summary>Research log · '+report.trace.length+' steps</summary><ol>'+report.trace.map(s=>'<li>'+esc(s)+'</li>').join('')+'</ol>'+link('/api/research?company='+encodeURIComponent(q),'Run again as JSON ↗')+'</details>'
  for(const title of report.alternatives.slice(0,3)){
   const b=document.createElement('button')
   b.textContent=title
   b.onclick=()=>search(title)
   options.append(b)
  }
  if(!report.questions.length){info.textContent='No company profile confirmed. Check the research log or try the full business name.';return}
  remember(report.name)
  show(report)
 }catch(e){if(current===version)info.textContent='Research failed. Start the Python server and check the connection. '+e.message}
}
function show({name,facts,news,questions,prepared}){
 const sources=[]
 function cite(key,n=115){
  const f=facts[key]
  if(!f)return 'Not found'
  if(!sources.includes(f.url))sources.push(f.url)
  return esc(cut(f.text,n))+' '+link(f.url,'['+(sources.indexOf(f.url)+1)+']')
 }
 result.innerHTML=`
 <div class="row"><h1>${esc(name)}</h1><button onclick="window.print()">Save PDF ↓</button></div>
 <p>${cite('intro',310)}</p>
 <aside><div><h2>Scale & footprint</h2>Employees · ${cite('size',70)}<br>Location · ${cite('hq',140)}
 ${facts.area?'<br>Coverage · '+cite('area',60):''}</div>
 <div><h2>Decision-makers</h2>${cite('people',220)}</div></aside>
 <aside><div><h2>Recent news · 90 days</h2>
 ${news.map(i=>'<p>'+esc(i.date)+' · '+link(i.url,cut(i.text,100))+'</p>').join('')||'No matching dated coverage found.'}</div>
 <div><h2>Public contact</h2><p>${cite('contact')}</p>
 ${facts.site?link(facts.site.text,'Company website ↗'):''}
 <p>No personal contact details inferred.</p></div></aside>
 <address><h2>Three questions for the first meeting</h2><ol>${questions.map(q=>'<li>'+esc(q)+'</li>').join('')}</ol></address>
 <footer>${sources.map((url,i)=>link(url,'['+(i+1)+'] '+new URL(url).hostname)).join(' ')}<span>Prepared ${esc(prepared)}</span></footer>`
 document.title=name+' | Fieldnote'
}
$('form').onsubmit=e=>{e.preventDefault();if(field.value.trim())search(field.value.trim())}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>search(b.textContent))
