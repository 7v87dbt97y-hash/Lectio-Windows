// The grades view reads Lectio's report only when opened or refreshed.
async function loadGrades(force=false){
 if(gradesBusy)return;
 const ticket=++gradesLoadSequence,term=gradesTerm;
 gradesBusy=true;gradesError='';if(page==='grades')gradesPage();
 try{
  const result=await api('lectio-grades',{term,refresh:force});
  if(ticket!==gradesLoadSequence)return;
  gradesError=result.error||'';
  if(result.status==='ready'){
   gradesData=result;gradesTerm=result.term;if(!term)pageMemory.save('grades',result);
  }else if(!gradesData||term&&gradesData.term!==term){gradesData=result}
  else if(gradesData){gradesData={...gradesData,cached:true}}
 }catch(error){if(ticket===gradesLoadSequence){gradesError=error.message;if(gradesData)gradesData={...gradesData,cached:true}}}
 finally{
  if(ticket===gradesLoadSequence){gradesBusy=false;if(page==='grades')gradesPage()}
  await refresh();
 }
}

function gradesColumn(section,label){return section?.columns?.findIndex(column=>column.label.toLocaleLowerCase('da')===label.toLocaleLowerCase('da'))??-1}
function gradesOptions(values,selected,all){return `<option value="">${esc(all)}</option>`+[...new Set(values.filter(Boolean))].sort((a,b)=>a.localeCompare(b,'da',{numeric:true})).map(value=>`<option value="${esc(value)}" ${value===selected?'selected':''}>${esc(value)}</option>`).join('')}

function gradesRows(section){
 const period=gradesColumn(section,'Termin'),type=gradesColumn(section,'Type');
 return (section?.rows||[]).filter(row=>(!gradesSubject||row.subject===gradesSubject)&&(!gradesPeriod||period<0||row.values[period]===gradesPeriod)&&(!gradesType||type<0||row.values[type]===gradesType)&&(!query||row.values.join(' ').toLocaleLowerCase('da').includes(query.toLocaleLowerCase('da'))));
}

function gradesWeightedAverage(sections,{all=false}={}){
 let total=0,weight=0,count=0,omitted=0;
 for(const section of sections||[]){
  const columns=section.columns||[],normalize=value=>String(value||'').trim().toLocaleLowerCase('da'),included=columns.findIndex(column=>normalize(column.label)==='medtæller');
  const pairs=columns.flatMap((column,index)=>{
   if(!column.grade)return [];
   const label=normalize(column.label),prefix=label.includes('·')?label.split('·')[0].trim():'';
   const weightIndex=columns.findIndex(candidate=>normalize(candidate.label)===(prefix?prefix+' · vægt':'vægt'));
   return weightIndex<0?[]:[{grade:index,weight:weightIndex}];
  });
  // {all:true}: every row, not only those the table's filters show. The average at the top is over the whole Bevis,
  // which the Standpunkt table's filters made "—" (13.12.2026).
  for(const row of all?section.rows||[]:gradesRows(section)){
   if(included>=0&&normalize(row.values[included])!=='ja')continue;
   for(const pair of pairs){
    const grade=String(row.values[pair.grade]??'').trim(),rawWeight=String(row.values[pair.weight]??'').trim();
    if(!/^(?:-3|00|0|02|2|4|7|10|12)$/.test(grade))continue;
    const parsedWeight=/^\d+(?:[.,]\d+)?$/.test(rawWeight)?Number(rawWeight.replace(',','.')):NaN;
    if(!Number.isFinite(parsedWeight)||parsedWeight<=0){omitted++;continue}
    total+=Number(grade)*parsedWeight;weight+=parsedWeight;count++;
   }
  }
 }
 return {value:weight>0?total/weight:null,total,weight,count,omitted};
}

function gradesAverageHtml(sections,label){
 const average=gradesWeightedAverage(sections,{all:true}),format=value=>value.toLocaleString('da-DK',{minimumFractionDigits:2,maximumFractionDigits:2});
 const detail=average.count?`${average.count} karakterer · samlet vægt ${average.weight.toLocaleString('da-DK')}. Summen af karakter × vægt divideret med summen af vægtene.${average.omitted?' '+average.omitted+' karakterer mangler en gyldig vægt.':''}`:'Ingen karakterer med en registreret vægt.';
 return `<div class="grades-average" title="${esc(detail)}"><span>Vægtet gennemsnit</span><div><strong>${average.value===null?'—':format(average.value)}</strong><small>${esc(label)}</small></div></div>`;
}

function gradesTable(section,{filterable=true}={}){
 const all=section.rows||[],rows=filterable?gradesRows(section):all;
 if(!all.length)return `<div class="grades-empty"><span class="grades-empty-icon">${ico('file')}</span><h3>${section.id==='standpoints'?'Ingen karakterer i '+esc(gradesData.term_label||'det valgte skoleår'):esc(section.title)}</h3><p>${section.id==='standpoints'?'Der er endnu ingen karakterer registreret for dette skoleår. Vælg et andet skoleår eller se dit bevis og din protokol.':esc(section.empty_message||'Der er ingen registreringer i denne oversigt.')}</p></div>`;
 if(!rows.length)return '<div class="grades-empty grades-empty-filter"><h3>Ingen karakterer matcher</h3><p>Prøv et andet fag, en anden termin eller en ny søgning.</p></div>';
 return `<div class="grades-table-wrap" tabindex="0" role="region" aria-label="${esc(section.title)}"><table class="grades-table"><thead><tr>${section.columns.map(column=>`<th scope="col" ${column.grade?'class="grades-grade-column"':''}>${esc(column.label||'Oplysning').replace(/ · /g,'<br>')}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.values.map((value,index)=>{
  const column=section.columns[index],grade=column?.grade,number=grade&&/^(?:-3|00|02|4|7|10|12)$/.test(value),hint=row.hints?.[index]||'';
  return `<td ${grade?'class="grades-grade-cell"':''} ${hint?`title="${esc(hint)}"`:''}>${number?`<span class="grades-value">${esc(value)}</span>`:value&&!/^[-–—]$/.test(value)?`<span class="${grade?'grades-source-value':'grades-cell-text'}">${esc(value)}</span>`:'<span class="grades-blank" aria-label="Ingen registrering">—</span>'}</td>`;
 }).join('')}</tr>`).join('')}</tbody></table></div>`;
}

// The year's grades the way Lectio's own app shows them: a row per subject and form (skriftlig, mundtlig), a column
// per kind of grade (1. standpunkt, 2. standpunkt, årskarakter, eksamen/årsprøve …), each grade over its weight, and
// the weighted average of every column at the bottom. Nothing is made up: a weight is the one Lectio gives the grade.
function gradesOverviewCell(row,index){
 // "02 vægt: 1,5" is a grade that names its own weight; else the weight stands in the cell's own hint ("Vægt: 1,5").
 const raw=String(row.values[index]??'').trim(),own=raw.match(/^(\S+)\s+vægt:\s*(\d+(?:[.,]\d+)?)$/i),hint=String(row.hints?.[index]||'').match(/Vægt:\s*(\d+(?:[.,]\d+)?)/i);
 const grade=own?own[1]:raw,weight=own?own[2]:hint?hint[1]:'';
 return {grade:/^[-–—]$/.test(grade)?'':grade,weight:weight?Number(weight.replace(',','.')):null};
}
function gradesOverviewColumns(section){
 const columns=(section.columns||[]).map((column,index)=>({index,label:String(column.label||'').replace(/^(\d+)\.(?=\S)/,'$1. ')})).filter(column=>!/^(hold|fag|xprs fag)$/i.test(column.label.trim())&&column.label.trim());
 // The year and exam grades have their place from the start of the year, as in Lectio's app, also before any is given.
 for(const [found,label] of [[/^årskarakter/i,'Årskarakter'],[/eksamen/i,'Eksamens-/ årsprøvekarakter']])if(!columns.some(column=>found.test(column.label)))columns.push({index:-1,label});
 return columns;
}
function gradesOverviewAverage(rows,column){
 let total=0,weight=0;
 for(const row of column.index<0?[]:rows){const cell=gradesOverviewCell(row,column.index);if(/^(?:-3|00|02|4|7|10|12)$/.test(cell.grade)&&cell.weight>0){total+=Number(cell.grade)*cell.weight;weight+=cell.weight}}
 return weight>0?total/weight:null;
}
// The teacher's note to one grade ("1. standpunkt - skriftlig Engelsk A"): the grade it belongs to gets a dot, and a
// press on the dot shows the note there. used: the note rows that have a dot, so the list below only holds the rest.
function gradesOverviewNote(notes,team,form,column,used){
 const tight=value=>String(value||'').toLocaleLowerCase('da').replace(/\s+/g,''),label=tight(column.label);
 const type=gradesColumn(notes,'Karaktertype'),hold=gradesColumn(notes,'Hold'),text=gradesColumn(notes,'Karakternote');
 if(!notes||type<0||hold<0||text<0||!label)return '';
 return notes.rows.filter(row=>{const [kind,...rest]=String(row.values[type]||'').split(' - ');return row.values[hold]===team&&tight(kind).startsWith(label)&&tight(rest.join(' - ')).startsWith(tight(form))}).filter(row=>row.values[text]).map(row=>{used?.add(row);return row.values[text]}).join('\n');
}
function gradesOverview(section,notes,used){
 const rows=gradesRows(section),subject=gradesColumn(section,'Fag'),team=gradesColumn(section,'Hold'),columns=gradesOverviewColumns(section);
 if(subject<0||!rows.length)return gradesTable(section);
 const number=value=>value.toLocaleString('da-DK',{minimumFractionDigits:2,maximumFractionDigits:2});
 const live=columns.map(column=>column.index>=0&&rows.some(row=>gradesOverviewCell(row,column.index).grade));
 // Every row counts here, also those a filter hides: a note that has its grade in the table is never listed below.
 if(used)for(const row of section.rows||[]){const full=String(row.values[subject]||''),cut=full.lastIndexOf(', ');for(const column of columns)if(column.index>=0&&gradesOverviewCell(row,column.index).grade)gradesOverviewNote(notes,team>=0?row.values[team]:'',cut>0?full.slice(cut+2):'',column,used)}
 const body=rows.map(row=>{
  const full=String(row.values[subject]||''),cut=full.lastIndexOf(', '),name=cut>0?full.slice(0,cut):full,form=cut>0?full.slice(cut+2):'',hold=team>=0?row.values[team]:'';
  return `<tr><th scope="row" ${hold?`title="${esc('Hold: '+hold)}"`:''}><strong>${esc(name)}</strong>${form?`<small>${esc(form)}</small>`:''}</th>${columns.map((column,place)=>{
   const cell=column.index<0?{grade:'',weight:null}:gradesOverviewCell(row,column.index),note=cell.grade?gradesOverviewNote(notes,hold,form,column,used):'',hint=row.hints?.[column.index]||'';
   return `<td class="${live[place]?'is-live':''}${note?' has-note':''}" ${hint?`title="${esc(hint)}"`:''}>${cell.grade?`${note?`<button type="button" class="grades-overview-dot" data-grades-note="${esc(note)}" aria-label="Vis karakternote" aria-expanded="false"></button>`:''}<span class="grades-overview-grade">${esc(cell.grade)}</span>${cell.weight!==null?`<small>${number(cell.weight)}</small>`:''}`:'<span class="sr-only">Ingen karakter</span>'}</td>`;
  }).join('')}</tr>`;
 }).join('');
 const foot=columns.map((column,place)=>{const average=gradesOverviewAverage(rows,column);return `<td class="${live[place]?'is-live':''}">${average===null?'–':number(average)}</td>`}).join('');
 return `<div class="grades-table-wrap" tabindex="0" role="region" aria-label="${esc(section.title)}"><table class="grades-overview"><thead><tr><th scope="col">Fag</th>${columns.map(column=>`<th scope="col">${esc(column.label)}</th>`).join('')}</tr></thead><tbody>${body}</tbody><tfoot><tr title="Summen af karakter × vægt divideret med summen af vægtene, for hver kolonne."><th scope="row">Vægtet gennemsnit pr. kolonne</th>${foot}</tr></tfoot></table></div>`;
}

function gradesFilters(section){
 if(!section?.rows?.length)return '';
 const period=gradesColumn(section,'Termin'),type=gradesColumn(section,'Type');
 return `<div class="grades-filters"><label class="grades-filter">Fag<select id="gradesSubject">${gradesOptions(section.rows.map(row=>row.subject),gradesSubject,'Alle fag')}</select></label>${period>=0?`<label class="grades-filter">Termin<select id="gradesPeriod">${gradesOptions(section.rows.map(row=>row.values[period]),gradesPeriod,'Alle terminer')}</select></label>`:''}${type>=0?`<label class="grades-filter">Karaktertype<select id="gradesType">${gradesOptions(section.rows.map(row=>row.values[type]),gradesType,'Alle typer')}</select></label>`:''}<span class="grades-result-count">${gradesRows(section).length} af ${section.rows.length} registreringer</span></div>`;
}

function gradesPage(){
 const data=gradesData,wrongTerm=!!(data&&gradesTerm&&data.term!==gradesTerm),available=data?.status==='ready'&&!wrongTerm;
 const sections=available?data.sections:[],standpoint=sections.find(section=>section.id==='standpoints'),final=sections.filter(section=>section.id==='final'||section.id.startsWith('final-')),protocol=sections.find(section=>section.id==='protocol');
 const tabs=[{id:'standpoints',title:'Standpunkt',count:standpoint?.rows?.length||0},{id:'final',title:'Bevis',count:final.reduce((n,section)=>n+section.rows.length,0)},{id:'protocol',title:'Protokol',count:protocol?.rows?.length||0}];
 const current=gradesTab==='final'?final[0]:gradesTab==='protocol'?protocol:standpoint;
 const selected=gradesTerm||data?.term||'',terms=data?.terms||[];
 const averages=gradesTab==='protocol'?(protocol?[protocol]:[]):final;
 const toolbar=`<div class="grades-toolbar">${gradesAverageHtml(averages,gradesTab==='protocol'?'Medtællende karakterer':'Bevis')}<div class="grades-toolbar-actions">${terms.length?`<label class="grades-year-label">Skoleår<select class="grades-year" id="gradesTerm" ${gradesBusy?'disabled':''}>${terms.map(term=>`<option value="${esc(term.value)}" ${selected===term.value?'selected':''}>${esc(term.label)}</option>`).join('')}</select></label>`:''}<button class="btn primary grades-refresh" id="gradesRefresh" ${gradesBusy?'disabled aria-busy="true"':''}>${ico('refresh')}${gradesBusy?'Opdaterer …':'Opdatér'}</button></div></div>`;
 const error=gradesError?`<div class="grades-alert" role="alert"><strong>${available?'Viser gemte karakterer':'Forbindelsen til karakterer kræver handling'}</strong><p>${esc(gradesError)}</p>${!snapshot.state.connected?'<button class="grades-login" data-page="connections">Åbn forbindelser '+ico('arrow')+'</button>':''}</div>`:'';
 let body='';
 if(!available){
  body=gradesBusy?'<div class="grades-loading" role="status"><span class="grades-spinner"></span><h3>Henter dine karakterer …</h3><p>Henter dine registreringer.</p><div class="grades-skeleton"><i></i><i></i><i></i><i></i></div></div>':`<div class="grades-empty"><span class="grades-empty-icon">${ico('file')}</span><h3>${gradesError?'Karaktererne kunne ikke hentes':'Åbn din karakteroversigt'}</h3><p>${gradesError?'Prøv Opdatér igen, eller kontrollér forbindelsen under Indstillinger.':'Tryk Opdatér for at hente de karakterer, du har adgang til.'}</p></div>`;
 }else{
  const tabbar=`<div class="grades-tabs" role="tablist" aria-label="Karakteroversigter">${tabs.map(tab=>`<button class="grades-tab ${gradesTab===tab.id?'grades-tab-active':''}" id="gradesTab-${tab.id}" role="tab" data-grades-tab="${tab.id}" aria-selected="${gradesTab===tab.id}" aria-controls="gradesPanel" tabindex="${gradesTab===tab.id?'0':'-1'}">${tab.title}<span>${tab.count}</span></button>`).join('')}</div>`;
  let panel='';const noted=new Set();
  if(current){
   const scope=current.scope==='all'?'Alle skoleår':data.term_label;
   panel=`<div class="grades-section-heading"><div><h2>${esc(current.title)}</h2><p>${esc(scope)}${current.scope==='all'?' · uafhængigt af skoleårsvalget':''}</p></div></div>${gradesFilters(current)}${gradesTab==='final'?final.map(section=>gradesTable(section)).join(''):gradesTab==='standpoints'?gradesOverview(current,sections.find(section=>section.id==='notes'),noted):gradesTable(current)}`;
  }else panel='<div class="grades-empty"><h3>Ingen registreringer</h3><p>Denne oversigt indeholder endnu ingen karakterer.</p></div>';
  if(gradesTab==='standpoints'){
   // A note that is shown at its grade's dot is not listed once more below; only notes without a grade in the table are.
   panel+=sections.map(section=>section.id==='notes'?{...section,rows:section.rows.filter(row=>!noted.has(row))}:section).filter(section=>['notes','remarks'].includes(section.id)&&section.rows.length).map(section=>`<details class="grades-notes"><summary>${esc(section.title)}<span>${section.rows.length}</span></summary>${gradesTable(section,{filterable:false})}</details>`).join('');
  }
  body=`${tabbar}<div class="grades-panel" id="gradesPanel" role="tabpanel" aria-labelledby="gradesTab-${gradesTab}" ${gradesBusy?'aria-busy="true"':''}>${panel}</div>`;
 }
 $('#content').innerHTML=`<section class="grades-shell" aria-label="Karakterer">${toolbar}${error}${body}</section>`;
 $('#gradesRefresh').onclick=()=>loadGrades(true);
 $('#gradesTerm')?.addEventListener('change',event=>{gradesTerm=event.target.value;gradesSubject='';gradesPeriod='';gradesType='';loadGrades()});
 document.querySelectorAll('[data-grades-tab]').forEach(button=>{
  button.onclick=()=>{gradesTab=button.dataset.gradesTab;gradesSubject='';gradesPeriod='';gradesType='';gradesPage();$('#gradesTab-'+gradesTab)?.focus()};
  button.onkeydown=event=>{
   if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
   event.preventDefault();const index=tabs.findIndex(tab=>tab.id===gradesTab),next=event.key==='Home'?0:event.key==='End'?tabs.length-1:(index+(event.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;
   gradesTab=tabs[next].id;gradesSubject='';gradesPeriod='';gradesType='';gradesPage();$('#gradesTab-'+gradesTab)?.focus();
  };
 });
 for(const [id,change] of [['gradesSubject',value=>gradesSubject=value],['gradesPeriod',value=>gradesPeriod=value],['gradesType',value=>gradesType=value]]){
  $('#'+id)?.addEventListener('change',event=>{change(event.target.value);gradesPage();$('#'+id)?.focus()});
 }
 document.querySelectorAll('.grades-shell [data-page]').forEach(button=>button.onclick=()=>navigate(button.dataset.page));
 gradesNoteClose();document.querySelectorAll('.grades-overview td.has-note').forEach(cell=>cell.onclick=()=>gradesNoteToggle(cell.querySelector('.grades-overview-dot')));
}
// The note of a grade, shown at its dot: a press on the dot (or its grade) opens it, a press anywhere else, Escape or
// a scroll closes it. It lies on the page itself, so the table's own scrolling cannot cut it.
let gradesNoteOpen=null;
function gradesNoteClose(){if(!gradesNoteOpen)return;gradesNoteOpen.stop.abort();gradesNoteOpen.pop.remove();gradesNoteOpen.dot.setAttribute('aria-expanded','false');gradesNoteOpen=null}
function gradesNoteToggle(dot){
 const same=gradesNoteOpen?.dot===dot;gradesNoteClose();if(same||!dot)return;
 const pop=document.createElement('div'),stop=new AbortController();pop.className='grades-note-pop';pop.setAttribute('role','note');
 const title=document.createElement('strong'),text=document.createElement('p');title.textContent='Karakternote';text.textContent=dot.dataset.gradesNote||'';pop.append(title,text);document.body.appendChild(pop);
 const at=dot.getBoundingClientRect(),width=pop.offsetWidth,height=pop.offsetHeight,below=at.bottom+10+height<=window.innerHeight-8;
 const left=Math.max(8,Math.min(window.innerWidth-width-8,at.left+at.width/2-width/2));
 pop.style.left=left+'px';pop.style.top=(below?at.bottom+10:Math.max(8,at.top-10-height))+'px';pop.style.setProperty('--tip',Math.max(14,Math.min(width-14,at.left+at.width/2-left))+'px');pop.classList.toggle('above',!below);
 dot.setAttribute('aria-expanded','true');gradesNoteOpen={dot,pop,stop};
 const options={signal:stop.signal,capture:true};
 document.addEventListener('pointerdown',event=>{if(!pop.contains(event.target)&&!dot.closest('td').contains(event.target))gradesNoteClose()},options);
 document.addEventListener('keydown',event=>{if(event.key==='Escape'){gradesNoteClose();dot.focus()}},options);
 document.addEventListener('scroll',event=>{if(!pop.contains(event.target))gradesNoteClose()},options);window.addEventListener('resize',gradesNoteClose,{signal:stop.signal});
}
