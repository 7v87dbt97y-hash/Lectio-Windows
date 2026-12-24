// Fixed workbook executor: accepts data, never evaluates model-provided code.
import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
const request=JSON.parse(await fs.readFile(process.argv[2],'utf8'));
const req=createRequire(request.dependencies+'/package.json');
const {FileBlob,SpreadsheetFile,Workbook}=await import(req.resolve('@oai/artifact-tool'));
// A new workbook from the module chat has no task workbook to start from: it begins empty and every sheet in its plan is created.
const w=request.source?await SpreadsheetFile.importXlsx(await FileBlob.load(request.source)):Workbook.create();
const errors=/^#(?:REF!|DIV\/0!|VALUE!|NAME\?|N\/A|NUM!|NULL!|SPILL!|CALC!)/;
const snapshots=[];const checks=[];
// ROWS/COLUMNS read range dimensions, never cell values. The calculation engine
// currently mistakes a lookup inside such a range for a circular dependency.
// Evaluate literal A1 dimensions here; Python restores the original formulas
// with their verified cached results after export, so Excel keeps live ranges.
function dimensionFormula(formula){
 const column=s=>[...s].reduce((n,c)=>n*26+c.charCodeAt(0)-64,0);
 return formula.split(/("(?:[^"]|"")*"|'(?:[^']|'')*')/).map((part,i)=>i%2?part:part.replace(/\b(ROWS|COLUMNS)\(\s*\$?([A-Z]{1,3})\$?([1-9]\d{0,6})(?:\s*:\s*\$?([A-Z]{1,3})\$?([1-9]\d{0,6}))?\s*\)/gi,(all,fn,c1,r1,c2,r2)=>{
  c2??=c1;r2??=r1;
  if(Math.max(column(c1.toUpperCase()),column(c2.toUpperCase()))>16384||Math.max(+r1,+r2)>1048576)return all;
  return String(fn.toUpperCase()==='ROWS'?Math.abs(+r2-+r1)+1:Math.abs(column(c2.toUpperCase())-column(c1.toUpperCase()))+1);
 })).join('');
}
for (const spec of request.plan.sheets) {
 let sheet;
 if(spec.create) {
  sheet=w.worksheets.add(spec.name);sheet.showGridLines=false;
 } else sheet=w.worksheets.getItem(spec.name);
 snapshots.push({sheet,spec});
}
for (const {sheet,spec} of snapshots) {
 for(const c of spec.cells) {
  const r=sheet.getRange(c.address);
  if(c.formula)r.formulas=[[dimensionFormula(c.formula)]];
  else r.values=[[c.value]];
  if(c.number_format)r.setNumberFormat(c.number_format);
  if(spec.create) {
   r.format.font={name:'Arial',size:11,color:'#243750'};
   if(c.role==='title')r.format.font={name:'Arial',size:15,bold:true,color:'#243750'};
   if(c.role==='header'){r.format.fill='#E7EFF9';r.format.font.bold=true;}
   if(c.role==='result'){r.format.fill='#EDF5EC';r.format.font.bold=true;}
   if(c.role==='input')r.format.font.color='#2466AF';
  }
 }
 if(spec.create) {
  const used=sheet.getUsedRange();used.format.rowHeight=24;
  used.format.autofitColumns();
  // Long explanatory prose wraps in the first column; numeric columns stay readable.
  sheet.getRange('A1:A200').format.columnWidth=43;
  const parts=String(spec.preview_range||'A1').split(':');const last=(parts[1]||parts[0]).replace(/[^A-Za-z]/g,'');  // one cell has no ':'
  if(last!=='A')sheet.getRange('B1:'+last+'200').format.columnWidth=18;
  for(const c of spec.cells)if(c.role==='header'){const r=sheet.getRange(c.address);r.format.wrapText=true;r.format.rowHeight=36;r.format.horizontalAlignment='center';}
  for(const c of spec.cells)if(!c.formula && typeof c.value==='string' && c.value.length>55){
   sheet.getRange(c.address).format.wrapText=true;sheet.getRange(c.address).format.autofitRows();
  }
 }
}
w.recalculate();
let formulaCount=0;
for(const {sheet,spec} of snapshots)for(const c of spec.cells){
 const val=sheet.getRange(c.address).values[0][0];
 if(c.formula){formulaCount++;if(val===null||val===undefined||errors.test(String(val)))throw Error(`${spec.name}!${c.address}: formlen kan ikke beregnes (${val})`);}
 if(c.expected!==null&&c.expected!==undefined){if(typeof val!=='number'||Math.abs(val-c.expected)>Math.max(0.0001,Math.abs(c.expected)*0.005))throw Error(`${spec.name}!${c.address}: kontroltal ${c.expected} stemmer ikke med ${val}`);checks.push({sheet:spec.name,cell:c.address,value:val,expected:c.expected});}
}
if(!formulaCount&&!request.allow_text_only)throw Error('Ingen beregningsformler blev leveret.');
const report=await w.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:30},maxChars:4000});
// Direct checks above are authoritative for all edited formula cells.
if(request.render)for(const {spec} of snapshots){
 const img=await w.render({sheetName:spec.name,range:spec.preview_range,scale:1.5});
 await fs.writeFile(request.output+'.'+snapshots.findIndex(x=>x.spec===spec)+'.png',new Uint8Array(await img.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(w)).save(request.output);
await fs.writeFile(request.output+'.checks.json',JSON.stringify({formulaCount,checks,errorScan:report.ndjson}));
