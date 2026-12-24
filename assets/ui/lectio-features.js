// Lectio data is rendered inside the app's existing workspaces. Remote HTML and
// scripts never become part of the document; only typed fields are accepted.
const lectioFeatureState=new Map();
const lectioFeatureLabels={mainmenu:'Hovedmenu',documents:'Dokumenter',loans:'Bogudlån',questionnaires:'Spørgeskemaer',sps:'SPS',profile:'Lectio-profil',studentcard:'Studiekort',directory:'Kontaktbog',activity:'Aktivitet',home:'Fra skolen',appointment:'Privat aftale'};
let materialWorkspace='own',accountWorkspace='profile',homePanelOpen=false;
let lectioNotificationDot=false,lectioNavigationCheckedAt=0,lectioNavigationPending=null;
function featureState(feature){
 if(!lectioFeatureState.has(feature))lectioFeatureState.set(feature,{feature,requestFeature:feature,url:'',data:null,error:'',busy:false,pending:null,sequence:0,history:[],draft:{},files:{},loadedAt:0});
 return lectioFeatureState.get(feature);
}
function featureHost(feature){return [...document.querySelectorAll('[data-lectio-feature]')].find(node=>node.dataset.lectioFeature===feature)||null}
function featureTabs(items,current,attribute,label){return `<div class="integrated-tabs" role="tablist" aria-label="${esc(label)}">${items.map(([id,title])=>`<button type="button" role="tab" ${attribute}="${esc(id)}" aria-selected="${current===id}" class="${current===id?'active':''}">${esc(title)}</button>`).join('')}</div>`}
function featureImage(source){
 return typeof source==='string'&&(/^\/assets\/[a-f0-9]{64}$/.test(source)||/^data:image\/(?:png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(source))?source:'';
}
function featureLinkHtml(link){
 if(!link||typeof link.url!=='string'||!link.url)return '';
 const label=String(link.label||link.title||(link.kind==='file'?'Åbn fil':'Vis oplysninger'));
 return `<button type="button" class="integrated-link ${link.kind==='file'?'integrated-file':''}" data-feature-link="${esc(link.id||link.url)}">${ico(link.kind==='file'?'file':'arrow')}<span>${esc(label)}</span></button>`;
}
// A Lectio table as a tidy table: empty rows go, a row of short labels becomes a header, a row with one
// value ("Tirsdag (3/11) i uge 45") becomes a group heading, and a cell does not repeat its own link text.
function featureTableHtml(table){
 const flat=value=>String(value||'').replace(/\s+/g,' ').trim();
 const cellText=cell=>{const text=flat(cell.text),labels=(cell.links||[]).map(link=>flat(link.label||link.title)).filter(Boolean);if(!labels.length)return text;const rest=labels.reduce((left,label)=>left.split(label).join(' '),text);return flat(rest)};
 const rows=(table.rows||[]).map(row=>(row.cells||[]).map(cell=>({text:cellText(cell),links:cell.links||[]})));
 const filled=rows.filter(cells=>cells.some(cell=>cell.text||cell.links.length));
 if(!filled.length)return '';
 const width=Math.max(...filled.map(cells=>cells.length),(table.columns||[]).length,1);
 const isHeader=cells=>cells.length>1&&cells.every(cell=>!cell.links.length&&cell.text&&cell.text.length<=24&&!/\d{1,2}:\d{2}|\d+\/\d+/.test(cell.text));
 let columns=(table.columns||[]).map(flat);if(!columns.some(Boolean))columns=[];
 const head=!columns.length&&filled.length>1&&isHeader(filled[0])?filled.shift().map(cell=>cell.text):columns;
 const linkHtml=link=>link.kind==='file'?featureLinkHtml(link):`<button type="button" class="integrated-inline-link" data-feature-link="${esc(link.id||link.url)}">${esc(String(link.label||link.title||'Vis'))}</button>`;
 const body=filled.map(cells=>{
  const used=cells.filter(cell=>cell.text||cell.links.length);
  if(used.length===1&&width>1&&!used[0].links.length)return `<tr class="integrated-group-row"><th scope="rowgroup" colspan="${width}">${esc(used[0].text)}</th></tr>`;
  if(isHeader(cells)&&cells.length===width)return `<tr class="integrated-subhead">${cells.map(cell=>`<th scope="col">${esc(cell.text)}</th>`).join('')}</tr>`;
  // A row under a cell that spans several rows ("1. modul") has its first cells missing: it lines up to the right.
  const lined=cells.length<width?[...Array.from({length:width-cells.length},()=>({text:'',links:[]})),...cells]:cells;
  return `<tr>${lined.map(cell=>`<td>${cell.text?`<span class="integrated-cell-text">${esc(cell.text)}</span>`:''}${cell.links.map(linkHtml).join('')}</td>`).join('')}</tr>`;
 }).join('');
 return `<div class="integrated-table-scroll"><table class="integrated-table">${head.length?`<thead><tr>${head.map(label=>`<th scope="col">${esc(label)}</th>`).join('')}</tr></thead>`:''}<tbody>${body}</tbody></table></div>`;
}
// The backend lists every link of a page under the section, also the ones inside its tables: those are shown in their cell only.
function featureTableLinkIds(section){return new Set((section.tables||[]).flatMap(table=>(table.rows||[]).flatMap(row=>(row.cells||[]).flatMap(cell=>(cell.links||[]).map(link=>String(link.id||link.url))))))}
function featureSectionHtml(section){
 const text=Array.isArray(section.text)?section.text.join('\n'):String(section.text||'');
 const images=(section.images||[]).map(image=>{const source=featureImage(image.src||image.url);return source?`<figure class="integrated-image"><img src="${esc(source)}" alt="${esc(image.alt||image.title||'')}" decoding="async">${image.title?`<figcaption>${esc(image.title)}</figcaption>`:''}</figure>`:''}).join('');
 const tables=(section.tables||[]).map(featureTableHtml).join('');
 const inTable=featureTableLinkIds(section),links=(section.links||[]).filter(link=>!inTable.has(String(link?.id||link?.url))).map(featureLinkHtml).join('');
 if(!text&&!images&&!tables&&!links)return '';
 return `<section class="integrated-section">${section.title?`<h3>${esc(section.title)}</h3>`:''}${text?`<div class="integrated-copy">${text.split(/\n{2,}/).map(paragraph=>`<p>${esc(paragraph)}</p>`).join('')}</div>`:''}${images}${tables}${links?`<div class="integrated-links">${links}</div>`:''}</section>`;
}
function featureFieldHtml(field,state){
 const id=String(field.id||'');if(!id)return '';
 const value=Object.prototype.hasOwnProperty.call(state.draft,id)?state.draft[id]:field.value;
 const label=field.label||'Oplysning',disabled=field.disabled||state.busy;
 // A read-only value as the form shows it: the chosen option's label, Ja/Nej for a box (13.12.2026: "true", "2026").
 if(field.readonly){
  const opts=Array.isArray(field.options)?field.options:[],shown=one=>{if(one===true||one==='true')return 'Ja';if(one===false||one==='false')return 'Nej';const hit=opts.find(option=>String(option?.value)===String(one));return hit?.label??one};
  return `<div class="integrated-readonly"><dt>${esc(label)}</dt><dd>${esc(Array.isArray(value)?value.map(shown).join(', '):shown(value)??'')}</dd></div>`;
 }
 const attributes=`data-feature-field="${esc(id)}" ${disabled?'disabled':''} ${field.required?'required':''}`;
 const options=Array.isArray(field.options)?field.options:[];
 if(field.type==='hidden')return '';
 if(field.type==='file')return `<label class="integrated-field"><span>${esc(label)}</span><input type="file" ${attributes} ${field.accept?`accept="${esc(field.accept)}"`:''}><small>${esc(state.files[id]?.name||'Vælg en fil, hvis du vil vedhæfte den.')}</small></label>`;
 if(field.type==='select')return `<label class="integrated-field"><span>${esc(label)}</span><select ${attributes} ${field.multiple?'multiple':''}>${options.map(option=>`<option value="${esc(option.value)}" ${option.disabled?'disabled':''} ${(Array.isArray(value)?value.map(String).includes(String(option.value)):String(value??'')===String(option.value))?'selected':''}>${esc(option.label??option.title??option.value)}</option>`).join('')}</select></label>`;
 if(field.type==='radio')return `<fieldset class="integrated-choice"><legend>${esc(label)}</legend>${options.map(option=>`<label><input type="radio" name="feature-${esc(id)}" ${attributes} value="${esc(option.value)}" ${option.disabled?'disabled':''} ${String(value??'')===String(option.value)?'checked':''}><span>${esc(option.label??option.title??option.value)}</span></label>`).join('')}</fieldset>`;
 if(field.type==='checkbox')return `<label class="integrated-checkbox"><input type="checkbox" ${attributes} ${value===true||value===1||value==='on'?'checked':''}><span>${esc(label)}</span></label>`;
 if(field.type==='textarea')return `<label class="integrated-field integrated-field-wide"><span>${esc(label)}</span><textarea ${attributes} rows="${Math.min(12,Math.max(3,Number(field.rows)||4))}" ${field.maxlength?`maxlength="${Number(field.maxlength)}"`:''}>${esc(value??'')}</textarea></label>`;
 const type=['text','email','tel','number','date','time','search','password','url'].includes(field.type)?field.type:'text';
 return `<label class="integrated-field"><span>${esc(label)}</span><input type="${type}" ${attributes} value="${esc(value??'')}" ${field.maxlength?`maxlength="${Number(field.maxlength)}"`:''} ${field.placeholder?`placeholder="${esc(field.placeholder)}"`:''} ${type==='password'?'autocomplete="new-password"':''}></label>`;
}
// The account tabs get their own layouts: what Lectio knows about you, tidy and
// in cards. Lectio's page chrome (app adverts, field hints) is left out.
function accountText(section){return (Array.isArray(section?.text)?section.text.join('\n'):String(section?.text||'')).split('\n').map(line=>line.trim()).filter(Boolean)}
function accountButton(action,state,primary){return action?`<button type="button" class="btn ${primary?'primary':''}" data-feature-action="${esc(action.id)}" ${state.busy||action.disabled?'disabled':''}>${esc(action.label||'Udfør')}</button>`:''}
function accountCardHead(icon,title,text){return `<header class="account-card-head"><span class="account-card-icon">${ico(icon)}</span><div><h3>${esc(title)}</h3>${text?`<p>${esc(text)}</p>`:''}</div></header>`}
function accountProfileHtml(data,state){
 const rows=new Map();
 for(const section of data.sections||[])for(const table of section.tables||[])for(const row of table.rows||[]){
  const cells=(row.cells||[]).map(cell=>String(cell.text||'').trim());
  if(cells.length===2&&cells[1]&&!/^\(|^Teksten må/.test(cells[1]))rows.set(cells[0].replace(/:$/,''),cells[1]);
 }
 const name=[rows.get('Fornavn'),rows.get('Efternavn')].filter(Boolean).join(' ');
 const address=[rows.get('C/O navn')&&'c/o '+rows.get('C/O navn'),rows.get('Gadenavn'),rows.get('Stednavn'),rows.get('Post nr.')].filter(Boolean).join('\n');
 // Lectio's own display switches ("Scroll modus") change nothing in the app and are left out.
 const noise=value=>/^\s*(?:opdatér\s+)?scroll\s*modus\s*$/i.test(String(value||''));
 const fields=(data.fields||[]).filter(field=>field.type!=='hidden'&&!noise(field.label)).map(field=>/^date\s*picker$/i.test(String(field.label||'').trim())?{...field,label:'Dato'}:field),actions=(data.actions||[]).filter(action=>!noise(action.label));
 const yearAction=actions.find(action=>action.field)||actions.find(action=>/skoleår/i.test(action.label||''));
 const yearField=fields.find(field=>field.id===yearAction?.field)||fields.find(field=>field.type==='select'&&!field.readonly);
 const contact=fields.filter(field=>!field.readonly&&field!==yearField&&field.type!=='select');
 const hints={'Alternativ kontakt':'Fx Mor 87654321'};
 const item=(label,value)=>value?`<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`:'';
 return `<form class="account-grid" data-feature-form>
  <section class="account-card">${accountCardHead('person','Personlige oplysninger','Som de står i Lectio.')}<dl class="account-list">${item('Navn',name)}${item('Adresse',address)}${name||address?'':'<div><dd class="muted">Lectio viste ingen oplysninger.</dd></div>'}</dl></section>
  ${yearField?`<section class="account-card">${accountCardHead('calendar','Skoleår','Vælg hvilket skoleår Lectio viser. Gælder indtil næste login.')}<div class="account-inline">${featureFieldHtml({...yearField,label:'Skoleår'},state)}${accountButton(yearAction,state)}</div></section>`:''}
  ${contact.length?`<section class="account-card account-card-wide">${accountCardHead('mail','Kontakt','Skolen bruger dem, hvis de skal have fat i dig.')}<div class="integrated-fields">${contact.map(field=>featureFieldHtml({...field,placeholder:field.placeholder||hints[field.label]||''},state)).join('')}</div><footer class="account-card-foot"><span class="small muted">Gemmes direkte i Lectio.</span>${accountButton(actions.find(action=>action.mutating),state,true)}</footer></section>`:''}
 </form>`;
}
function accountStudentCardHtml(data){
 const sections=data.sections||[],lines=sections.flatMap(accountText).filter(line=>!/^studiekort$/i.test(line)&&!/^©/.test(line));
 const images=sections.flatMap(section=>section.images||[]).map(image=>({...image,source:featureImage(image.src||image.url)})).filter(image=>image.source);
 const qr=images.find(image=>/qr/i.test(image.alt||'')),photo=images.find(image=>image!==qr);
 const birthday=lines.find(line=>/^fødselsdag/i.test(line)),[name,school]=lines.filter(line=>line!==birthday);
 if(!name&&!images.length)return '<p class="integrated-empty">Studiekortet er ikke hentet endnu. Tryk Opdatér.</p>';
 return `<section class="account-studentcard"><div class="studentcard-face">${photo?`<img class="studentcard-photo" src="${esc(photo.source)}" alt="Foto på studiekort" decoding="async">`:`<span class="studentcard-photo">${ico('person')}</span>`}<div class="studentcard-info"><span class="studentcard-kicker">Studiekort</span><strong>${esc(name||'')}</strong>${school?`<span>${esc(school)}</span>`:''}${birthday?`<span class="studentcard-birthday">${esc(birthday.replace(/^fødselsdag:\s*/i,'Født '))}</span>`:''}</div>${qr?`<img class="studentcard-qr" src="${esc(qr.source)}" alt="QR-kode på studiekort" decoding="async">`:''}</div><p class="small muted">Brug Vis stort, når du skal vise kortet frem.</p></section>`;
}
function accountListsHtml(data,state,headings){
 const fieldLabels=new Set((data.fields||[]).map(field=>field.label)),linkLabels=new Set(featureLinks(data).map(link=>link.label));
 const blocks=[];
 for(const section of data.sections||[]){
  const tables=section.tables||[],cellText=tables.flatMap(table=>(table.rows||[]).flatMap(row=>(row.cells||[]).map(cell=>String(cell.text||'').trim())));
  const titles=accountText(section).filter(line=>!fieldLabels.has(line)&&!linkLabels.has(line)&&line!==section.title&&!cellText.includes(line));
  tables.forEach((table,index)=>{
   const heading=(headings||[])[blocks.length]||(titles.length===tables.length?titles[index]:'');
   const rows=table.rows||[],only=rows.length===1&&(rows[0].cells||[]).filter(cell=>cell.text||cell.links?.length).length<=1;
   const body=only?`<p class="account-empty">${ico('check')}<span>${esc(String(rows[0].cells?.[0]?.text||'Ingen registreringer').replace(/\s*\.{2,}$/,'').replace(/([^.])$/,'$1.'))}</span></p>`:featureSectionHtml({tables:[table]});
   blocks.push(`<section class="account-card account-card-wide">${heading?`<h3 class="account-list-title">${esc(heading)}</h3>`:''}${body}</section>`);
  });
  const links=(section.links||[]).map(featureLinkHtml).join('');
  if(links)blocks.push(`<div class="integrated-links">${links}</div>`);
 }
 // Lectio's column-sort buttons and read-only echoes add nothing to these short lists.
 const fields=(data.fields||[]).filter(field=>field.type!=='hidden'&&!field.readonly),actions=(data.actions||[]).filter(action=>!/^sort[ée]r\b/i.test(action.label||''));
 const filters=fields.length||actions.length?`<form class="account-filters" data-feature-form>${fields.map(field=>featureFieldHtml(field,state)).join('')}${actions.map(action=>accountButton({...action,label:String(action.label||'').replace(/^Opdatér\s+.+/i,'Opdatér')},state,action.mutating)).join('')}</form>`:'';
 return filters+`<div class="account-grid">${blocks.join('')||'<p class="integrated-empty">Ingen registreringer.</p>'}</div>`;
}
const accountViews={profile:accountProfileHtml,studentcard:accountStudentCardHtml,questionnaires:(data,state)=>accountListsHtml(data,state),sps:(data,state)=>accountListsHtml(data,state,['SPS-indstillinger','SPS-registreringer'])};
function featureViewHtml(feature){
 const state=featureState(feature),data=state.data,label=lectioFeatureLabels[feature]||'Oplysninger';
 const stamp=data?.updated?new Date(data.updated):null;
 const status=state.error?`<p class="notice" role="alert">${data?'Dine senest hentede oplysninger vises. ':''}${esc(state.error)}</p>`:'';
 const menu=feature==='mainmenu',view=menu&&data?mainMenuView(data):null;
 const toolbar=menu?mainMenuToolbarHtml(state,view,label):`<div class="integrated-toolbar"><div>${state.history.length?'<button type="button" class="btn" data-feature-back>← Tilbage</button>':''}<span class="small muted">${data?.cached||state.error&&data?'Gemt på denne Mac':data?'Hentet fra Lectio':''}${stamp&&!Number.isNaN(stamp.getTime())?' · '+esc(stamp.toLocaleString('da-DK',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})):''}</span></div><div class="actions">${data?.feature==='studentcard'?'<button type="button" class="btn" data-studentcard-display>Vis stort</button>':''}${data?.login_qr_available?'<button type="button" class="btn" data-login-qr>Vis personlig login-QR</button>':''}<button type="button" class="btn" data-feature-refresh ${state.busy?'disabled aria-busy="true"':''}>${ico('refresh')}${state.busy?'Henter …':state.error?'Prøv igen':'Opdatér'}</button></div></div>`;
 // Dokumenter has its own page, also before Lectio has answered: the student's own side is read from the Mac.
 if(feature==='documents'&&featureHost(feature)?.dataset.documentsPage)return documentsViewHtml(state);
 if(!data)return toolbar+status+`<div class="integrated-empty" role="status">${state.busy?`<span class="integrated-loading"></span>Henter ${esc(label.toLocaleLowerCase('da'))} …`:state.error?'Siden kunne ikke hentes fra Lectio.':`Der er endnu ingen oplysninger om ${esc(label.toLocaleLowerCase('da'))}.`}</div>`;
 if(accountViews[feature]&&featureHost(feature)?.id==='integratedAccount')return toolbar+status+`<div data-feature-review></div>`+accountViews[feature](data,state);
 // Lectio's own display switches ("Scroll modus") change nothing in the app and are left out.
 const noise=value=>/^\s*(?:opdatér\s+)?scroll\s*modus\s*$/i.test(String(value||''))||menu&&/^\s*(?:opdatér\s+)?skoleår\s*$/i.test(String(value||''));
 const fields=(data.fields||[]).filter(field=>field.type!=='hidden'&&!noise(field.label)&&!(menu&&field.readonly)).map(field=>/^date\s*picker$/i.test(String(field.label||'').trim())?{...field,label:'Dato'}:field),actions=(data.actions||[]).filter(action=>!noise(action.label));
 const form=fields.length||actions.length?`<form class="integrated-form" data-feature-form><div class="integrated-fields">${fields.map(field=>featureFieldHtml(field,state)).join('')}</div>${actions.length?`<div class="integrated-actions">${actions.map(action=>`<button type="button" class="btn ${action.mutating?'primary':''}" data-feature-action="${esc(action.id)}" ${state.busy||action.disabled?'disabled':''}>${esc(action.label||'Udfør')}</button>`).join('')}</div>`:''}</form>`:'';
 if(view)return toolbar+status+(data.notice?`<p class="notice">${esc(data.notice)}</p>`:'')+(view.noForm?'':form)+'<div data-feature-review></div>'+view.body;
 // The workspace's own heading already names the page; a section only repeating the feature name adds nothing.
 // Lines that only repeat the form's own labels ("Vis kun aktuelle") are not shown twice either.
 const fieldLabels=new Set((menu?data.fields||[]:fields).map(field=>String(field.label||'').trim().toLocaleLowerCase('da')).filter(Boolean));
 const generic=new Set([label,'Hovedmenu','Aktivitet'].map(value=>value.toLocaleLowerCase('da')));
 const steps=menu?mainMenuSteps(data):null,sections=(data.sections||[]).map(section=>(menu?value=>mainMenuSectionHtml(value,steps):featureSectionHtml)({...section,tables:menu?withoutGeneratedStamp(section.tables):section.tables,title:generic.has(String(section.title||'').trim().toLocaleLowerCase('da'))?'':section.title,text:String(Array.isArray(section.text)?section.text.join('\n'):section.text||'').split('\n').filter(line=>!noise(line)&&!fieldLabels.has(line.trim().toLocaleLowerCase('da'))).join('\n')})).join('');
 const heading=data.title||label;
 return toolbar+status+`${menu?'':`<div class="integrated-heading"><h2>${esc(heading)}</h2>${data.description?`<p>${esc(data.description)}</p>`:''}</div>`}${data.notice?`<p class="notice">${esc(data.notice)}</p>`:''}${form}<div data-feature-review></div>${sections}${sections||form?'':'<p class="integrated-empty">Ingen registreringer i denne visning.</p>'}`;
}
// Lectio's "Genereret Onsdag 04/11-2026 kl. 07:30" row: the toolbar already says when the page was fetched.
function withoutGeneratedStamp(tables){
 return (tables||[]).map(table=>({...table,rows:(table.rows||[]).filter(row=>!/^\s*genereret\b/i.test(String((row.cells||[]).map(cell=>cell.text||'').join(' '))))}));
}
// Hovedmenu pages share one tight toolbar: Lectio's own Forrige/Næste as arrows, what is shown, when it was
// fetched and Opdatér. The page's name is only written when the tab does not already say it.
const DANISH_MONTHS=['januar','februar','marts','april','maj','juni','juli','august','september','oktober','november','december'];
let changesFind='';
function mainMenuSteps(data){
 const links=(data?.sections||[]).flatMap(section=>section.links||[]),find=pattern=>links.find(link=>pattern.test(String(link.label||link.title||'').trim()))||null;
 return {prev:find(/^(?:gå til )?forrige/i),next:find(/^(?:gå til )?næste/i)};
}
function mainMenuToolbarHtml(state,view,label){
 const data=state.data,steps=mainMenuSteps(data),stamp=data?.updated?new Date(data.updated):null,valid=stamp&&!Number.isNaN(stamp.getTime());
 const own=String(data?.title||'').trim(),title=view?view.title:own&&!/^(?:hovedmenu|lectio)$/i.test(own)&&own.toLocaleLowerCase('da')!==String(label||'').toLocaleLowerCase('da')?own:'';
 const step=(link,icon,name)=>link?`<button type="button" class="mainmenu-step" data-feature-step="${esc(link.url)}" aria-label="${name}" title="${name}">${ico(icon)}</button>`:'';
 const sameDay=valid&&stamp.toDateString()===new Date().toDateString();
 const when=valid?(data.cached||state.error?'Gemt ':'')+stamp.toLocaleString('da-DK',sameDay?{hour:'2-digit',minute:'2-digit'}:{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'';
 const search=view?.find?`<label class="mainmenu-find">${ico('search')}<input type="search" data-changes-find placeholder="Søg" aria-label="Søg i ændringerne" autocomplete="off" spellcheck="false"></label>`:'';
 return `<div class="integrated-toolbar mainmenu-toolbar"><div class="mainmenu-where">${state.history.length?'<button type="button" class="btn" data-feature-back>← Tilbage</button>':''}${steps.prev||steps.next?`<span class="mainmenu-steps">${step(steps.prev,'left','Forrige')}${step(steps.next,'arrow','Næste')}</span>`:''}${title?`<h2>${esc(title)}</h2>`:''}${view?.badge?`<span class="mainmenu-badge">${esc(view.badge)}</span>`:''}</div><div class="mainmenu-tools">${search}${when?`<span class="mainmenu-stamp">${esc(when)}</span>`:''}<button type="button" class="mainmenu-refresh" data-feature-refresh aria-label="Opdatér" title="Opdatér" ${state.busy?'disabled aria-busy="true"':''}>${ico('refresh')}${state.busy?'<span>Henter …</span>':state.error?'<span>Prøv igen</span>':''}</button></div></div>`;
}
// The pages that get their own layout; every other page keeps the tidy table. A fetched page is read once, not on every repaint.
const mainMenuViews=new WeakMap();
function mainMenuView(data){
 // The study plan is drawn from the choices made on the page, so it is built on every paint.
 if(studyplanIs(data))return studyplanView(data);
 if(!mainMenuViews.has(data))mainMenuViews.set(data,mainMenuPage(data));
 return mainMenuViews.get(data);
}
function mainMenuPage(data){
 const url=String(data?.url||'').toLowerCase();
 if(data?.course&&Array.isArray(data.course.lessons))return {title:data.course.title||'Forløb',noForm:true,body:courseHtml(data)};
 if(/skema(?:dags|uge)aendringer/.test(url)){
  const days=changesModel(data);
  if(days){
   const one=days.length===1?days[0]:null,weeks=[...new Set(days.map(day=>day.week).filter(Boolean))];
   return {title:one?changesDayTitle(one):'',badge:weeks.length===1?'Uge '+weeks[0]:'',find:days.some(day=>day.slots.length),body:changesHtml(days)};
  }
 }
 if(/kalender\.aspx/.test(url)){const months=monthCalendarModel(data);if(months)return {body:monthCalendarHtml(months)}}
 return null;
}
// "26y ef/niveauX • lxaa • 2.11 - TDM": the team, the teacher, the room and what the module is about.
function changeEntry(label){
 const parts=String(label||'').split('•').map(part=>part.trim()),cut=value=>{const at=value.indexOf(' - ');return at<0?[value,'']:[value.slice(0,at).trim(),value.slice(at+3).trim()]};
 if(parts.length>=3){const [room,title]=cut(parts.slice(2).join(' • '));return {team:parts[0],teacher:parts[1],room,title}}
 if(parts.length===2){const [teacher,title]=cut(parts[1]);return {team:parts[0],teacher,room:'',title}}
 const [team,title]=cut(parts[0]);return {team,teacher:'',room:'',title};
}
// Lectio's change list read into days, each with the day's notes and its modules; null when the table is not one.
function changesModel(data){
 const flat=value=>String(value||'').replace(/\s+/g,' ').trim(),days=[];let day=null,slot=null,week=null,weekNumber='';
 for(const section of data?.sections||[])for(const table of section.tables||[])for(const row of table.rows||[]){
  const cells=(row.cells||[]).map(cell=>({text:flat(cell.text),links:cell.links||[]})),used=cells.filter(cell=>cell.text||cell.links.length);
  if(!used.length||/^genereret\b/i.test(used[0].text))continue;
  const plain=used.every(cell=>!cell.links.length);
  // Ugeændringer is a grid with one column per day. A day's column ends with an empty cell that spans the rest of
  // the module, so the rows after it are one cell shorter: the cells always belong to the days still open, in order.
  const heads=cells.slice(1).map(cell=>cell.text.match(/^(\S+?dag)\s*\((\d{1,2})\/(\d{1,2})\)$/i));
  if(plain&&cells.length>2&&!cells[0].text&&heads.every(Boolean)){week={days:heads.map(date=>({name:date[1],date:+date[2],month:+date[3],week:weekNumber,notes:[],slots:[]})),open:[],noted:false};days.push(...week.days);continue}
  if(week){
   const module=cells[0].text.match(/^(\d+)\.\s*modul\s*(\d{1,2}[:.]\d{2})\s*-\s*(\d{1,2}[:.]\d{2})/i),fresh=module&&cells.length===week.days.length+1;
   if(!fresh&&!week.noted&&plain&&!cells[0].text&&cells.length===week.days.length+1){cells.slice(1).forEach((cell,index)=>{if(cell.text)week.days[index].notes.push(cell.text)});week.noted=true;continue}
   if(fresh){week.noted=true;week.open=week.days.map(item=>{const slot={label:module[1]+'. modul',time:module[2]+'–'+module[3],entries:[]};item.slots.push(slot);return slot})}
   const values=fresh?cells.slice(1):cells;
   if(values.length!==week.open.length)return null;
   week.open=week.open.filter((slot,index)=>{
    const cell=values[index];
    cell.links.forEach(link=>slot.entries.push({...changeEntry(flat(link.label||link.title)),link:String(link.id||link.url),note:'',time:'',state:''}));
    if(!cell.links.length&&cell.text)slot.entries.push({...changeEntry(cell.text),link:'',note:'',time:'',state:''});
    return cell.text||cell.links.length;
   });
   continue;
  }
  const weekRow=used.length===1&&plain&&used[0].text.match(/^uge\s*(\d{1,2})\b/i);
  if(weekRow){weekNumber=String(+weekRow[1]);continue}
  const date=used.length===1&&plain&&used[0].text.match(/^(\S+?dag)\s*\((\d{1,2})\/(\d{1,2})\)(?:\s*i\s*uge\s*(\d{1,2}))?/i);
  if(date){day={name:date[1],date:+date[2],month:+date[3],week:date[4]||'',notes:[],slots:[]};days.push(day);slot=null;continue}
  if(!day)continue;
  if(used.length===1&&plain&&cells.length<=2){day.notes.push(used[0].text);continue}
  if(cells.length>=3&&plain&&cells.every(cell=>cell.text&&cell.text.length<=24&&!/\d/.test(cell.text)))continue;
  // The module cell spans its rows, so the following rows lack it: the last cells are always time, activity, note.
  const count=cells.length,activity=cells[Math.max(0,count-2)],note=count>1?cells[count-1].text:'',time=count>2?cells[count-3].text:'',head=count>3?cells[count-4].text:'';
  if(head||!slot){const module=head.match(/^(\d+)\.\s*modul\s*(\d{1,2}[:.]\d{2})\s*-\s*(\d{1,2}[:.]\d{2})/i);slot={label:module?module[1]+'. modul':head,time:module?module[2]+'–'+module[3]:'',entries:[]};day.slots.push(slot)}
  const labels=activity.links.map(link=>flat(link.label||link.title)).filter(Boolean),state=flat(labels.reduce((left,label)=>left.split(label).join(' '),activity.text));
  if(activity.links.length)activity.links.forEach((link,index)=>slot.entries.push({...changeEntry(flat(link.label||link.title)),link:String(link.id||link.url),note,time,state:index?'':state}));
  else if(activity.text)slot.entries.push({...changeEntry(activity.text),link:'',note,time,state:''});
 }
 for(const item of days)item.slots=item.slots.filter(slot=>slot.entries.length);
 return days.length?days:null;
}
function changesDayTitle(day){return day.name.charAt(0).toLocaleUpperCase('da')+day.name.slice(1).toLocaleLowerCase('da')+' '+day.date+'. '+(DANISH_MONTHS[day.month-1]||'')}
function changesHtml(days){
 const row=entry=>{
  const body=`<span class="changes-team">${esc(entry.team)}</span><span class="changes-teacher">${esc(entry.teacher)}</span><span class="changes-room">${entry.room?`<i>${esc(entry.room)}</i>`:''}</span><span class="changes-text">${entry.time?`<em>${esc(entry.time)}</em>`:''}${entry.state?`<b>${esc(entry.state)}</b>`:''}${entry.title?`<strong>${esc(entry.title)}</strong>`:''}${entry.note?`<span>${esc(entry.note)}</span>`:''}</span>`;
  const find=esc([entry.team,entry.teacher,entry.room,entry.title,entry.note,entry.state].join(' ').toLocaleLowerCase('da')),off=/aflyst/i.test(entry.state)?' changes-off':'';
  return `<li data-changes-row="${find}">${entry.link?`<button type="button" class="changes-row${off}" data-feature-link="${esc(entry.link)}">${body}</button>`:`<div class="changes-row${off}">${body}</div>`}</li>`;
 };
 const many=days.length>1;
 // A day without changes (a weekend, a quiet day) says so: the list was an empty box, a bare line under the toolbar.
 return `<div class="changes">${days.map(day=>`<section class="changes-day">${many?`<header><h3>${esc(changesDayTitle(day))}</h3></header>`:''}${day.notes.length?`<p class="changes-notes">${ico('calendar')}<span>${day.notes.map(esc).join(' · ')}</span></p>`:''}${!day.slots.length&&!day.notes.length?`<p class="changes-none">Ingen ændringer${many?'':' denne dag'}.</p>`:''}${day.slots.map(slot=>`<div class="changes-slot"><div class="changes-when"><strong>${esc(slot.label)}</strong>${slot.time?`<span>${esc(slot.time)}</span>`:''}</div><ul>${slot.entries.map(row).join('')}</ul></div>`).join('')}</section>`).join('')}</div>`;
}
// Typing in the search field hides the rows, modules and days that do not match every word.
function applyChangesFind(root){
 const words=changesFind.toLocaleLowerCase('da').split(/\s+/).filter(Boolean);
 root.querySelectorAll('[data-changes-row]').forEach(item=>{item.hidden=!words.every(word=>item.dataset.changesRow.includes(word))});
 root.querySelectorAll('.changes-slot').forEach(slot=>{slot.hidden=!slot.querySelector('[data-changes-row]:not([hidden])')});
 root.querySelectorAll('.changes-day').forEach(day=>{day.hidden=!!words.length&&!day.querySelector('.changes-slot:not([hidden])')});
}
// Lectio's month calendar (Dag, Dato, Bemærkning, Uge for each month) read into months; null when the page is something else.
function monthCalendarModel(data){
 const flat=value=>String(value||'').replace(/\s+/g,' ').trim();
 const field=(data?.fields||[]).find(field=>/^måned$/i.test(flat(field.label))),start=String(field?.value||'').match(/^\d+_(\d{1,2})_(\d{4})$/);
 const tables=(data?.sections||[]).flatMap(section=>section.tables||[]).filter(table=>(table.columns||[]).map(flat).join('|').toLowerCase()==='dag|dato|bemærkning|uge');
 if(!start||!tables.length)return null;
 return tables.map((table,index)=>{
  const first=new Date(+start[2],+start[1]-1+index,1,12);
  return {year:first.getFullYear(),month:first.getMonth(),days:(table.rows||[]).map(row=>(row.cells||[]).map(cell=>flat(cell.text))).filter(cells=>/^\d{1,2}$/.test(cells[1]||'')).map(cells=>({name:cells[0],date:+cells[1],note:cells[2]||'',week:cells[3]||''}))};
 });
}
function monthCalendarHtml(months){
 const now=new Date();
 return `<div class="monthcal-grid">${months.map(month=>`<section class="monthcal"><h3>${esc(DANISH_MONTHS[month.month].replace(/^./,letter=>letter.toLocaleUpperCase('da'))+' '+month.year)}</h3><ol>${month.days.map(day=>{
  const weekday=new Date(month.year,month.month,day.date,12).getDay(),today=now.getFullYear()===month.year&&now.getMonth()===month.month&&now.getDate()===day.date;
  return `<li class="${[weekday===1?'monthcal-monday':'',weekday===0||weekday===6?'monthcal-off':'',today?'monthcal-today':''].filter(Boolean).join(' ')}"><span class="monthcal-week">${esc(day.week)}</span><span class="monthcal-day">${esc(day.name)}</span><span class="monthcal-date">${day.date}</span><span class="monthcal-note">${esc(day.note)}</span></li>`;
 }).join('')}</ol></section>`).join('')}</div>`;
}
// Studieplan: one subject at a time, its courses in the order they were taught and its assignments under their real
// titles (from the app's own assignment list). Every choice is made on the page from what is already fetched, so
// nothing has to be sent to Lectio and nothing needs an "Opdatér" button. "Alle år" reads the earlier school years once.
let studyplanScope='year',studyplanShow='all',studyplanSubject='',studyplanLinks=new Map();
let studyplanYears=null,studyplanYearsBusy=false,studyplanYearsError='',studyplanTasks=null,studyplanTasksPending=null;
const studyplanTidied=new WeakSet();
try{const kept=JSON.parse(localStorage.getItem('lectio-studyplan')||'{}');if(kept.scope==='all')studyplanScope='all';if(['courses','tasks'].includes(kept.show))studyplanShow=kept.show;if(typeof kept.subject==='string')studyplanSubject=kept.subject}catch{}
function studyplanIs(data){
 const sections=data?.sections||[];
 return /\/studieplan\.aspx/i.test(String(data?.url||''))&&sections.length>0&&sections.every(section=>(section.tables||[]).length===1&&String(section.tables[0].columns?.[0]||'')==='Forløb og opgaver');
}
// "3I DA" and "1.2, 1.11 SP" are Dansk and Spansk: the subject is the team's last word.
function studyplanSubjectName(team){
 const code=String(team||'').trim().split(/\s+/).pop()||'',known=typeof subjectLabels==='object'&&subjectLabels?subjectLabels[code.toUpperCase()]:'';
 return known||code.charAt(0).toLocaleUpperCase('da')+code.slice(1);
}
// "ma 9/11-26" is 9 November 2026; without a year ("ma 26/10") the school year decides: August-December is its first year.
function studyplanDate(text,schoolYear){
 const found=String(text||'').match(/(\d{1,2})\/(\d{1,2})(?:-(\d{2,4}))?/);if(!found)return null;
 const day=+found[1],month=+found[2],year=found[3]?(+found[3]<100?2000+ +found[3]:+found[3]):(+schoolYear||new Date().getFullYear())+(month<8?1:0);
 const date=new Date(year,month-1,day,12);
 return date.getMonth()===month-1&&date.getDate()===day?date:null;
}
function studyplanRange(start,end){
 if(start===null)return '';
 const from=new Date(start),to=new Date(end??start),part=(date,year)=>date.getDate()+'. '+DANISH_MONTHS[date.getMonth()].slice(0,3)+(year?' '+date.getFullYear():'');
 return to.getTime()===from.getTime()?part(from,true):part(from,from.getFullYear()!==to.getFullYear())+' – '+part(to,true);
}
function studyplanModel(years,tasks,now=new Date()){
 const subjects=new Map(),links=new Map(),known=new Map((tasks||[]).map(item=>[String(item.id),item]));
 for(const year of years||[])for(const section of year.sections||[]){
  const team=String(section.title||'').trim(),rows=(section.tables||[]).flatMap(table=>table.rows||[]);
  if(!team||!rows.length)continue;
  const name=studyplanSubjectName(team),key=name.toLocaleLowerCase('da');
  if(!subjects.has(key))subjects.set(key,{key,name,years:[]});
  const subject=subjects.get(key);
  let entry=subject.years.find(item=>item.value===String(year.value||''));
  if(!entry){entry={value:String(year.value||''),label:String(year.label||''),grade:'',teams:[],courses:[],tasks:[]};subject.years.push(entry)}
  if(!entry.teams.includes(team))entry.teams.push(team);
  entry.grade=entry.grade||(team.match(/^([1-9])(?!\d)/)||[])[1]||'';
  for(const row of rows){
   const cell=row.cells?.[0],link=cell?.links?.[0];if(!link||!link.url)continue;
   const id=String(link.id||link.url),exercise=(String(link.url).match(/[?&]exerciseid=(\d+)/i)||[])[1];
   if(links.has(id))continue;
   links.set(id,link);
   if(exercise){
    const item=known.get(exercise),due=item?Date.parse(item.deadline_iso||''):NaN;
    entry.tasks.push({id,title:String(item?.title||link.label||'Opgave'),due:Number.isFinite(due)?due:null,time:String(item?.student_time||''),status:String(item?.status||''),kind:String(item?.status_kind||''),absence:String(item?.absence||'')});
   }else{
    const period=String(row.cells?.[1]?.text||'').split(/\s+-\s+/),first=studyplanDate(period[0],year.value),last=studyplanDate(period[1],year.value)||first;
    const start=first?first.getTime():null,end=last?last.getTime():null;
    entry.courses.push({id,title:String(link.label||cell.text||'Forløb'),start,end,state:start===null?'':now.getTime()<start-43200000?'next':now.getTime()>end+43200000?'past':'now'});
   }
  }
 }
 const dated=(a,b)=>(a??Infinity)-(b??Infinity);
 for(const subject of subjects.values()){
  subject.years.sort((a,b)=>b.value.localeCompare(a.value));
  for(const entry of subject.years){entry.courses.sort((a,b)=>dated(a.start,b.start));entry.tasks.sort((a,b)=>dated(a.due,b.due))}
 }
 return {subjects:[...subjects.values()].sort((a,b)=>a.name.localeCompare(b.name,'da')),links};
}
function studyplanCount(count,one,many){return count?count+' '+(count===1?one:many):''}
function studyplanCourseHtml(course){
 return `<li class="studyplan-row${course.state?' is-'+course.state:''}"><button type="button" data-studyplan-link="${esc(course.id)}"><span class="studyplan-dot" aria-hidden="true"></span><span class="studyplan-title">${esc(course.title)}</span><span class="studyplan-when">${esc(studyplanRange(course.start,course.end))}</span>${course.state==='now'?'<b>Nu</b>':course.state==='next'?'<i>Kommende</i>':''}</button></li>`;
}
function studyplanTaskHtml(task){
 const facts=[task.due!==null?'Frist '+studyplanRange(task.due):'',task.time?task.time+' elevtimer':''].filter(Boolean).join(' · ');
 const badge=task.kind&&typeof assignmentBadge==='function'?assignmentBadge(task.kind,task.status,task.absence):'';
 return `<li class="studyplan-row studyplan-task"><button type="button" data-studyplan-link="${esc(task.id)}"><span class="studyplan-title">${esc(task.title)}</span><span class="studyplan-when">${esc(facts)}</span>${badge}</button></li>`;
}
function studyplanYearName(entry){return [entry.grade?entry.grade+'. år':'',entry.label].filter(Boolean).join(' · ')}
function studyplanHtml(model,{scope,show,subject,yearLabel='',earlier=true,busy=false,error=''}={}){
 const chosen=model.subjects.find(item=>item.key===subject)||null;
 const pick=(attribute,value,label,active)=>`<button type="button" ${attribute}="${esc(value)}" aria-pressed="${active}" class="${active?'active':''}">${esc(label)}</button>`;
 const bar=`<div class="studyplan-bar"><div class="mainmenu-subtabs" role="group" aria-label="Skoleår">${pick('data-studyplan-scope','year',yearLabel?'Skoleår '+yearLabel:'Dette skoleår',scope!=='all')}${earlier?pick('data-studyplan-scope','all','Alle år',scope==='all'):''}</div><div class="mainmenu-subtabs" role="group" aria-label="Indhold">${[['all','Forløb og opgaver'],['courses','Kun forløb'],['tasks','Kun opgaver']].map(([id,label])=>pick('data-studyplan-show',id,label,show===id)).join('')}</div></div>`;
 const chips=model.subjects.length?`<div class="mainmenu-subtabs studyplan-subjects" role="group" aria-label="Fag">${pick('data-studyplan-subject','','Alle fag',!chosen)}${model.subjects.map(item=>pick('data-studyplan-subject',item.key,item.name,item===chosen)).join('')}</div>`:'';
 const status=scope!=='all'?'':busy?'<p class="studyplan-status" role="status"><span class="integrated-loading"></span>Henter de tidligere skoleår fra Lectio …</p>':error?`<p class="notice" role="alert">De tidligere skoleår kunne ikke hentes: ${esc(error)} <button type="button" class="btn" data-studyplan-retry>Prøv igen</button></p>`:'';
 const courses=show!=='tasks',tasks=show!=='courses';
 const empty=text=>`<p class="studyplan-none">${text}</p>`;
 let body;
 if(chosen){
  const all=chosen.years.flatMap(entry=>entry.courses),now=all.find(course=>course.state==='now');
  const totals=[courses?studyplanCount(all.length,'forløb','forløb'):'',tasks?studyplanCount(chosen.years.reduce((sum,entry)=>sum+entry.tasks.length,0),'opgave','opgaver'):''].filter(Boolean).join(' · ')||'Intet i denne visning';
  body=`<header class="studyplan-head"><h3>${esc(chosen.name)}</h3><p>${esc(totals)}${now&&courses?` · I gang nu: <strong>${esc(now.title)}</strong>`:''}</p></header>`+chosen.years.map(entry=>`<section class="changes studyplan-year"><header><h4>${esc(studyplanYearName(entry)||'Studieplan')}</h4><span>${esc(entry.teams.join(', '))}</span></header><div class="studyplan-cols">${courses?`<div><h5>Forløb</h5>${entry.courses.length?`<ol class="studyplan-list studyplan-line">${entry.courses.map(studyplanCourseHtml).join('')}</ol>`:empty('Ingen forløb i studieplanen.')}</div>`:''}${tasks?`<div><h5>Opgaver</h5>${entry.tasks.length?`<ul class="studyplan-list">${entry.tasks.map(studyplanTaskHtml).join('')}</ul>`:empty('Ingen opgaver i studieplanen.')}</div>`:''}</div></section>`).join('');
 }else{
  // Alle fag: one card per subject with its latest, enough to see where each subject is; the whole subject is one press away.
  body=model.subjects.length?`<div class="studyplan-grid">${model.subjects.map(item=>{
   const all=item.years.flatMap(entry=>entry.courses),work=item.years.flatMap(entry=>entry.tasks);
   // The newest three courses: what is going on now and just before it. Assignments are only listed here when "Kun opgaver" is chosen;
   // a subject without courses says so and keeps its assignments one press away.
   const begun=all.filter(course=>course.state!=='next'),latest=[...(begun.length?begun:all)].sort((a,b)=>(b.start??0)-(a.start??0)).slice(0,3);
   const shown=(courses?latest.map(studyplanCourseHtml):tasks?[...work].sort((a,b)=>(b.due??0)-(a.due??0)).slice(0,3).map(studyplanTaskHtml):[]).join('');
   const totals=[courses?studyplanCount(all.length,'forløb','forløb'):'',tasks?studyplanCount(work.length,'opgave','opgaver'):''].filter(Boolean).join(' · ');
   const teams=item.years[0]?.teams.join(', ')||'';
   return `<section class="changes studyplan-card"><button type="button" class="studyplan-card-head" data-studyplan-subject="${esc(item.key)}"><span><strong>${esc(item.name)}</strong><small>${esc(teams)}</small></span><span class="studyplan-total">${esc(totals)}</span>${ico('arrow')}</button>${shown?`<ol class="studyplan-list">${shown}</ol>`:empty(courses?'Ingen forløb i studieplanen endnu.':'Ingen opgaver endnu.')}</section>`;
  }).join('')}</div>`:'<p class="integrated-empty">Der er ingen forløb eller opgaver i studieplanen for dette skoleår.</p>';
 }
 return `<div class="studyplan">${bar}${chips}${status}${body}</div>`;
}
function studyplanView(data){
 // The year Lectio is on is always drawn from the page itself, which is the copy that gets refreshed.
 const year=String(data.context_year||''),own={value:year,label:mainMenuYearLabel(year),sections:data.sections},all=studyplanScope==='all'&&studyplanYears;
 const model=studyplanModel(all?studyplanYears.years.map(other=>String(other.value)===year?{...other,sections:data.sections}:other):[own],studyplanTasks);
 studyplanLinks=model.links;
 return {noForm:true,body:studyplanHtml(model,{scope:studyplanScope,show:studyplanShow,subject:studyplanSubject,yearLabel:mainMenuYearLabel(year),earlier:!mainMenuYear||mainMenuYear.options.length>1,busy:studyplanYearsBusy,error:studyplanYearsError})};
}
async function studyplanLoadYears(){
 if(studyplanYearsBusy)return;
 studyplanYearsBusy=true;studyplanYearsError='';paintFeature('mainmenu');
 try{const result=await api('lectio-studyplan-years',{},170000);if(!Array.isArray(result?.years))throw Error('Lectio svarede ikke med en studieplan.');studyplanYears=result}
 catch(error){
  studyplanYearsError=error.message;
  // A read that failed halfway may have left Lectio on another school year: the page then says which, with its "Skift til …" line.
  try{const fresh=readMainMenuYear(await api('lectio-feature-load',{feature:'mainmenu',refresh:true},60000));if(fresh&&mainMenuYear&&fresh.value!==mainMenuYear.value){syncSchoolYear({value:fresh.value,current:mainMenuYear.current});shareSchoolYear()}}catch{}
 }
 finally{studyplanYearsBusy=false;paintFeature('mainmenu')}
}
// The real titles, deadlines and statuses: every assignment from every school year, as the Opgaver page reads them.
function studyplanLoadTasks({refresh=false}={}){
 if(studyplanTasksPending||studyplanTasks&&!refresh)return;
 studyplanTasksPending=api('lectio-assignments',{current:false,this_term:false},60000).then(result=>{if(Array.isArray(result?.items)){studyplanTasks=result.items;paintFeature('mainmenu')}}).catch(()=>{}).finally(()=>{studyplanTasksPending=null});
}
function studyplanKeep(){try{localStorage.setItem('lectio-studyplan',JSON.stringify({scope:studyplanScope,show:studyplanShow,subject:studyplanSubject}))}catch{}}
// Lectio remembers "Kun opgaver" and "Horisontal" from an earlier visit; both hide courses here, so they are set back by themselves,
// once for each fetched page: an answer Lectio refuses is not asked again.
function studyplanOff(data){
 return /\/studieplan\.aspx/i.test(String(data?.url||''))&&(data.fields||[]).find(item=>/^visningstype$/i.test(String(item.label||'').trim())&&item.type==='select'&&item.options?.length&&String(item.value)!==String(item.options[0].value)||/^horisontal$/i.test(String(item.label||'').trim())&&item.type==='checkbox'&&item.value===true)||null;
}
function studyplanTidy(root,state){
 const data=state.data,field=studyplanOff(data);if(!field||field.readonly||state.busy||studyplanTidied.has(data))return;
 const action=(data.actions||[]).find(item=>item.field===field.id&&!item.mutating);if(!action)return;
 const value=field.type==='checkbox'?false:String(field.options[0].value);
 const control=[...root.querySelectorAll('[data-feature-field]')].find(input=>input.dataset.featureField===String(field.id));
 if(control){if(field.type==='checkbox')control.checked=false;else control.value=value}
 state.draft={...state.draft,[field.id]:value};studyplanTidied.add(data);runFeatureAction(state.feature,action);
}
function studyplanBind(root,state){
 // Tidying sends the page to Lectio and paints again, so it is the last thing done.
 if(!root.querySelector('.studyplan'))return studyplanTidy(root,state);
 studyplanLoadTasks();
 // The earlier years are kept on the Mac as they are read, so they are only read from a plan shown the usual way.
 if(studyplanScope==='all'&&!studyplanYears&&!studyplanYearsBusy&&!studyplanYearsError&&!studyplanOff(state.data))studyplanLoadYears();
 const choose=(attribute,set)=>root.querySelectorAll('['+attribute+']').forEach(button=>button.onclick=()=>{
  set(button.getAttribute(attribute));studyplanKeep();paintFeature(state.feature);
  [...root.querySelectorAll('['+attribute+']')].find(next=>next.getAttribute(attribute)===button.getAttribute(attribute)&&!next.classList.contains('studyplan-card-head'))?.focus();
 });
 choose('data-studyplan-scope',value=>{studyplanScope=value;studyplanYearsError=''});
 choose('data-studyplan-show',value=>{studyplanShow=value});
 choose('data-studyplan-subject',value=>{studyplanSubject=value});
 root.querySelector('[data-studyplan-retry]')?.addEventListener('click',()=>studyplanLoadYears());
 root.querySelector('[data-feature-refresh]')?.addEventListener('click',()=>studyplanLoadTasks({refresh:true}));
 root.querySelectorAll('[data-studyplan-link]').forEach(button=>button.onclick=async()=>{
  const link=studyplanLinks.get(button.dataset.studyplanLink);if(!link||button.disabled)return;
  button.disabled=true;
  try{if(!await routeIntegratedCoreLink(link))await loadFeature(state.feature,{url:link.url,pushHistory:true})}
  catch(error){toast(error.message)}finally{button.disabled=false}
 });
 studyplanTidy(root,state);
}
// A course (forløb) from the study plan: what it is about first, then its lessons in order, each with only what it had.
// The backend has already left out Lectio's print layout ("Intet indhold", the toolbar, the lesson written twice).
function courseLinkHtml(link){
 return link.kind==='file'?featureLinkHtml(link):`<button type="button" class="integrated-inline-link" data-feature-link="${esc(link.id||link.url)}">${esc(String(link.label||'Vis'))}</button>`;
}
function courseLessonHtml(lesson,links){
 const day=/^\d{4}-\d{2}-\d{2}$/.test(lesson.date||'')?new Date(lesson.date+'T12:00:00'):null;
 const when=day?['sø','ma','ti','on','to','fr','lø'][day.getDay()]+' '+day.getDate()+'. '+DANISH_MONTHS[day.getMonth()].slice(0,3):'';
 const facts=[lesson.module,lesson.time].filter(Boolean).join(' · '),link=links.get(String(lesson.link||''));
 const outside=item=>(item.external||[]).filter(entry=>/^https:\/\//i.test(String(entry.url||''))).map(entry=>`<a class="integrated-link" href="${esc(entry.url)}" target="_blank" rel="noopener noreferrer">${ico('external')}<span>${esc(entry.label||entry.url)}</span></a>`).join('');
 const groups=(lesson.groups||[]).map(group=>`<div class="course-group"><h5>${esc(group.title)}</h5>${(group.items||[]).map(item=>`<div class="course-item">${item.title?`<strong>${esc(item.title)}</strong>`:''}${item.text?`<p>${esc(item.text)}</p>`:''}${(item.links||[]).length||(item.external||[]).length?`<div class="integrated-links">${(item.links||[]).map(courseLinkHtml).join('')}${outside(item)}</div>`:''}</div>`).join('')}</div>`).join('');
 const title=lesson.title||(lesson.note||groups?'':'Ingen noter til modulet');
 const head=title?(link&&lesson.title?`<button type="button" class="course-title" data-feature-link="${esc(link.id)}">${esc(title)}</button>`:`<span class="course-title">${esc(title)}</span>`):'';
 return `<li class="course-lesson${lesson.title||lesson.note||groups?'':' is-bare'}"><div class="course-when"><strong>${esc(when)}</strong><span>${esc(facts)}</span></div><div class="course-what">${head}${lesson.note?`<p class="course-note">${esc(lesson.note)}</p>`:''}${groups}</div></li>`;
}
function courseHtml(data){
 const course=data.course,links=new Map((data.sections||[]).flatMap(section=>section.links||[]).map(link=>[String(link.id),link]));
 const facts=(course.facts||[]).map(fact=>`<div><dt>${esc(fact.label)}</dt><dd>${esc(fact.value)}</dd></div>`).join('');
 const text=String(course.description||''),lessons=course.lessons||[];
 const about=text?`<details class="course-text" ${text.length<=700?'open':''}><summary>Forløbsbeskrivelse</summary><p>${esc(text)}</p></details>`:'';
 return `<div class="course">${facts||about?`<section class="changes course-about">${facts?`<dl class="course-facts">${facts}</dl>`:''}${about}</section>`:''}<h3 class="course-heading">Moduler <span>${lessons.length}</span></h3>${lessons.length?`<ol class="changes course-lessons">${lessons.map(lesson=>courseLessonHtml(lesson,links)).join('')}</ol>`:'<p class="integrated-empty">Der er ingen moduler i forløbet endnu.</p>'}</div>`;
}
// A Hovedmenu page's links: the ones already in its table, the arrows' own and Lectio's shortcut hints are not repeated;
// single letters (A-Å) become one row, names a tight grid.
function mainMenuSectionHtml(section,steps){
 const name=link=>String(link.label||link.title||'').trim(),arrows=new Set([steps?.prev,steps?.next].filter(Boolean));
 const inTable=featureTableLinkIds(section);
 const links=(section.links||[]).filter(link=>link&&link.url&&!inTable.has(String(link.id||link.url))&&!arrows.has(link)&&!/^genvej:/i.test(name(link)));
 const button=link=>link.kind==='file'?featureLinkHtml(link):`<button type="button" data-feature-link="${esc(link.id||link.url)}">${esc(name(link)||'Vis')}</button>`;
 const isShort=link=>link.kind!=='file'&&name(link).length>0&&name(link).length<=2,short=links.filter(isShort),long=links.filter(link=>!isShort(link));
 // Lectio leaves out the letter being shown; with only that one missing from A-Å, it stands in its place, marked as
 // the one shown (13.12.2026: "Elev" listed the A names with no A in the row).
 const alphabet=[...'ABCDEFGHIJKLMNOPQRSTUVWXYZÆØÅ'],letters=new Set(short.map(link=>name(link).toLocaleUpperCase('da'))),missing=alphabet.filter(letter=>!letters.has(letter));
 const letterRow=short.length>=20&&missing.length===1?alphabet.map(letter=>letter===missing[0]?`<button type="button" class="selected" aria-current="true" disabled>${letter}</button>`:button(short.find(link=>name(link).toLocaleUpperCase('da')===letter))).join('')+short.filter(link=>!alphabet.includes(name(link).toLocaleUpperCase('da'))).map(button).join(''):short.map(button).join('');
 return featureSectionHtml({...section,links:[]})+(short.length?`<div class="mainmenu-letters">${letterRow}</div>`:'')+(long.length?`<div class="mainmenu-links">${long.map(button).join('')}</div>`:'');
}
// Dokumenter: everything the teachers hand out. Lectio keeps it in a folder per team with "Aktiviteter" and
// "Holdmaterialer" under it; here each subject is one folder with all its files, named after the subject.
let documentsFind='',documentsKept=[],documentsChosen='';
// The page has two sides: what the teachers handed out, and the student's own answers ("Mine dokumenter" on the Mac, a folder per subject).
let documentsSide='teachers',documentsOwnList=[],documentsOwnChosen='',documentsOwnBusy=false,documentsOwnError='',documentsOwnSequence=0,documentsOwnPath='',documentsOwnLoose=[];
// The files lying directly in the root, outside every folder, are chosen by this key. No folder can be named "/",
// so the group is never mixed up with a folder, also not one the student named "Løse filer".
const DOCUMENTS_OWN_LOOSE='/';
const documentsNames=new Map();
// "Hold / 3I VØ / Aktiviteter" is the folder Aktiviteter under 3I VØ under Hold.
function documentsFolders(data){
 const links=(data?.sections||[]).filter(section=>section.title==='Mapper').flatMap(section=>section.links||[]);
 return links.map(link=>{const path=String(link.label||'').split(' / ').map(part=>part.trim()).filter(Boolean);return {path,name:path[path.length-1]||'',depth:Math.max(0,path.length-1),url:link.url}}).filter(folder=>folder.name&&folder.url);
}
// "3I AF" is Afsætning. A team that is not a subject ("3I klassemodul") keeps its own word.
function documentsSubject(team){
 const code=typeof subject==='function'?subject({title:team}):'';
 if(typeof subjectLabels==='object'&&subjectLabels&&subjectLabels[code])return subjectLabels[code];
 const rest=String(team||'').replace(/^\S+\s+/,'').trim()||String(team||'');
 return rest.charAt(0).toLocaleUpperCase('da')+rest.slice(1);
}
// What the list to the left offers: Lectio's single folders as they are, and one entry for each team with every folder under it.
function documentsEntries(data){
 const folders=documentsFolders(data),entries=[];
 for(const top of folders.filter(folder=>folder.depth===0)){
  const teams=folders.filter(folder=>folder.depth===1&&folder.path[0]===top.name);
  if(!teams.length){entries.push({key:top.url,name:top.name,team:'',top:'',urls:[top.url]});continue}
  const group=teams.map(team=>({key:team.url,name:top.name==='Hold'?documentsSubject(team.name):team.name,team:team.name,top:top.name,urls:folders.filter(folder=>folder.path[0]===top.name&&folder.path[1]===team.name).map(folder=>folder.url)}));
  // Two teams in the same subject are told apart by the team's own name.
  const shared=new Set(group.map(entry=>entry.name).filter((name,index,all)=>all.indexOf(name)!==index));
  for(const entry of group)if(shared.has(entry.name))entry.name+=' ('+entry.team+')';
  if(top.name==='Hold')group.sort((a,b)=>a.name.localeCompare(b.name,'da'));
  entries.push(...group);
 }
 return entries;
}
// The subjects the student has now: the teams of the newest class year ("3I DA", not last year's "2X DA") that are subjects.
function documentsCurrentSubjects(entries){
 const known=new Set(Object.values(typeof subjectLabels==='object'&&subjectLabels?subjectLabels:{}));
 const teams=entries.filter(entry=>entry.top==='Hold'&&known.has(documentsSubject(entry.team))),year=team=>parseInt(team,10)||0,newest=Math.max(0,...teams.map(entry=>year(entry.team)));
 return [...new Set(teams.filter(entry=>year(entry.team)===newest).map(entry=>documentsSubject(entry.team)))];
}
function documentFormat(name){
 // "kap 7.5.pptx Afsnit": a title may go on after the file's ending.
 const ending=((String(name||'').match(/\.([a-z0-9]{2,5})\s*$/i)||String(name||'').match(/\.(docx?|pptx?|xlsx?|pdf)(?=\s)/i)||[])[1]||'').toLowerCase();
 return /^docx?$|^rtf$|^odt$/.test(ending)?'Word':/^xlsx?$|^csv$|^ods$/.test(ending)?'Excel':/^pp[ts]x?$|^odp$/.test(ending)?'PowerPoint':ending==='pdf'?'PDF':/^png$|^jpe?g$|^gif$|^webp$|^heic$/.test(ending)?'Billede':ending==='zip'?'Zip':ending==='txt'?'Tekst':/^mp4$|^mov$|^m4v$/.test(ending)?'Video':/^mp3$|^m4a$|^wav$/.test(ending)?'Lyd':'Fil';
}
// "on 18/11 5. modul" or "19/10-2026" as a number to sort by; a date without a year is the latest one that is not far ahead of today.
function documentsWhen(text,today=new Date()){
 const match=String(text||'').match(/(\d{1,2})\/(\d{1,2})(?:-(\d{4}))?/);if(!match)return 0;
 const date=new Date(Number(match[3]||today.getFullYear()),Number(match[2])-1,Number(match[1]),12);
 if(!match[3]&&date-today>60*86400000)date.setFullYear(date.getFullYear()-1);
 return date.getTime()+Number((String(text).match(/(\d+)\.\s*modul/)||[])[1]||0);
}
// A folder's table (Dato, Filnavn, Kommentar, Størrelse) as files; the cells are found by their heading.
function documentsFiles(data){
 const flat=value=>String(value||'').replace(/\s+/g,' ').trim(),files=[];
 for(const section of data?.sections||[])for(const table of section.tables||[]){
  const columns=(table.columns||[]).map(column=>flat(column).toLowerCase()),at=name=>columns.findIndex(column=>column.startsWith(name));
  const nameAt=at('filnavn'),dateAt=at('dato'),noteAt=at('kommentar'),sizeAt=at('størrelse');
  for(const row of table.rows||[]){
   const cells=row.cells||[],cell=nameAt>=0?cells[nameAt]:cells.find(cell=>(cell.links||[]).length),link=(cell?.links||[])[0];
   if(!link)continue;
   const text=index=>index>=0&&cells[index]?flat(cells[index].text):'',note=text(noteAt).replace(/\s*\.{3}$/,'…');
   files.push({name:flat(cell.text)||flat(link.label||link.title),link:String(link.id||link.url),url:link.url,date:text(dateAt),full:String(row.date||''),note,size:text(sizeAt)});
  }
 }
 return files;
}
// The pages of one entry's folders as one page: every file once, the newest first.
function documentsMerged(entry,pages){
 const seen=new Set(),rows=[];
 for(const page of pages)for(const file of documentsFiles(page)){
  if(seen.has(file.url))continue;seen.add(file.url);
  const source=(page.sections||[]).flatMap(section=>section.tables||[]).flatMap(table=>table.rows||[]).flatMap(row=>row.cells||[]).flatMap(cell=>cell.links||[]).find(link=>link.url===file.url);
  rows.push({when:documentsWhen((file.full?file.full+' ':'')+file.date),date:file.full,cells:[{text:file.date,links:[]},{text:file.name,links:[source]},{text:file.note,links:[]},{text:file.size,links:[]}]});
 }
 rows.sort((a,b)=>b.when-a.when);
 const first=pages[0]||{};
 return {...first,feature:'documents',url:entry.key,cached:pages.some(page=>page.cached),sections:[...(first.sections||[]).filter(section=>section.title==='Mapper'),{title:'Dokumenter',text:'',links:[],images:[],tables:[{columns:['Dato','Filnavn','Kommentar','Størrelse'],rows:rows.map(row=>({cells:row.cells,date:row.date}))}]}]};
}
// A file's logo follows its ending; a file listed by a free title gets it from the name Lectio serves it under.
// The kinds without a program of their own get a sheet in the same style as the PDF logo, with the kind written on it.
const DOCUMENT_TILES={Billede:['IMG','#2f9e6b','#a9e2c6'],Zip:['ZIP','#8a6d3b','#e2cfa6'],Tekst:['TXT','#5f6b7a','#c9d1db'],Video:['VID','#7a4fd6','#cbb9f5'],Lyd:['LYD','#d6612f','#f5c6ae'],Fil:['FIL','#7b8494','#d5dae2']};
function documentLogo(file){
 const own=documentFormat(file.name),format=own!=='Fil'?own:documentFormat(documentsNames.get(file.url)||''),tile=DOCUMENT_TILES[format];
 if(!tile)return bookFormatIcon(format);
 return `<svg class="docs-tile-icon" viewBox="0 0 64 64" aria-hidden="true"><rect x="2" y="2" width="60" height="60" rx="14" fill="#f4f4f7" stroke="#e1e2e7" stroke-width="1"/><path d="M19 10h18l12 12v29a3 3 0 0 1-3 3H19a3 3 0 0 1-3-3V13a3 3 0 0 1 3-3Z" fill="${tile[1]}" stroke="none"/><path d="M37 10v9a3 3 0 0 0 3 3h9Z" fill="${tile[2]}" stroke="none"/><text stroke="none" x="32.5" y="45" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif" font-size="12" font-weight="800" letter-spacing=".4" fill="#fff">${tile[0]}</text></svg>`;
}
function documentsViewHtml(state){
 // While a folder is being fetched the list to the left stays, with the pressed entry marked.
 const data=state.data,entries=data?documentsEntries(data):documentsKept;
 if(data&&entries.length)documentsKept=entries;
 const shown=entries.length?entries:documentsKept,files=documentsFiles(data),chosen=shown.find(entry=>entry.key===documentsChosen),stamp=data?.updated?new Date(data.updated):null,valid=stamp&&!Number.isNaN(stamp.getTime());
 if(documentsSide==='own')return documentsOwnHtml();
 const tree=shown.map(entry=>`<button type="button" class="docs-folder${entry===chosen?' active':''}" data-documents-entry="${esc(entry.key)}" ${entry===chosen?'aria-current="true"':''}>${ico('folder')}<span>${esc(entry.name)}</span></button>`).join('');
 const sameDay=valid&&stamp.toDateString()===new Date().toDateString(),when=valid?(data.cached||state.error?'Gemt ':'')+stamp.toLocaleString('da-DK',sameDay?{hour:'2-digit',minute:'2-digit'}:{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'';
 const row=file=>`<li data-documents-row="${esc((file.name+' '+file.note+' '+file.date).toLocaleLowerCase('da'))}"><button type="button" class="docs-file" data-feature-link="${esc(file.link)}"><span class="docs-file-logo">${documentLogo(file)}</span><span class="docs-file-name"><strong>${esc(file.name)}</strong>${file.note?`<small>${esc(file.note)}</small>`:''}</span><span class="docs-file-date">${esc(file.date)}</span><span class="docs-file-size">${esc(file.size)}</span></button></li>`;
 const status=state.error?`<p class="notice" role="alert">${esc(state.error)}</p>`:'';
 const head=`<header class="docs-head"><div class="docs-title">${chosen?`<h2>${esc(chosen.name)}</h2>`:''}${files.length?`<span class="mainmenu-badge">${files.length}</span>`:''}</div><div class="mainmenu-tools">${files.length?`<label class="mainmenu-find">${ico('search')}<input type="search" data-documents-find placeholder="Søg" aria-label="Søg i mappen" autocomplete="off" spellcheck="false"></label>`:''}${when?`<span class="mainmenu-stamp">${esc(when)}</span>`:''}<button type="button" class="mainmenu-refresh" data-documents-refresh aria-label="Opdatér" title="Opdatér" ${state.busy?'disabled aria-busy="true"':''}>${ico('refresh')}${state.busy?'<span>Henter …</span>':state.error?'<span>Prøv igen</span>':''}</button></div></header>`;
 const body=state.busy&&!files.length?'<div class="docs-wait" role="status"><span class="integrated-loading"></span></div>':files.length?`<ul class="docs-list">${files.map(row).join('')}</ul>`:'';
 return `<div class="docs"><nav class="docs-folders" aria-label="Mapper">${documentsSidesHtml()}${tree}</nav><section class="docs-files">${head}${status}${body}</section></div>`;
}
function documentsSidesHtml(){
 const side=(key,label)=>`<button type="button" role="tab" data-documents-side="${key}" aria-selected="${documentsSide===key}" class="${documentsSide===key?'active':''}">${label}</button>`;
 return `<div class="docs-sides" role="tablist">${side('teachers','Lærernes')}${side('own','Mine')}</div>`;
}
function documentsOwnSize(bytes){return bytes>=1048576?(bytes/1048576).toFixed(1).replace('.',',')+' MB':Math.max(1,Math.round(bytes/1024))+' KB'}
// The folder opened first: the first with files, else the loose files, else the first folder.
function documentsOwnFirst(){return (documentsOwnList.find(subject=>subject.files.length)||(documentsOwnLoose.length?{name:DOCUMENTS_OWN_LOOSE}:documentsOwnList[0])||{}).name||''}
// The student's own side: a folder per subject. A folder inside it is one row that opens; every row has a delete button
// that takes the file (or the whole folder) out at once, without asking. Files lying loose in the root are one group at the
// top, shown like a folder, and only while there are any.
function documentsOwnHtml(){
 const loose=documentsOwnLoose.length?{name:'Løse filer',files:documentsOwnLoose}:null;
 const chosen=documentsOwnChosen===DOCUMENTS_OWN_LOOSE?loose:documentsOwnList.find(subject=>subject.name===documentsOwnChosen),all=chosen?.files||[],here=documentsOwnPath,prefix=here?here+'/':'';
 const inside=all.filter(file=>!here||file.folder===here||(file.folder||'').startsWith(prefix)),files=inside.filter(file=>(file.folder||'')===here),folders=new Map();
 for(const file of inside){
  if((file.folder||'')===here)continue;
  const name=file.folder.slice(prefix.length).split('/')[0],entry=folders.get(name)||{name,count:0,size:0,modified:0};
  entry.count++;entry.size+=file.size;entry.modified=Math.max(entry.modified,file.modified);folders.set(name,entry);
 }
 const tree=(loose?`<button type="button" class="docs-folder docs-own-loose${loose===chosen?' active':''}" data-own-subject="${DOCUMENTS_OWN_LOOSE}" ${loose===chosen?'aria-current="true"':''}>${ico('file')}<span>${esc(loose.name)}</span></button>`:'')+documentsOwnList.map(subject=>`<button type="button" class="docs-folder${subject===chosen?' active':''}" data-own-subject="${esc(subject.name)}" ${subject===chosen?'aria-current="true"':''}>${ico('folder')}<span>${esc(subject.name)}</span></button>`).join('');
 const when=item=>new Date(item.modified*1000).toLocaleDateString('da-DK',{day:'numeric',month:'short',year:'numeric'});
 const remove=(attribute,value,name)=>`<button type="button" class="docs-own-delete" ${attribute}="${esc(value)}" aria-label="Slet ${esc(name)}" title="Slet">${ico('close')}</button>`;
 const folderRow=folder=>`<li class="docs-own-row" data-documents-row="${esc(folder.name.toLocaleLowerCase('da'))}"><button type="button" class="docs-file" data-own-folder="${esc(prefix+folder.name)}"><span class="docs-file-logo">${ico('folder')}</span><span class="docs-file-name"><strong>${esc(folder.name)}</strong><small>${folder.count} ${folder.count===1?'fil':'filer'}</small></span><span class="docs-file-date">${esc(when(folder))}</span><span class="docs-file-size">${esc(documentsOwnSize(folder.size))}</span></button>${remove('data-own-delete-folder',prefix+folder.name,folder.name)}</li>`;
 const row=file=>`<li class="docs-own-row" data-documents-row="${esc(file.name.toLocaleLowerCase('da'))}"><button type="button" class="docs-file" data-own-document="${esc(file.id)}"><span class="docs-file-logo">${documentLogo({name:file.name,url:''})}</span><span class="docs-file-name"><strong>${esc(file.name)}</strong></span><span class="docs-file-date">${esc(when(file))}</span><span class="docs-file-size">${esc(documentsOwnSize(file.size))}</span></button>${remove('data-own-delete',file.id,file.name)}</li>`;
 const status=documentsOwnError?`<p class="notice" role="alert">${esc(documentsOwnError)}</p>`:'';
 const rows=[...[...folders.values()].sort((a,b)=>a.name.localeCompare(b.name,'da')).map(folderRow),...files.map(row)];
 const title=chosen?`${here?`<button type="button" class="mainmenu-refresh" data-own-up aria-label="Tilbage" title="Tilbage">${ico('left')}</button>`:''}<h2>${esc(here?here.split('/').pop():chosen.name)}</h2>`:'';
 const head=`<header class="docs-head"><div class="docs-title">${title}${inside.length?`<span class="mainmenu-badge">${inside.length}</span>`:''}</div><div class="mainmenu-tools">${rows.length?`<label class="mainmenu-find">${ico('search')}<input type="search" data-documents-find placeholder="Søg" aria-label="Søg i mappen" autocomplete="off" spellcheck="false"></label>`:''}<button type="button" class="mainmenu-refresh" data-own-reveal aria-label="Vis i Finder" title="Vis i Finder">${ico('folder')}</button><button type="button" class="mainmenu-refresh" data-documents-refresh aria-label="Opdatér" title="Opdatér" ${documentsOwnBusy?'disabled aria-busy="true"':''}>${ico('refresh')}</button></div></header>`;
 const body=documentsOwnBusy&&!documentsOwnList.length?'<div class="docs-wait" role="status"><span class="integrated-loading"></span></div>':rows.length?`<ul class="docs-list">${rows.join('')}</ul>`:'';
 return `<div class="docs"><nav class="docs-folders" aria-label="Mapper">${documentsSidesHtml()}${tree}</nav><section class="docs-files">${head}${status}${body}</section></div>`;
}
// Reads the folders on the Mac. The current subjects (known once Lectio's team list is read) each get a folder.
async function ownDocumentsLoad({quiet=false}={}){
 const sequence=++documentsOwnSequence;
 if(!quiet){documentsOwnBusy=true;documentsOwnError='';paintFeature('documents')}
 try{
  const result=await api('lectio-own-documents',{action:'list',subjects:documentsCurrentSubjects(documentsKept)},60000);
  if(sequence!==documentsOwnSequence)return;
  documentsOwnList=Array.isArray(result.subjects)?result.subjects:[];documentsOwnLoose=Array.isArray(result.loose)?result.loose:[];
  const still=documentsOwnChosen===DOCUMENTS_OWN_LOOSE?documentsOwnLoose.length>0:documentsOwnList.some(subject=>subject.name===documentsOwnChosen);
  if(!still){documentsOwnPath='';documentsOwnChosen=documentsOwnFirst()}
 }catch(error){if(sequence===documentsOwnSequence&&!quiet)documentsOwnError=error.message}
 finally{if(sequence===documentsOwnSequence){documentsOwnBusy=false;paintFeature('documents')}}
}
async function ownDocumentsOpen(){
 // The folders are named after the current subjects, so Lectio's team list is read first when it is not known yet.
 if(!documentsKept.length){
  try{documentsKept=documentsEntries(await api('lectio-feature-load',{feature:'documents'},60000))}catch{}
 }
 return ownDocumentsLoad();
}
// The delete button: the row is gone at once; the file itself is taken out of the folder behind it.
async function discardOwnDocument(id){
 const subject=documentsOwnList.find(subject=>subject.files.some(file=>file.id===id));
 if(subject)subject.files=subject.files.filter(file=>file.id!==id);
 else if(documentsOwnLoose.some(file=>file.id===id)){
  // The last loose file gone, the group goes with it.
  documentsOwnLoose=documentsOwnLoose.filter(file=>file.id!==id);
  if(!documentsOwnLoose.length&&documentsOwnChosen===DOCUMENTS_OWN_LOOSE)documentsOwnChosen=documentsOwnFirst();
 }else return;
 paintFeature('documents');
 try{await api('lectio-own-documents',{action:'discard',id},30000)}
 catch(error){toast(error.message);ownDocumentsLoad({quiet:true})}
}
async function discardOwnFolder(folder){
 const subject=documentsOwnList.find(subject=>subject.name===documentsOwnChosen);if(!subject)return;
 subject.files=subject.files.filter(file=>file.folder!==folder&&!(file.folder||'').startsWith(folder+'/'));paintFeature('documents');
 try{await api('lectio-own-documents',{action:'discard',subject:subject.name,folder},60000)}
 catch(error){toast(error.message);ownDocumentsLoad({quiet:true})}
}
// Files dragged from the Mac onto a subject, a folder or the list are put in that folder on the Mac, one after the other.
// Dropped on the loose files, they are put directly in the root. One that cannot be sent (a folder among them) does not
// stop the rest, and is named.
async function addOwnDocuments(files,subject,folder){
 if(!files.length||!subject)return;
 documentsOwnBusy=true;paintFeature('documents');
 const failed=[];
 for(const file of files)try{
  const query=new URLSearchParams({subject,folder:folder||'',name:file.name});
  const response=await fetch('/api/own-document-file?'+query,{method:'POST',headers:{'X-Lectio-Token':token,'Content-Type':'application/octet-stream'},body:file}).catch(()=>{throw Error('Filen kunne ikke sendes.')});
  const result=await response.json().catch(()=>({}));if(!response.ok)throw Error(result.error||'Filen kunne ikke gemmes.');
 }catch(error){failed.push(file.name+': '+error.message)}
 if(failed.length)toast(failed.join(' '));
 await ownDocumentsLoad({quiet:true});
}
function bindOwnDocumentDrops(root){
 const accepts=event=>[...(event.dataTransfer?.types||[])].includes('Files');
 const zone=(element,target)=>{
  element.ondragover=event=>{if(!accepts(event))return;event.preventDefault();event.stopPropagation();event.dataTransfer.dropEffect='copy';element.classList.add('is-dragging')};
  element.ondragleave=()=>element.classList.remove('is-dragging');
  element.ondrop=event=>{if(!accepts(event))return;event.preventDefault();event.stopPropagation();element.classList.remove('is-dragging');const [subject,folder]=target();addOwnDocuments([...event.dataTransfer.files],subject,folder)};
 };
 root.querySelectorAll('[data-own-subject]').forEach(button=>zone(button,()=>[button.dataset.ownSubject,'']));
 root.querySelectorAll('[data-own-folder]').forEach(button=>zone(button,()=>[documentsOwnChosen,button.dataset.ownFolder]));
 const list=root.querySelector('.docs-files');if(list&&documentsSide==='own')zone(list,()=>[documentsOwnChosen,documentsOwnPath]);
}
// One of the student's own files, shown in the app like the teachers' files.
async function openOwnDocument(id,button){
 if(button.disabled)return;
 const file=[...documentsOwnLoose,...documentsOwnList.flatMap(subject=>subject.files)].find(file=>file.id===id);if(!file)return;
 const format=documentFormat(file.name),source={preview:['lectio-own-documents',{action:'preview',id}],open:['lectio-own-documents',{action:'open',id}]};
 if(format==='Word'||format==='PDF')return showDocumentPreview('','',file.name,{...source,format});
 if(format==='Excel')return showSpreadsheetPreview(file.name,source);
 if(format==='PowerPoint'){
  let request=null;const load=()=>request||=api(source.preview[0],source.preview[1],300000).catch(error=>{request=null;throw error});
  await showPresentation('',id,load,source.open);const title=document.querySelector('#presentationTitle');if(title)title.textContent=file.name;return;
 }
 button.disabled=true;
 try{await api(...source.open,120000)}catch(error){toast(error.message)}finally{button.disabled=false}
}
function applyDocumentsFind(root){
 const words=documentsFind.toLocaleLowerCase('da').split(/\s+/).filter(Boolean);
 root.querySelectorAll('[data-documents-row]').forEach(item=>{item.hidden=!words.every(word=>item.dataset.documentsRow.includes(word))});
}
// Opens an entry: all its folders are fetched together and shown as one list. With no key, Lectio's folder list is fetched first.
async function documentsOpen(key,{refresh=false}={}){
 const state=featureState('documents'),sequence=++state.sequence;
 state.requestFeature='documents';state.busy=true;state.error='';state.pending=null;
 if(key&&key!==documentsChosen)state.data=null;
 if(key)documentsChosen=key;
 paintFeature('documents');
 const load=url=>api('lectio-feature-load',{feature:'documents',...(url?{url}:{}),refresh},60000);
 try{
  if(!documentsKept.length){
   const root=await load('');if(sequence!==state.sequence)return;
   documentsKept=documentsEntries(root);
   ownDocumentsLoad({quiet:true});
   // The first visit opens on what the teachers handed out last.
   if(!documentsChosen)documentsChosen=(documentsKept.find(entry=>/^nyeste dokumenter$/i.test(entry.name))||documentsKept[0]||{}).key||'';
  }
  const entry=documentsKept.find(entry=>entry.key===documentsChosen);
  if(!entry)throw Error('Lectio viste ingen dokumentmapper.');
  const answers=await Promise.all(entry.urls.map(url=>load(url).then(page=>({page}),error=>({error}))));
  if(sequence!==state.sequence)return;
  const pages=answers.filter(answer=>answer.page&&Array.isArray(answer.page.sections)).map(answer=>answer.page),failed=answers.find(answer=>answer.error);
  if(!pages.length)throw failed?.error||Error('Mappen kunne ikke læses. Prøv igen.');
  state.data=documentsMerged(entry,pages);state.url=entry.key;state.loadedAt=Date.now();state.error=failed?failed.error.message:pages.map(page=>page.error).find(Boolean)||'';
 }catch(error){if(sequence===state.sequence)state.error=error.message}
 finally{if(sequence===state.sequence){state.busy=false;paintFeature('documents')}}
 if(sequence!==state.sequence||!state.data)return;
 // Files listed by a free title: ask once what they are served as, so they get their program's logo too.
 // The file has to be fetched to learn its name, so only files of at most 8 MB are asked about.
 const small=size=>{const match=String(size||'').match(/([\d.,]+)\s*(KB|MB|GB)/i);return !match||/^kb$/i.test(match[2])||/^mb$/i.test(match[2])&&parseFloat(match[1].replace(/\./g,'').replace(',','.'))<=8};
 const unnamed=documentsFiles(state.data).filter(file=>documentFormat(file.name)==='Fil'&&!documentsNames.has(file.url)&&small(file.size)).map(file=>file.url).slice(0,120);
 if(!unnamed.length)return;
 try{
  const result=await api('lectio-feature-file-names',{feature:'documents',urls:unnamed},120000);
  for(const url of unnamed)documentsNames.set(url,String(result.names?.[url]||''));
  if(sequence===state.sequence)paintFeature('documents');
 }catch{}
}
function lectioDocumentsPage(){
 const content=$('#content');
 if(content.querySelector('[data-documents-page]')){paintFeature('documents');return}
 content.innerHTML='<section class="integrated-workspace docs-workspace" data-lectio-feature="documents" data-documents-page="1"></section>';
 const state=featureState('documents');
 if(documentsSide==='own'){paintFeature('documents');ownDocumentsOpen()}
 else if(state.busy||documentsChosen&&state.url===documentsChosen&&state.data&&Date.now()-state.loadedAt<60000)paintFeature('documents');
 else documentsOpen(documentsChosen);
}
function rememberFeatureValues(root,state){
 if(!root||!state.data)return;
 const values={...state.draft};
 for(const field of state.data.fields||[]){
  const controls=[...root.querySelectorAll('[data-feature-field]')].filter(input=>input.dataset.featureField===String(field.id));
  if(!controls.length||field.readonly||field.type==='file')continue;
  const input=controls[0];
  if(field.type==='checkbox')values[field.id]=input.checked;
  else if(field.type==='radio')values[field.id]=controls.find(input=>input.checked)?.value??'';
  else if(input.multiple)values[field.id]=[...input.selectedOptions].map(option=>option.value);
  else values[field.id]=input.value;
 }
 state.draft=values;
}
function featureLinks(data){
 const links=[];
 for(const section of data?.sections||[]){links.push(...(section.links||[]));for(const table of section.tables||[])for(const row of table.rows||[])for(const cell of row.cells||[])links.push(...(cell.links||[]))}
 return links;
}
function integratedCoreDestination(link){
 let url;try{url=new URL(link.url)}catch{return null}
 if(url.protocol!=='https:'||!['www.lectio.dk','lectio.dk'].includes(url.hostname)||!/^\/lectio\/\d+\//.test(url.pathname))return null;
 const path=url.pathname.toLocaleLowerCase('en'),params=new Map([...url.searchParams].map(([key,value])=>[key.toLowerCase(),value]));
 const exercise=params.get('exerciseid'),activity=params.get('absid');
 if(path.endsWith('/elevaflevering.aspx')&&/^[1-9]\d*$/.test(exercise||''))return {kind:'assignment',id:exercise};
 if(path.endsWith('/aktivitet/aktivitetforside2.aspx')&&/^[1-9]\d*$/.test(activity||''))return {kind:'module',url:url.href,title:link.label||link.title||'Modul'};
 // A link to another person's/class's timetable must keep its own source scope.
 if([...params.keys()].some(key=>['elevid','laererid','holdid','holdeid','holdelementid','lokaleid','gruppeid','resourceid','studentid','teacherid'].includes(key)))return null;
 if(path.endsWith('/forside.aspx'))return {kind:'home'};
 if(/\/(?:skemany|skema)\.aspx$/.test(path)||path.endsWith('/skema/skema1dag.aspx'))return {kind:'page',page:'overview',date:integratedScheduleDate(params)};
 if(path.endsWith('/material_lektieoversigt.aspx'))return {kind:'page',page:'homework'};
 if(path.endsWith('/opgaverelev.aspx'))return {kind:'page',page:'assignments'};
 if(path.endsWith('/beskeder2.aspx'))return {kind:'page',page:'messages'};
 if(/\/subnav\/fravaerelev(?:_fravaersaarsager)?\.aspx$/.test(path))return {kind:'page',page:'absence'};
 if(path.endsWith('/grades/grade_report.aspx'))return {kind:'page',page:'grades'};
 return null;
}
function integratedScheduleDate(params){
 const raw=params.get('date')||'',iso=raw.match(/^(\d{4})-(\d{2})-(\d{2})$/),danish=raw.match(/^(\d{2})(\d{2})(\d{4})$/);
 const parts=iso?[+iso[1],+iso[2],+iso[3]]:danish?[+danish[3],+danish[2],+danish[1]]:null;
 if(parts){const date=new Date(parts[0],parts[1]-1,parts[2],12);if(date.getFullYear()===parts[0]&&date.getMonth()===parts[1]-1&&date.getDate()===parts[2])return date}
 const week=(params.get('week')||'').match(/^(\d{1,2})(\d{4})$/);if(!week||+week[1]<1||+week[1]>53)return null;
 const date=new Date(+week[2],0,4,12);date.setDate(date.getDate()-(date.getDay()+6)%7+(+week[1]-1)*7);return date;
}
async function routeIntegratedCoreLink(link){
 const destination=integratedCoreDestination(link);if(!destination)return false;
 if(destination.kind==='assignment'){
  let known=(assignmentData?.items||[]).some(item=>String(item.id)===destination.id);
  if(!known){
   const result=await api('lectio-assignments',{current:false,this_term:false},60000);
   known=(result.items||[]).some(item=>String(item.id)===destination.id);
   if(!known){toast('Opgaven blev ikke fundet i din opgaveliste. Opdatér Opgaver for at kontrollere adgangen.');return true}
   assignmentData=result;
  }
  if($('#detail')?.open)$('#detail').close();
  assignmentDetail=null;navigate('assignments');await openAssignment(destination.id);return true;
 }
 // A lesson opens in its window over the page the link was on (13.12.2026: from Hovedmenu's Ændringer the page behind
 // switched to Overblik, and closing the window left the student there). An open window is taken over, not closed first:
 // its close event comes after the lesson has opened, and emptied it (a grey box for good).
 if(destination.kind==='module'){await openLectioModule({url:destination.url,title:destination.title});return true}
 if($('#detail')?.open)$('#detail').close();
 if(destination.kind==='home'){homePanelOpen=true;navigate('overview');openIntegratedHome();return true}
 if(destination.date)selectedDate=destination.date;
 navigate(destination.page);return true;
}
function paintFeature(feature){
 const root=featureHost(feature);if(!root)return;
 const state=featureState(feature);if(!state.skipCaptureOnce)rememberFeatureValues(root,state);state.skipCaptureOnce=false;
 const html=featureViewHtml(feature);
 if(root.featureMarkup===html)return;
 root.featureMarkup=html;root.innerHTML=html;
 root.querySelector('[data-feature-refresh]')?.addEventListener('click',()=>loadFeature(feature,{refresh:true}));
 root.querySelectorAll('[data-feature-step]').forEach(button=>button.onclick=()=>loadFeature(feature,{url:button.dataset.featureStep}));
 const docsFind=root.querySelector('[data-documents-find]');
 root.querySelectorAll('[data-documents-entry]').forEach(button=>button.onclick=()=>{if(button.dataset.documentsEntry!==documentsChosen)documentsOpen(button.dataset.documentsEntry)});
 root.querySelector('[data-documents-refresh]')?.addEventListener('click',()=>documentsSide==='own'?ownDocumentsLoad():documentsOpen(documentsChosen,{refresh:true}));
 root.querySelectorAll('[data-documents-side]').forEach(button=>button.onclick=()=>{
  if(button.dataset.documentsSide===documentsSide)return;
  documentsSide=button.dataset.documentsSide;documentsFind='';paintFeature('documents');
  if(documentsSide==='own')ownDocumentsOpen();else if(!featureState('documents').data&&!featureState('documents').busy)documentsOpen(documentsChosen);
 });
 root.querySelectorAll('[data-own-subject]').forEach(button=>button.onclick=()=>{documentsOwnChosen=button.dataset.ownSubject;documentsOwnPath='';documentsFind='';paintFeature('documents')});
 root.querySelectorAll('[data-own-folder]').forEach(button=>button.onclick=()=>{documentsOwnPath=button.dataset.ownFolder;documentsFind='';paintFeature('documents')});
 root.querySelector('[data-own-up]')?.addEventListener('click',()=>{documentsOwnPath=documentsOwnPath.split('/').slice(0,-1).join('/');documentsFind='';paintFeature('documents')});
 root.querySelectorAll('[data-own-delete-folder]').forEach(button=>button.onclick=()=>discardOwnFolder(button.dataset.ownDeleteFolder));
 bindOwnDocumentDrops(root);
 root.querySelectorAll('[data-own-delete]').forEach(button=>button.onclick=()=>discardOwnDocument(button.dataset.ownDelete));
 root.querySelectorAll('[data-own-document]').forEach(button=>button.onclick=()=>openOwnDocument(button.dataset.ownDocument,button));
 root.querySelector('[data-own-reveal]')?.addEventListener('click',()=>api('lectio-own-documents',{action:'reveal',subject:documentsOwnChosen,folder:documentsOwnPath},30000).catch(error=>toast(error.message)));
 if(docsFind){docsFind.value=documentsFind;docsFind.oninput=()=>{documentsFind=docsFind.value;applyDocumentsFind(root)};applyDocumentsFind(root)}
 const find=root.querySelector('[data-changes-find]');
 if(find){find.value=changesFind;find.oninput=()=>{changesFind=find.value;applyChangesFind(root)};applyChangesFind(root)}
 root.querySelector('[data-feature-back]')?.addEventListener('click',()=>loadFeature(feature,{url:state.history.at(-1)||'',back:true}));
 root.querySelector('[data-feature-form]')?.addEventListener('submit',event=>event.preventDefault());
 root.querySelector('[data-studentcard-display]')?.addEventListener('click',()=>showIntegratedStudentCard(state.data));
 root.querySelector('[data-login-qr]')?.addEventListener('click',()=>showIntegratedLoginQr(state.data));
 root.querySelectorAll('[data-feature-field]').forEach(input=>{
  input.addEventListener('input',()=>rememberFeatureValues(root,state));
  if(input.type==='file')input.addEventListener('change',async()=>{
   const file=input.files?.[0],id=input.dataset.featureField;if(!file){delete state.files[id];return}
   if(file.size>25000000){input.value='';toast('Vælg en fil på højst 25 MB.');return}
   try{const data=await featureFileData(file);state.files[id]={name:file.name,data};const text=input.closest('label')?.querySelector('small');if(text)text.textContent=file.name}catch(error){toast(error.message)}
  });
 });
 root.querySelectorAll('[data-feature-link]').forEach(button=>button.onclick=async()=>{
  const link=featureLinks(state.data).find(link=>String(link.id||link.url)===button.dataset.featureLink);
  if(!link||button.disabled)return;
  if(link.kind==='file'){await openFeatureFile(feature,link,button);return}
  button.disabled=true;
  try{if(['message-page','material-page'].includes(feature)||!await routeIntegratedCoreLink(link))await loadFeature(feature,{url:link.url,pushHistory:true})}
  catch(error){toast(error.message)}finally{button.disabled=false}
 });
 root.querySelectorAll('[data-feature-action]').forEach(button=>button.onclick=()=>{
  const action=(state.data?.actions||[]).find(action=>String(action.id)===button.dataset.featureAction);
  if(action)runFeatureAction(feature,action);
 });
 if(feature==='mainmenu')studyplanBind(root,state);
}
// back: the page before is taken off the way back when it is shown, not when it is asked for (it may not be fetched).
async function loadFeature(feature,{url,refresh=false,pushHistory=false,back=false,date,time}={}){
 const state=featureState(feature),target=url===undefined?state.url:url;
 if(state.pending&&state.pendingUrl===target)return state.pending;
 if(state.data&&target===state.url&&!refresh&&Date.now()-state.loadedAt<60000){if(back)state.history.pop();paintFeature(feature);return state.data}
 const previousUrl=state.url,sequence=++state.sequence,before=state.data?{data:state.data,draft:state.draft,files:state.files,loadedAt:state.loadedAt}:null;
 rememberFeatureValues(featureHost(feature),state);
 if(target!==state.url){state.data=null;state.draft={};state.files={}}
 state.url=target;state.busy=true;state.error='';paintFeature(feature);
 state.pendingUrl=target;
 const pending=(async()=>{
  try{
   const result=await api('lectio-feature-load',{feature:state.requestFeature,...(target?{url:target}:{}),...(date?{date}:{}),...(time?{time}:{}),refresh},60000);
   if(sequence!==state.sequence)return result;
   if(!result||!Array.isArray(result.sections))throw Error('Oplysningerne kunne ikke læses. Prøv igen.');
   if(pushHistory&&previousUrl!==target&&state.history.at(-1)!==previousUrl)state.history.push(previousUrl);
   if(back)state.history.pop();
   state.data=result;state.requestFeature=result.feature||state.requestFeature;state.url=result.url||target;state.error=result.error||'';state.loadedAt=Date.now();
   return result;
  }catch(error){
   if(sequence!==state.sequence)return;
   // Another page that cannot be fetched (the arrows, a link) leaves the page that was shown in place and says so
   // (13.12.2026: the saved day was replaced by an error, and the arrows were gone).
   if(before&&target!==previousUrl){Object.assign(state,before);state.url=previousUrl;toast('Siden kunne ikke hentes: '+error.message)}
   else state.error=error.message;
  }
  finally{if(sequence===state.sequence){state.busy=false;state.pending=null;paintFeature(feature)}}
 })();
 state.pending=pending;return pending;
}
async function featureFileData(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]||'');reader.onerror=()=>reject(Error('Filen kunne ikke læses.'));reader.readAsDataURL(file)})}
// A file in Dokumenter is shown in the app like the lesson materials: Word and PDF as pages, PowerPoint as slides, Excel as sheets, pictures in the picture viewer, films and sounds in a player.
async function openFeatureFile(feature,link,button){
 if(button.disabled)return;
 const state=featureState(feature),body={feature:state.requestFeature,url:link.url};
 const file=documentsFiles(state.data).find(file=>file.url===link.url);
 const name=String(file?.name||link.label||link.title||'').trim(),ending=[name,documentsNames.get(link.url)||''].map(text=>(text.match(/\.(docx?|pdf|pptx?|xlsx?|png|jpe?g|gif|webp|mp4|m4v|mov|mp3|m4a|wav)(?=\s|$)/i)||[])[1]).find(Boolean)?.toLowerCase()||'';
 const format=ending.startsWith('doc')?'Word':ending==='pdf'?'PDF':ending.startsWith('ppt')?'PowerPoint':ending.startsWith('xls')?'Excel':/^(?:png|jpe?g|gif|webp)$/.test(ending)?'Billede':/^(?:mp4|m4v|mov)$/.test(ending)?'Video':/^(?:mp3|m4a|wav)$/.test(ending)?'Lyd':'';
 if(feature==='documents'&&(format==='Word'||format==='PDF'))return showDocumentPreview('','',name,{preview:['lectio-feature-file-preview',body],open:['lectio-feature-file',body],format});
 if(feature==='documents'&&format==='Excel')return showSpreadsheetPreview(name,{preview:['lectio-feature-file-preview',body],open:['lectio-feature-file',body]});
 if(feature==='documents'&&format==='Billede'){
  button.disabled=true;
  try{
   const result=await api('lectio-feature-file-preview',body,120000),image=new Image();image.alt=name;
   await new Promise((resolve,reject)=>{image.onload=resolve;image.onerror=()=>reject(Error('Billedet kunne ikke vises.'));image.src=result.image});
   showImageViewer(image);
  }catch(error){toast(error.message)}finally{button.disabled=false}
  return;
 }
 if(feature==='documents'&&(format==='Video'||format==='Lyd')){
  button.disabled=true;
  try{
   const result=await api('lectio-feature-file-preview',body,180000),url='/api/feature-media?id='+encodeURIComponent(result.id)+'&token='+encodeURIComponent(token);
   const player=result.media==='audio'?`<audio controls autoplay src="${esc(url)}"></audio>`:`<video controls autoplay playsinline src="${esc(url)}"></video>`;
   showDialog(name,`<div class="exam-media">${player}<button type="button" class="btn" data-media-external>Åbn i eget program</button></div>`);
   const detail=$('#detailBody'),media=detail.querySelector('video,audio');
   detail.querySelector('[data-media-external]').onclick=()=>api('lectio-feature-file',body,120000).catch(error=>toast(error.message));
   // Without this the sound would go on after the window is closed.
   $('#detail')._lectioTransientCleanup=()=>{media.pause();media.removeAttribute('src');media.load()};
  }catch(error){toast(error.message)}finally{button.disabled=false}
  return;
 }
 if(feature==='documents'&&format==='PowerPoint'){
  let request=null;const load=()=>request||=api('lectio-feature-file-preview',body,300000).catch(error=>{request=null;throw error});
  await showPresentation('',link.url,load,['lectio-feature-file',body]);const title=document.querySelector('#presentationTitle');if(title&&name)title.textContent=name;return;
 }
 button.disabled=true;
 try{await api('lectio-feature-file',{feature:featureState(feature).requestFeature,url:link.url},120000);toast('Filen er åbnet i dit program.')}
 catch(error){toast(error.message)}finally{button.disabled=false}
}
async function runFeatureAction(feature,action,{confirmed=false}={}){
 const state=featureState(feature);if(state.busy)return;
 rememberFeatureValues(featureHost(feature),state);
 if(action.kind==='navigate'&&action.url)return loadFeature(feature,{url:action.url,pushHistory:true});
 if((action.mutating||action.confirmation||action.requires_confirmation)&&!confirmed){
  const root=featureHost(feature),review=root?.querySelector('[data-feature-review]');if(!review)return;
  const fields=(state.data.fields||[]).filter(field=>!field.readonly&&!['hidden','password'].includes(field.type));
  const reviewed=JSON.stringify({token:state.data.form_token,action:action.id,values:{...state.draft,...state.files}});
  review.innerHTML=`<section class="integrated-confirm"><h3>Gennemse ændringen</h3><p>${esc(action.confirmation||'Kontrollér oplysningerne, før de gemmes på din Lectio-konto.')}</p><dl>${fields.map(field=>`<div><dt>${esc(field.label||'Oplysning')}</dt><dd>${esc(field.type==='file'?state.files[field.id]?.name||'Ingen fil':field.type==='checkbox'?(state.draft[field.id]?'Ja':'Nej'):state.draft[field.id]??field.value??'')}</dd></div>`).join('')}</dl><div class="actions"><button type="button" class="btn" data-feature-cancel>Annuller</button><button type="button" class="btn primary" data-feature-confirm>${esc(action.label||'Gem på Lectio')}</button></div></section>`;
  review.querySelector('[data-feature-cancel]').onclick=()=>{review.innerHTML=''};
  review.querySelector('[data-feature-confirm]').onclick=()=>{
   rememberFeatureValues(root,state);
   if(JSON.stringify({token:state.data.form_token,action:action.id,values:{...state.draft,...state.files}})!==reviewed){toast('Oplysningerne er ændret. Gennemse dem igen.');return runFeatureAction(feature,action)}
   review.innerHTML='';return runFeatureAction(feature,action,{confirmed:true});
  };return;
 }
 const sequence=++state.sequence;state.busy=true;state.error='';paintFeature(feature);
 try{
  const values={...state.draft,...state.files};
  const result=await api('lectio-feature-submit',{feature:state.requestFeature,token:state.data.form_token,action:action.id,values,...(confirmed?{confirmed:true}:{})},120000);
  if(sequence!==state.sequence)return;
  if(!result||!Array.isArray(result.sections))throw Error('Lectio kunne ikke bekræfte handlingen. Opdatér visningen før et nyt forsøg.');
  if(result.context_changed==='school-year'){
   for(const [key,other] of lectioFeatureState){if(key===feature)continue;other.sequence++;other.data=null;other.pending=null;other.url='';other.history=[];other.draft={};other.files={};other.loadedAt=0}
   studyplanYears=null;documentsKept=[];documentsChosen='';
   // The year chosen on this page (Oplysninger, or another page's Skoleår) is Lectio's for the whole session: the Hovedmenu,
   // every window, the schedule and a restart follow it, as when it is chosen in the Hovedmenu (setMainMenuYear).
   const before=mainMenuYear?.value;mainMenuYear=readMainMenuYear(result)||mainMenuYear;
   if(mainMenuYear){
    shareSchoolYear();if(mainMenuYear.value!==(before??mainMenuYear.current))moveScheduleToSchoolYear();
    try{if(mainMenuYear.value!==mainMenuYear.current)localStorage.setItem('lectio-year-changed','1');else localStorage.removeItem('lectio-year-changed')}catch{}
   }
   if(typeof renderChrome==='function')renderChrome();
  }
  state.data=result;state.requestFeature=result.feature||state.requestFeature;state.url=result.url||state.url;state.draft={};state.files={};state.error=result.error||'';state.loadedAt=Date.now();state.skipCaptureOnce=true;
  if(action.mutating&&!state.error)toast(result.notice||'Ændringen er gemt på Lectio.');
 }catch(error){if(sequence===state.sequence)state.error=error.message}
 finally{if(sequence===state.sequence){state.busy=false;paintFeature(feature)}}
}
function mountFeature(feature,node){
 node.dataset.lectioFeature=feature;paintFeature(feature);
 const state=featureState(feature);if(!state.pending&&(!state.data||Date.now()-state.loadedAt>60000))loadFeature(feature);
}
const localOverview=typeof overview==='function'?overview:null;
if(localOverview)overview=function(){
 rememberFeatureValues(featureHost('home'),featureState('home'));localOverview();
 checkIntegratedNavigation();
};
function openIntegratedHome(){
 if(typeof openScheduleSchool==='function')openScheduleSchool(true);
}
function openIntegratedAppointment(){
 const key='appointment-dialog',state=featureState(key);state.sequence++;state.requestFeature='appointment';state.url='';state.data=null;state.history=[];state.pending=null;state.draft={};state.files={};
 showDialog('Privat aftale','<section class="integrated-workspace" data-lectio-feature="'+key+'"></section>');
 loadFeature(key,{date:dateKey(selectedDate),time:'08:00',refresh:true});
}
// The number of unread messages on the schedule's message button. Lectio only says that something is new (a dot):
// the messages are then fetched, so the button shows how many, never an empty circle.
let lectioUnreadCounting=null,lectioUnreadCountedAt=0;
function paintIntegratedNavigationDot(){
 const button=$('#scheduleMessages');if(!button)return;
 const unread=(typeof messageData==='undefined'?null:messageData)?.threads?.filter(thread=>thread.unread).length||0;
 let badge=button.querySelector('.schedule-unread');
 if(!unread){
  badge?.remove();button.setAttribute('aria-label','Beskeder');
  if(lectioNotificationDot)countIntegratedUnread();
  return;
 }
 if(!badge){button.insertAdjacentHTML('beforeend','<span class="schedule-unread"></span>');badge=button.querySelector('.schedule-unread')}
 badge.textContent=unread;button.setAttribute('aria-label','Beskeder, '+unread+(unread===1?' ulæst':' ulæste'));
}
function countIntegratedUnread(){
 if(lectioUnreadCounting||Date.now()-lectioUnreadCountedAt<60000||typeof messageData==='undefined'||typeof serviceRequestBody!=='function')return;
 lectioUnreadCountedAt=Date.now();
 const body=serviceRequestBody('messages'),signature=JSON.stringify(body);
 lectioUnreadCounting=(async()=>{
  try{const result=await api('lectio-messages',body,30000);if(result?.threads&&signature===JSON.stringify(serviceRequestBody('messages'))){messageData=result;if((result.threads||[]).some(thread=>thread.unread))paintIntegratedNavigationDot()}}
  catch{}
  finally{lectioUnreadCounting=null}
 })();
}
async function checkIntegratedNavigation(){
 if(typeof page==='undefined'||page!=='overview'||document.hidden||(window.lectioNativeVisible??window.lectioNativeActive)===false)return;
 if(lectioNavigationPending)return lectioNavigationPending;
 if(Date.now()-lectioNavigationCheckedAt<60000){paintIntegratedNavigationDot();return}
 lectioNavigationCheckedAt=Date.now();
 const request=(async()=>{try{const result=await api('lectio-navigation',{refresh:true},20000);lectioNotificationDot=(result.items||[]).some(item=>item.notification_dot);paintIntegratedNavigationDot()}catch{}})();
 lectioNavigationPending=request;try{await request}finally{lectioNavigationPending=null}
}
if(typeof window!=='undefined'&&!(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED)){
 window.addEventListener('focus',checkIntegratedNavigation);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)checkIntegratedNavigation()});
 setInterval(checkIntegratedNavigation,60000);
}
favoriteBooks=function(){
 const tabs=featureTabs([['own','Eget materiale'],['loans','Bogudlån']],materialWorkspace,'data-material-workspace','Bøger og materialer');
 if(materialWorkspace==='own')ownMaterials(tabs);
 else{
  const existing=$('[data-lectio-feature="'+materialWorkspace+'"]');
  if(!existing){$('#content').innerHTML=tabs+`<section class="integrated-workspace" data-lectio-feature="${materialWorkspace}"></section>`;mountFeature(materialWorkspace,$('[data-lectio-feature="'+materialWorkspace+'"]'))}
  else paintFeature(materialWorkspace);
 }
 $('#content').querySelectorAll('[data-material-workspace]').forEach(button=>button.onclick=()=>{materialWorkspace=button.dataset.materialWorkspace;favoriteBooks()});
};
const localProfile=profile;
profile=function(){
 localProfile();
 $('#content').insertAdjacentHTML('beforeend',`<section class="integrated-account"><header><h2>Din Lectio-konto</h2><p>Dine oplysninger og registreringer fra skolen.</p></header>${featureTabs([['profile','Oplysninger'],['studentcard','Studiekort'],['questionnaires','Spørgeskemaer'],['sps','SPS']],accountWorkspace,'data-account-workspace','Din Lectio-konto')}<div class="integrated-workspace" id="integratedAccount"></div></section>`);
 bindAccountWorkspace();
};
function bindAccountWorkspace(){
 const target=$('#integratedAccount');delete target.featureMarkup;target.innerHTML='';target.dataset.lectioFeature=accountWorkspace;mountFeature(accountWorkspace,target);
 $('#content').querySelectorAll('[data-account-workspace]').forEach(button=>button.onclick=()=>{
  accountWorkspace=button.dataset.accountWorkspace;
  button.closest('[role="tablist"]').querySelectorAll('button').forEach(tab=>{tab.classList.toggle('active',tab===button);tab.setAttribute('aria-selected',String(tab===button))});
  bindAccountWorkspace();
 });
}
const localMessages=messages;
messages=function(){
 localMessages();const contact='<button type="button" class="btn" id="integratedDirectory">'+ico('person')+'Kontaktbog</button>',head=$('#content .message-head-actions');if(head)head.insertAdjacentHTML('afterbegin',contact);else $('#content').insertAdjacentHTML('afterbegin','<div class="integrated-contact-action">'+contact+'</div>');
 $('#integratedDirectory').onclick=()=>{showDialog('Kontaktbog','<div class="integrated-workspace" data-lectio-feature="directory"></div>');mountFeature('directory',$('[data-lectio-feature="directory"]'))};
};
function openIntegratedActivity(activity){
 const key='activity-dialog',state=featureState(key);state.requestFeature='activity';state.history=[];
 showDialog(activity.title||'Aktivitet','<div class="integrated-workspace" data-lectio-feature="'+key+'"></div>');
 loadFeature(key,{url:activity.url,refresh:true});
}
function showIntegratedMessagePage(data,back){
 const key='message-page',state=featureState(key);state.sequence++;state.requestFeature=data.feature||'directory';
 state.data=data;state.url=data.url||'';state.loadedAt=Date.now();state.error=data.error||'';state.busy=false;state.pending=null;state.draft={};state.files={};state.history=[];
 showDialog(data.title||'Oplysninger','<button type="button" class="btn" id="messagePageBack">← Tilbage til beskeden</button><div class="integrated-workspace" data-lectio-feature="'+key+'"></div>');
 $('#messagePageBack').onclick=back;paintFeature(key);
}
function showIntegratedMaterialPage(data,view){
 const key='material-page',state=featureState(key);state.sequence++;state.requestFeature=data.feature||'activity';
 state.data=data;state.url=data.url||'';state.loadedAt=Date.now();state.error=data.error||'';state.busy=false;state.pending=null;state.draft={};state.files={};state.history=[];
 const dialogScroll=$('#detail')?.scrollTop||0,bodyScroll=$('#detailBody')?.scrollTop||0;
 let detail=view?.module;if(view?.signature){try{detail=JSON.parse(view.signature)}catch{}}
 showDialog(data.title||'Materiale','<button type="button" class="btn" id="materialPageBack">← Tilbage til modulet</button><div class="integrated-workspace" data-lectio-feature="'+key+'"></div>');
 $('#materialPageBack').onclick=()=>{
  state.sequence++;state.pending=null;
  if(!view){$('#detail').close();return}
  view.signature='';openModuleView=view;paintOpenModule(view,detail);
  $('#detail').scrollTop=dialogScroll;$('#detailBody').scrollTop=bodyScroll;
 };
 paintFeature(key);
}
function showIntegratedScheduleLinks(activity){
 const links=(activity.links||[]).filter(link=>link.url).map((link,index)=>({id:'activity-link-'+index,label:link.title||'Vis oplysninger',url:link.url,kind:link.kind||'page'}));
 if(!links.length){toast('Der er ingen sider knyttet til denne aktivitet.');return}
 const view=typeof openModuleView==='undefined'?null:openModuleView;
 showIntegratedMaterialPage({feature:'activity',url:activity.url||'',title:activity.title||'Aktivitet',sections:[{text:activity.time_text||activity.time||'',links}],fields:[],actions:[]},view);
 const refresh=featureHost('material-page')?.querySelector('[data-feature-refresh]');if(refresh)refresh.remove();
}
function showIntegratedStudentCard(data){
 const images=(data.sections||[]).flatMap(section=>section.images||[]).filter(image=>featureImage(image.src||image.url));
 if(!images.length){toast('Studiekortets billeder er ikke hentet. Tryk Opdatér.');return}
 showDialog('Studiekort',`<section class="studentcard-stage"><div class="studentcard-display-tabs" role="group" aria-label="Studiekortvisning">${images.map((image,index)=>`<button type="button" class="btn" data-studentcard-image="${index}" aria-pressed="${index===0}">${/qr/i.test(image.alt||'')?'QR-kode':'Foto'}</button>`).join('')}</div><img id="studentcardDisplay" alt=""><button type="button" class="btn" id="studentcardDisplayBack">Tilbage</button></section>`);
 $('#detail').classList.add('studentcard-display-dialog');
 const show=index=>{const image=images[index],target=$('#studentcardDisplay');target.src=featureImage(image.src||image.url);target.alt=image.alt||'Studiekort';$('#detailBody').querySelectorAll('[data-studentcard-image]').forEach(button=>button.setAttribute('aria-pressed',String(Number(button.dataset.studentcardImage)===index)))};
 $('#detailBody').querySelectorAll('[data-studentcard-image]').forEach(button=>button.onclick=()=>show(Number(button.dataset.studentcardImage)));
 $('#studentcardDisplayBack').onclick=()=>$('#detail').close();show(0);
}
function showIntegratedLoginQr(data){
 if(!data.login_qr_available||!data.form_token)return;
 const token=data.form_token;
 showDialog('Personlig login-QR',`<section class="integrated-confirm"><p>${esc(data.login_qr_confirmation||'QR-koden indeholder dine personlige loginoplysninger. Vis den kun, når du vil logge ind på en anden enhed.')}</p><div class="actions"><button type="button" class="btn" id="loginQrCancel">Annuller</button><button type="button" class="btn primary" id="loginQrConfirm">Vis personlig login-QR</button></div><p id="loginQrError" class="notice" hidden></p><div id="loginQrImage"></div></section>`);
 const generation=typeof dialogSequence==='undefined'?0:dialogSequence;
 const active=()=>$('#detail')?.open&&(typeof dialogSequence==='undefined'||dialogSequence===generation);
 $('#loginQrCancel').onclick=()=>$('#detail').close();
 $('#loginQrConfirm').onclick=async()=>{
  const button=$('#loginQrConfirm');button.disabled=true;
  try{
   let result=await api('lectio-feature-login-qr',{token,confirmed:true},60000);if(!active()){result=null;return}
   const source=featureImage(result.image?.src);if(!source)throw Error('Lectio leverede ikke en læsbar QR-kode.');
   $('#loginQrImage').innerHTML='<img alt="Personlig login-QR">';const image=$('#loginQrImage img');image.src=source;result=null;
   $('#detail')._lectioTransientCleanup=()=>{image.removeAttribute('src');image.remove()};
   button.hidden=true;$('#loginQrCancel').textContent='Luk QR-koden';
  }catch(error){if(!active())return;$('#loginQrError').hidden=false;$('#loginQrError').textContent=error.message+' Luk dialogen og åbn funktionen igen for at prøve på ny.'}
  finally{for(const [key,state] of lectioFeatureState)if(state.data===data){state.loadedAt=0;loadFeature(key,{refresh:true});break}}
 };
}
async function checkLectioConnection(){
 try{const result=await api('lectio-login-check',{date:dateKey(selectedDate)},60000);await refresh(true);toast(`Forbindelsen virker. ${result.activities} aktiviteter er hentet.`)}catch(error){toast(error.message)}
}

// Highlighting in book pages and document content: select text, pick a colour; click a highlight to
// change or remove it. Highlights are kept per page on this Mac and drawn again when the page opens.
const HIGHLIGHT_COLORS=[['yellow','Gul'],['green','Grøn'],['blue','Blå'],['pink','Lyserød']];
const HIGHLIGHT_READERS='.module-theory-scroll,.module-excerpt-reader';
function highlightKey(reader){
 const source=reader.closest('[data-reading-url]')?.dataset.readingUrl||reader.closest('[data-content-url]')?.dataset.contentUrl||reader.closest('[data-reading-key]')?.dataset.readingKey||reader.getAttribute('aria-label')||'';
 return source?'lectio-highlights:'+source:'';
}
function highlightLoad(key){try{return JSON.parse(localStorage.getItem(key)||'[]')}catch{return []}}
function highlightSave(key,items){try{items.length?localStorage.setItem(key,JSON.stringify(items.slice(-500))):localStorage.removeItem(key)}catch{}}
function highlightTextNodes(reader){
 const nodes=[],walker=document.createTreeWalker(reader,NodeFilter.SHOW_TEXT,{acceptNode:node=>node.parentElement?.closest('script,style,button,.ibog-toc,.highlight-bar')?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
 let offset=0;while(walker.nextNode()){const node=walker.currentNode;nodes.push({node,start:offset,end:offset+node.data.length});offset+=node.data.length}
 return {nodes,text:nodes.map(entry=>entry.node.data).join('')};
}
function highlightOffset(nodes,container,offset){
 if(container.nodeType===3){const entry=nodes.find(item=>item.node===container);if(entry)return entry.start+Math.min(offset,entry.node.data.length)}
 const child=container.childNodes?.[offset];
 for(const entry of nodes){
  const after=child?(child===entry.node||child.contains?.(entry.node)||child.compareDocumentPosition(entry.node)&Node.DOCUMENT_POSITION_FOLLOWING):(!container.contains(entry.node)&&container.compareDocumentPosition(entry.node)&Node.DOCUMENT_POSITION_FOLLOWING);
  if(after)return entry.start;
 }
 return nodes.length?nodes.at(-1).end:0;
}
// Wraps the characters start..end of the reader's text in <mark> elements sharing one id.
function highlightWrap(reader,start,end,color,id){
 const {nodes}=highlightTextNodes(reader);
 for(const entry of nodes){
  if(entry.end<=start||entry.start>=end)continue;
  let node=entry.node;const from=Math.max(0,start-entry.start),to=Math.min(node.data.length,end-entry.start);
  if(!node.data.slice(from,to).trim())continue;
  if(to<node.data.length)node.splitText(to);
  if(from>0)node=node.splitText(from);
  const mark=document.createElement('mark');mark.className='hl hl-'+color;mark.dataset.highlight=id;
  node.parentNode.insertBefore(mark,node);mark.appendChild(node);
 }
}
function highlightApply(reader){
 if(!reader)return;
 const key=highlightKey(reader);if(!key)return;
 // Only highlights that are not on the page already are placed.
 const items=highlightLoad(key).filter(item=>!reader.querySelector(`mark[data-highlight="${CSS.escape(item.id)}"]`));
 if(items.length){
  const {text}=highlightTextNodes(reader);
  for(const item of items){
   if(reader.querySelector(`mark[data-highlight="${CSS.escape(item.id)}"]`))continue;
   let index=-1,from=0;
   // The words before the quote decide which occurrence it was.
   while((from=text.indexOf(item.quote,from))>=0){if(!item.prefix||text.slice(Math.max(0,from-item.prefix.length),from)===item.prefix){index=from;break}if(index<0)index=from;from++}
   if(index>=0)highlightWrap(reader,index,index+item.quote.length,item.color,item.id);
  }
 }
}
function highlightBar(){
 let bar=document.querySelector('.highlight-bar');
 if(!bar){
  document.body.insertAdjacentHTML('beforeend',`<div class="highlight-bar" role="toolbar" aria-label="Highlight" hidden>${HIGHLIGHT_COLORS.map(([id,label])=>`<button type="button" class="hl-swatch hl-${id}" data-hl-color="${id}" aria-label="${label}" title="${label}"></button>`).join('')}<button type="button" class="hl-remove" data-hl-remove aria-label="Fjern highlight" title="Fjern highlight"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>`);
  bar=document.querySelector('.highlight-bar');
  bar.addEventListener('pointerdown',event=>event.preventDefault());
  bar.addEventListener('click',event=>{const button=event.target.closest('button');if(button)highlightAction(button)});
 }
 return bar;
}
let highlightTarget=null;
function highlightPlace(bar,rect){
 const width=bar.offsetWidth,left=Math.min(Math.max(8,rect.left+rect.width/2-width/2),window.innerWidth-width-8),top=rect.top-bar.offsetHeight-10;
 // In a window with a blur or transform, fixed is measured from that window: where the bar starts is subtracted.
 bar.style.left=bar.style.top='0px';const origin=bar.getBoundingClientRect();
 bar.style.left=left-origin.left+'px';bar.style.top=(top<8?rect.bottom+10:top)-origin.top+'px';
}
function highlightShow(rect,target){
 const bar=highlightBar();highlightTarget=target;
 // An open module window is in the top layer: a bar left in the page behind it could be neither seen nor pressed.
 const host=target.reader?.closest?.('dialog[open]')||document.body;if(bar.parentNode!==host)host.appendChild(bar);
 bar.querySelector('[data-hl-remove]').hidden=!target.id;
 bar.querySelectorAll('[data-hl-color]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.hlColor===target.color)));
 bar.hidden=false;highlightPlace(bar,rect);
}
function highlightHide(){const bar=document.querySelector('.highlight-bar');if(bar)bar.hidden=true;highlightTarget=null}
function highlightAction(button){
 const target=highlightTarget;if(!target)return;
 const reader=target.reader,key=highlightKey(reader);if(!key){highlightHide();return}
 let items=highlightLoad(key);
 if(button.dataset.hlRemove!==undefined||target.id&&button.dataset.hlColor===target.color){
  reader.querySelectorAll(`mark[data-highlight="${CSS.escape(target.id)}"]`).forEach(mark=>mark.replaceWith(...mark.childNodes));reader.normalize();
  items=items.filter(item=>item.id!==target.id);
 }else if(target.id){
  reader.querySelectorAll(`mark[data-highlight="${CSS.escape(target.id)}"]`).forEach(mark=>mark.className='hl hl-'+button.dataset.hlColor);
  items=items.map(item=>item.id===target.id?{...item,color:button.dataset.hlColor}:item);
 }else{
  const id='h'+Date.now().toString(36)+Math.random().toString(36).slice(2,6);
  highlightWrap(reader,target.start,target.end,button.dataset.hlColor,id);
  items.push({id,color:button.dataset.hlColor,quote:target.quote,prefix:target.prefix});
  window.getSelection()?.removeAllRanges();
 }
 highlightSave(key,items);highlightHide();
}
if(typeof MutationObserver==='function'&&typeof document!=='undefined'&&document.body&&typeof window!=='undefined'&&window.getSelection){
document.addEventListener('mouseup',event=>{
 if(event.target.closest?.('.highlight-bar'))return;
 setTimeout(()=>{
  const selection=window.getSelection();
  const mark=event.target.closest?.('mark.hl');
  if(mark&&(!selection||selection.isCollapsed)){const reader=mark.closest(HIGHLIGHT_READERS);if(reader){highlightShow(mark.getBoundingClientRect(),{reader,anchor:mark,id:mark.dataset.highlight,color:[...mark.classList].find(name=>name.startsWith('hl-'))?.slice(3)});return}}
  if(!selection||selection.isCollapsed||!selection.rangeCount){highlightHide();return}
  const range=selection.getRangeAt(0),reader=range.commonAncestorContainer.nodeType===1?range.commonAncestorContainer.closest(HIGHLIGHT_READERS):range.commonAncestorContainer.parentElement?.closest(HIGHLIGHT_READERS);
  if(!reader||!reader.contains(range.endContainer)){highlightHide();return}
  // Positions are counted in exactly the text the marks are placed in.
  const {nodes,text}=highlightTextNodes(reader),start=highlightOffset(nodes,range.startContainer,range.startOffset),end=highlightOffset(nodes,range.endContainer,range.endOffset);
  const quote=text.slice(start,end);
  if(!quote.trim()||quote.length>4000){highlightHide();return}
  const at=start;
  highlightShow(range.getBoundingClientRect(),{reader,anchor:range.cloneRange(),start:at,end:at+quote.length,quote,prefix:text.slice(Math.max(0,at-30),at)});
 },0);
});
document.addEventListener('keydown',event=>{if(event.key==='Escape')highlightHide()});
// The bar follows its text while scrolling and only closes when the text leaves the screen.
let highlightScrollFrame=0;
document.addEventListener('scroll',()=>{
 if(!highlightTarget?.anchor||highlightScrollFrame)return;
 highlightScrollFrame=requestAnimationFrame(()=>{
  highlightScrollFrame=0;
  const anchor=highlightTarget?.anchor;if(!anchor)return;
  const bar=document.querySelector('.highlight-bar');if(!bar||bar.hidden)return;
  const rect=anchor.getBoundingClientRect();
  if(rect.bottom<0||rect.top>window.innerHeight){highlightHide();return}
  highlightPlace(bar,rect);
 });
},{capture:true,passive:true});
// Readers get their highlights back whenever their content is drawn.
let highlightTimer=0;
new MutationObserver(mutations=>{
 if(mutations.every(mutation=>[...mutation.addedNodes,...mutation.removedNodes].every(node=>node.nodeName==='MARK'||node.nodeType===3&&node.parentNode?.nodeName==='MARK')))return;
 // Only changes in or around a reader can need its highlights; chat and status repaints cannot.
 const reader=node=>node.nodeType===1&&(node.matches?.(HIGHLIGHT_READERS)||node.querySelector?.(HIGHLIGHT_READERS));
 if(!mutations.some(mutation=>mutation.target.closest?.(HIGHLIGHT_READERS)||[...mutation.addedNodes].some(reader)))return;
 clearTimeout(highlightTimer);highlightTimer=setTimeout(()=>document.querySelectorAll(HIGHLIGHT_READERS).forEach(reader=>{if(reader.isConnected)highlightApply(reader)}),120);
}).observe(document.body,{childList:true,subtree:true});
}

// Every dropdown in the app opens the app's own menu instead of the macOS list. The <select> stays
// where it is and keeps its look; choosing sets its value and fires "change", so all logic is unchanged.
function selectMenuTitle(select){
 const label=select.getAttribute('aria-label')||select.labels?.[0]?.childNodes?.[0]?.textContent||select.closest('label')?.childNodes?.[0]?.textContent||'';
 return String(label).replace(/\s+/g,' ').trim().slice(0,40);
}
function selectMenuClose(focus=false){
 const menu=document.querySelector('.select-menu');if(!menu)return;
 const select=menu._select;menu.remove();select?.removeAttribute('data-menu-open');
 if(focus)select?.focus({preventScroll:true});
}
function selectMenuOpen(select){
 selectMenuClose();
 const title=selectMenuTitle(select);
 const option=item=>`<button type="button" role="option" class="picker-option" data-index="${item.index}" aria-selected="${item.selected}" ${item.disabled?'disabled':''}><span class="picker-option-text"><strong>${esc(item.textContent.trim())}</strong></span><svg class="picker-check" viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 5 5 9-10"/></svg></button>`;
 let body='';
 for(const child of select.children){
  if(child.tagName==='OPTGROUP')body+=`<p class="picker-group">${esc(child.label)}</p>`+[...child.children].filter(item=>!item.hidden).map(option).join('');
  else if(child.tagName==='OPTION'&&!child.hidden)body+=option(child);
 }
 // Inside an open dialog the menu must live in that dialog, or it is unclickable behind it.
 const host=select.closest('dialog[open]')||document.body;
 host.insertAdjacentHTML('beforeend',`<div class="picker-menu select-menu" role="listbox" aria-label="${esc(title||'Vælg')}">${title?`<p class="picker-title">${esc(title)}</p>`:''}${body}</div>`);
 const menu=document.querySelector('.select-menu');menu._select=select;select.setAttribute('data-menu-open','');
 // In a window with a blur or transform (Glas gives #detail one), fixed is measured from that window, not the screen:
 // an empty fixed box that fills what fixed is measured from gives its frame (the screen elsewhere), which is taken off.
 const probe=document.createElement('i');probe.style.cssText='position:fixed;left:0;top:0;right:0;bottom:0;visibility:hidden;pointer-events:none';host.appendChild(probe);
 const frame=probe.getBoundingClientRect();probe.remove();
 // Placed below the field, or above when there is no room; never wider than the screen.
 const rect=select.getBoundingClientRect(),width=Math.min(Math.max(rect.width,220),340,window.innerWidth-16);
 menu.style.width=width+'px';menu.style.left=Math.max(8,Math.min(rect.left,window.innerWidth-width-8))-frame.left+'px';
 const below=window.innerHeight-rect.bottom-12,above=rect.top-12,up=below<240&&above>below;
 menu.style.maxHeight=Math.max(160,Math.min(420,up?above:below))+'px';
 if(up){menu.style.bottom=(frame.bottom-rect.top+6)+'px';menu.classList.add('picker-up')}else menu.style.top=(rect.bottom+6-frame.top)+'px';
 const items=[...menu.querySelectorAll('.picker-option:not(:disabled)')];
 const current=items.find(item=>item.getAttribute('aria-selected')==='true')||items[0];
 current?.focus({preventScroll:true});current?.scrollIntoView({block:'nearest'});
 menu.addEventListener('pointerdown',event=>event.preventDefault());
 menu.onclick=event=>{
  const item=event.target.closest('.picker-option');if(!item||item.disabled)return;
  const index=Number(item.dataset.index);
  if(select.selectedIndex!==index){select.selectedIndex=index;select.dispatchEvent(new Event('input',{bubbles:true}));select.dispatchEvent(new Event('change',{bubbles:true}))}
  selectMenuClose(true);
 };
 menu.onkeydown=event=>{
  const index=items.indexOf(document.activeElement);
  if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();items[(index+(event.key==='ArrowDown'?1:-1)+items.length)%items.length]?.focus()}
  else if(event.key==='Home'||event.key==='End'){event.preventDefault();(event.key==='Home'?items[0]:items.at(-1))?.focus()}
  else if(event.key==='Escape'||event.key==='Tab'){event.preventDefault();selectMenuClose(true)}
  else if(event.key.length===1){const next=items.find((item,i)=>i>index&&item.textContent.trim().toLocaleLowerCase('da').startsWith(event.key.toLocaleLowerCase('da')))||items.find(item=>item.textContent.trim().toLocaleLowerCase('da').startsWith(event.key.toLocaleLowerCase('da')));next?.focus()}
 };
}
function selectMenuEligible(select){
 return select instanceof HTMLSelectElement&&!select.multiple&&!(select.size>1)&&!select.disabled&&!select.closest('.picker')&&select.options.length>0;
}
if(typeof document!=='undefined'&&document.body&&typeof HTMLSelectElement==='function'){
 document.addEventListener('mousedown',event=>{
  const select=event.target.closest?.('select');
  if(!select||!selectMenuEligible(select)||event.button!==0)return;
  event.preventDefault();select.focus({preventScroll:true});
  select.hasAttribute('data-menu-open')?selectMenuClose():selectMenuOpen(select);
 },true);
 document.addEventListener('keydown',event=>{
  const select=event.target;
  if(!(select instanceof HTMLSelectElement)||!selectMenuEligible(select)||document.querySelector('.select-menu'))return;
  if([' ','Enter','ArrowDown','ArrowUp'].includes(event.key)&&!event.metaKey&&!event.ctrlKey){event.preventDefault();selectMenuOpen(select)}
 },true);
 document.addEventListener('pointerdown',event=>{if(!event.target.closest?.('.select-menu,select'))selectMenuClose()},true);
 window.addEventListener('resize',()=>selectMenuClose());
 document.addEventListener('scroll',event=>{if(!event.target?.closest?.('.select-menu'))selectMenuClose()},true);
}

// Lectio's Hovedmenu inside the app: its own entries (read from the school's menu page, so they are always
// the school's), one row of tabs with sub-tabs where a group has more, each shown in the same tidy workspace as Dokumenter and Bogudlån.
let mainMenuItems=null,mainMenuSelected='',mainMenuLoading=null;
// var, not let: the sidebar (in app.js, drawn before this file runs) reads it as soon as the app starts.
var mainMenuYear=null;
// Lectio's own school-year switch (2026/27, 2025/26 …) from the menu page; it applies to the whole Lectio session.
function readMainMenuYear(result){
 const field=(result.fields||[]).find(f=>f.type==='select'&&/skoleår/i.test(String(f.label||'')));
 const action=(result.actions||[]).find(a=>/skoleår/i.test(String(a.label||'')));
 if(!field||!action||!(field.options||[]).length)return null;
 return {field:field.id,action:action.id,token:result.form_token,value:String(field.value),options:field.options.map(o=>({value:String(o.value),label:o.label})),current:mainMenuYear?.current||String(field.options[0].value)};
}
// The menu page's form token is single-use and expires after 15 minutes, so the switch always asks for a fresh one.
async function freshMainMenuYear(){
 const fresh=readMainMenuYear(await api('lectio-feature-load',{feature:'mainmenu'},60000));
 if(!fresh)throw new Error('Lectios skoleår kunne ikke læses lige nu. Prøv igen om lidt.');
 return fresh;
}
async function setMainMenuYear(value,{quiet=false}={}){
 if(!mainMenuYear||value===mainMenuYear.value)return;
 const before=mainMenuYear.value,form=await freshMainMenuYear();
 mainMenuYear=form;
 if(value!==form.value)mainMenuYear=readMainMenuYear(await api('lectio-feature-submit',{feature:'mainmenu',token:form.token,action:form.action,values:{[form.field]:value}},120000))||{...form,value};
 shareSchoolYear();
 if(mainMenuYear.value!==before)moveScheduleToSchoolYear();
 // Remembered across a restart: a session left on an older year is set back the next time the app opens.
 try{if(mainMenuYear.value!==mainMenuYear.current)localStorage.setItem('lectio-year-changed','1');else localStorage.removeItem('lectio-year-changed')}catch{}
 // Every Lectio view now belongs to the other year: none keeps pages, team folders or study plans from the old one.
 // (The same happens when the year is chosen on another Lectio page: runFeatureAction.)
 for(const [,state] of lectioFeatureState){state.sequence++;state.data=null;state.pending=null;state.history=[];state.draft={};state.files={};state.loadedAt=0}
 studyplanYears=null;documentsKept=[];documentsChosen='';
 if(!quiet&&page==='mainmenu')lectioMainMenu();
}
const MAIN_MENU_GROUPS=[['changes','Ændringer'],['calendar','Kalender'],['schedules','Find skema'],['studyplan','Studieplan'],['descriptions','Undervisning'],['other','Andet']];
function mainMenuGroup(url){
 const path=String(url||'').toLowerCase();
 if(/skemadagsaendringer|skemaugeaendringer/.test(path))return 'changes';
 if(/kalender\.aspx/.test(path))return 'calendar';
 if(/findskema/.test(path))return 'schedules';
 if(/\/studieplan\.aspx/.test(path))return 'studyplan';
 if(/studieplan|uvb_/.test(path))return 'descriptions';
 return 'other';
}
// Lectio's search forms a student has no use for: resources, the duplicate team list and the advanced form.
function mainMenuHidden(url){return /findskemaadv|[?&]type=ressource|[?&]fag=/.test(String(url||'').toLowerCase())}
async function loadMainMenuItems(){
 if(mainMenuItems)return mainMenuItems;
 if(mainMenuLoading)return mainMenuLoading;
 mainMenuLoading=(async()=>{
  const result=await api('lectio-feature-load',{feature:'mainmenu'},60000);
  mainMenuYear=readMainMenuYear(result);shareSchoolYear();
  const links=(result.sections||[]).flatMap(section=>section.links||[]).filter(link=>link.url&&link.kind!=='file'&&!mainMenuHidden(link.url));
  mainMenuItems=links.map(link=>({url:link.url,label:String(link.label||link.title||'').trim(),group:mainMenuGroup(link.url)})).filter(item=>item.label);
  // The student's study plan is not on Lectio's front page; it is in the menu here, read as a study plan.
  const school=String(result.url||mainMenuItems[0]?.url||'').match(/^https:\/\/www\.lectio\.dk\/lectio\/\d+\//);
  for(const item of mainMenuItems)if(item.group==='studyplan')item.feature='studyplan';
  if(school&&!mainMenuItems.some(item=>item.group==='studyplan'))mainMenuItems.push({url:school[0]+'studieplan.aspx?displaytype=ugeteksttabel',label:'Studieplan',group:'studyplan',feature:'studyplan'});
  return mainMenuItems;
 })().finally(()=>{mainMenuLoading=null});
 return mainMenuLoading;
}
// Every window shows the year Lectio is on: the choice is kept on the server and read back with each update.
function shareSchoolYear(){
 if(!mainMenuYear)return;
 api('school-year',{value:mainMenuYear.value,current:mainMenuYear.current,label:mainMenuYearLabel(),current_label:mainMenuYearLabel(mainMenuYear.current)}).catch(()=>{});
}
// The same week and weekday in the chosen school year (2024/25 → uke 45 is 4.–8. november 2024).
function schoolYearDate(date,yearValue){
 const year=Number(yearValue);if(!year)return new Date(date);
 const day=new Date(date);day.setHours(12,0,0,0);
 const thursday=new Date(day);thursday.setDate(day.getDate()+3-(day.getDay()+6)%7);
 const firstThursday=new Date(thursday.getFullYear(),0,4);
 const week=1+Math.round(((thursday-firstThursday)/86400000-3+(firstThursday.getDay()+6)%7)/7);
 const target=week>=31?year:year+1;
 const jan4=new Date(target,0,4,12);const monday=new Date(jan4);monday.setDate(jan4.getDate()-(jan4.getDay()+6)%7+(week-1)*7);
 monday.setDate(monday.getDate()+(day.getDay()+6)%7);return monday;
}
function moveScheduleToSchoolYear(){
 if(typeof selectScheduleDate!=='function')return;
 const target=schoolYearToday();
 if(page==='overview')selectScheduleDate(target);else selectedDate=target;
}
function schoolYearToday(){return mainMenuYear&&mainMenuYear.value!==mainMenuYear.current?schoolYearDate(new Date(),mainMenuYear.value):new Date()}
function syncSchoolYear(record,{initial=false}={}){
 if(!record||!record.value)return;
 const before=mainMenuYear?mainMenuYear.value:null;
 if(mainMenuYear){mainMenuYear={...mainMenuYear,value:String(record.value),current:String(record.current||mainMenuYear.current)}}
 else{mainMenuYear={field:'',action:'',token:'',value:String(record.value),current:String(record.current),options:[{value:String(record.current),label:record.current_label||record.current},...(record.value!==record.current?[{value:String(record.value),label:record.label||record.value}]:[])]}}
 if(before===mainMenuYear.value&&!initial)return;
 if(typeof renderChrome==='function')renderChrome();
 // The schedule follows the chosen year: the same week there, and back to today when changed back.
 if(before!==mainMenuYear.value||initial&&mainMenuYear.value!==mainMenuYear.current){
  studyplanYears=null;documentsKept=[];documentsChosen='';  // lists read for the old year are read again
  if(before!==null||mainMenuYear.value!==mainMenuYear.current)moveScheduleToSchoolYear();
  if(page==='mainmenu'&&!initial)lectioMainMenu();
 }
}
function mainMenuFeature(){return (mainMenuItems||[]).find(item=>item.url===mainMenuSelected)?.feature||'mainmenu'}
function mainMenuYearLabel(value=mainMenuYear?.value){return (mainMenuYear?.options||[]).find(o=>o.value===value)?.label||''}
// One row for the groups; a group with several pages gets a second row, and a lone page is named after itself.
function mainMenuNavHtml(){
 const groups=MAIN_MENU_GROUPS.map(([id,title])=>({title,items:(mainMenuItems||[]).filter(item=>item.group===id)})).filter(group=>group.items.length);
 const active=groups.find(group=>group.items.some(item=>item.url===mainMenuSelected));
 const tab=(url,label,level,selected)=>`<button type="button" role="tab" data-mainmenu-item="${esc(url)}" data-mainmenu-level="${level}" aria-selected="${selected}" class="${selected?'active':''}">${esc(label)}</button>`;
 const top=groups.map(group=>tab(group.items[0].url,group.items.length>1?group.title:group.items[0].label,'group',group===active)).join('');
 const sub=active&&active.items.length>1?`<div class="mainmenu-subtabs" role="tablist" aria-label="${esc(active.title)}">${active.items.map(item=>tab(item.url,item.label,'page',item.url===mainMenuSelected)).join('')}</div>`:'';
 return `<div class="mainmenu-tabs" role="tablist" aria-label="Lectio hovedmenu">${top}</div>${sub}`;
}
function mainMenuHeadHtml(){
 const year=mainMenuYear?`<label class="mainmenu-year"><span data-mainmenu-year-label>Skoleår</span><select data-mainmenu-year>${mainMenuYear.options.map(o=>`<option value="${esc(o.value)}" ${o.value===mainMenuYear.value?'selected':''}>${esc(o.label)}</option>`).join('')}</select></label>`:'';
 const older=mainMenuYear&&mainMenuYear.value!==mainMenuYear.current?`<div class="mainmenu-year-note" role="status"><span>Du ser skoleår <strong>${esc(mainMenuYearLabel())}</strong>. Skemaer, klasser og hold er fra det år, til du skifter tilbage.</span><button type="button" class="btn" data-mainmenu-year-reset>Skift til ${esc(mainMenuYearLabel(mainMenuYear.current))}</button></div>`:'';
 return older+`<div class="mainmenu-head"><nav class="mainmenu-nav" aria-label="Lectio hovedmenu" data-mainmenu-nav>${mainMenuNavHtml()}</nav>${year}</div>`;
}
async function lectioMainMenu(){
 const content=$('#content');
 if(!mainMenuItems){
  content.innerHTML='<div class="integrated-empty" role="status"><span class="integrated-loading"></span>Henter Lectios hovedmenu …</div>';
  try{await loadMainMenuItems()}catch(error){if(page!=='mainmenu')return;content.innerHTML=`<p class="notice" role="alert">${esc(error.message)} <button type="button" class="btn" data-mainmenu-retry>Prøv igen</button></p>`;content.querySelector('[data-mainmenu-retry]').onclick=lectioMainMenu;return}
  if(page!=='mainmenu')return;
 }
 if(!mainMenuItems.length){content.innerHTML='<div class="integrated-empty">Lectios hovedmenu har ingen punkter lige nu.</div>';return}
 if(!mainMenuItems.some(item=>item.url===mainMenuSelected))mainMenuSelected=mainMenuItems[0].url;
 content.innerHTML=mainMenuHeadHtml()+'<section class="integrated-workspace mainmenu-workspace" data-lectio-feature="mainmenu"></section>';
 const host=content.querySelector('[data-lectio-feature="mainmenu"]');
 const state=featureState('mainmenu');state.requestFeature=mainMenuFeature();
 host.dataset.lectioFeature='mainmenu';
 // A page without its own title is named after the menu entry ("Klasse"), never "Hovedmenu".
 const name=()=>{lectioFeatureLabels.mainmenu=(mainMenuItems.find(item=>item.url===mainMenuSelected)||{}).label||'Hovedmenu'};name();
 loadFeature('mainmenu',{url:mainMenuSelected});
 const nav=content.querySelector('[data-mainmenu-nav]');
 nav.onclick=event=>{
  const button=event.target.closest('[data-mainmenu-item]');
  if(!button||button.classList.contains('active'))return;
  const level=button.dataset.mainmenuLevel;
  mainMenuSelected=button.dataset.mainmenuItem;
  nav.innerHTML=mainMenuNavHtml();
  nav.querySelector(`[data-mainmenu-level="${level}"].active`)?.focus();
  const current=featureState('mainmenu');current.requestFeature=mainMenuFeature();current.history=[];name();
  loadFeature('mainmenu',{url:mainMenuSelected});
 };
 content.querySelector('[data-mainmenu-year-reset]')?.addEventListener('click',async event=>{
  const button=event.currentTarget;button.disabled=true;
  try{await setMainMenuYear(mainMenuYear.current);if(typeof renderChrome==='function')renderChrome();toast('Tilbage på det aktuelle skoleår.')}catch(error){toast(error.message)}
  finally{if(button.isConnected)button.disabled=false}
 });
 const yearSelect=content.querySelector('[data-mainmenu-year]');
 if(yearSelect)yearSelect.onchange=async()=>{
  yearSelect.disabled=true;
  const yearLabel=content.querySelector('[data-mainmenu-year-label]');yearLabel.textContent='Skifter skoleår …';
  try{await setMainMenuYear(yearSelect.value);if(typeof renderChrome==='function')renderChrome();toast(mainMenuYear.value===mainMenuYear.current?'Tilbage på det aktuelle skoleår.':'Skoleår '+mainMenuYearLabel()+' er valgt, til du skifter tilbage.')}
  catch(error){toast(error.message);yearSelect.value=mainMenuYear.value}
  finally{yearSelect.disabled=false;yearLabel.textContent='Skoleår'}
 };
}
// Like Lectio, the chosen year stays until the student changes it back; nothing is reset on leaving.
function leaveMainMenu(){}

// The year chosen last time is still Lectio's: read it once at start, so the Hovedmenu badge shows it.
if(typeof setTimeout==='function'&&!(typeof NOTCH_EMBED!=='undefined'&&NOTCH_EMBED))setTimeout(async()=>{
 let changed=false;try{changed=localStorage.getItem('lectio-year-changed')==='1'}catch{}
 if(changed&&!mainMenuItems)try{await loadMainMenuItems();if(typeof renderChrome==='function')renderChrome()}catch{}
},8000);
