import {unzipSync,strFromU8} from 'fflate';
import PostalMime from 'postal-mime';
const pdfBase='https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/';
const tess='https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/';
async function recognize(image){
 if(!window.Tesseract){await new Promise((ok,fail)=>{const s=document.createElement('script');s.src=tess+'tesseract.min.js';s.onload=ok;s.onerror=()=>fail(Error('문자인식 엔진을 불러오지 못했어요. 인터넷 연결을 확인해 주세요.'));document.head.append(s)})}
 const worker=await window.Tesseract.createWorker('kor+eng',1,{workerPath:tess+'worker.min.js',corePath:'https://cdn.jsdelivr.net/npm/tesseract.js-core@5.1.0',langPath:'https://tessdata.projectnaptha.com/4.0.0'});
 try{return (await worker.recognize(image)).data.text}finally{await worker.terminate()}
}
function decodeLocalText(bytes){const b=new Uint8Array(bytes);if(b[0]===255&&b[1]===254)return new TextDecoder("utf-16le").decode(b);if(b[0]===254&&b[1]===255)return new TextDecoder("utf-16be").decode(b);try{return new TextDecoder("utf-8",{fatal:true}).decode(b)}catch{return new TextDecoder("euc-kr").decode(b)}}
function extractOfficeXml(xml){
 const doc=new DOMParser().parseFromString(xml,"application/xml");if(doc.getElementsByTagName("parsererror").length)throw Error("문서 내부 XML을 읽을 수 없어요.");
 const out=[];const paragraph=p=>{let result="";function visit(n){if(n!==p&&["p","tbl","tr","tc"].includes(n.localName))return;if(n.localName==="t"){result+=n.textContent;return}if(["tab","br","lineBreak"].includes(n.localName)){result+=" ";return}for(const child of n.children||[])visit(child)}visit(p);return result.trim()};
 function walk(node){if(node.localName==="tr"){const cells=[...node.children].filter(x=>x.localName==="tc");if(cells.length){const row=cells.map(c=>[...c.getElementsByTagNameNS("*","p")].map(paragraph).filter(Boolean).join(" "));if(row.some(Boolean))out.push(row.join("\t"));return}}if(node.localName==="p"){const t=paragraph(node);if(t)out.push(t)}for(const child of node.children||[])walk(child)}
 walk(doc.documentElement);return out.join("\n");
}
function pdfLayoutText(items){
 const rows=[];for(const item of items){if(!item.str?.trim())continue;const y=Number(item.transform?.[5]),x=Number(item.transform?.[4]),h=Math.abs(Number(item.height||item.transform?.[3]||10));if(!Number.isFinite(y)||!Number.isFinite(x))continue;let row=rows.find(r=>Math.abs(r.y-y)<=Math.max(2,Math.min(5,h*.32)));if(!row){row={y,parts:[]};rows.push(row)}row.parts.push({x,text:item.str,width:Number(item.width)||0})}
 if(!rows.length)return items.map(x=>(x.str||"")+(x.hasEOL?"\n":" ")).join("");
 return rows.sort((a,b)=>b.y-a.y).map(row=>{let end=null;return row.parts.sort((a,b)=>a.x-b.x).map(v=>{const gap=end===null?"":v.x-end>22?"\t":v.x-end>1?" ":"";end=v.x+v.width;return gap+v.text}).join("")}).join("\n");
}
function htmlMailText(html){const d=new DOMParser().parseFromString(html||"","text/html");d.querySelectorAll("script,style,head,blockquote").forEach(n=>n.remove());d.querySelectorAll("br,p,div,li,tr").forEach(n=>n.append("\n"));d.querySelectorAll("td,th").forEach(n=>n.append("\t"));return d.body.textContent}
async function fileText(file){
 if(file.size>25*1024*1024)throw Error('25MB 이하 파일을 선택해 주세요.');
 const ext=file.name.split('.').pop().toLowerCase();
 if(file.type.startsWith('image/')||/^(png|jpe?g|webp)$/.test(ext))return recognize(file);
 if(ext==='txt')return decodeLocalText(await file.arrayBuffer());if(ext==='hwp')throw Error('HWP 파일은 HWPX 또는 PDF로 저장한 후 올려 주세요.');
 if(ext==='eml'){const m=await new PostalMime().parse(await file.arrayBuffer());return [m.subject,m.text||htmlMailText(m.html)].filter(Boolean).join('\n')}
 if(ext==='docx'||ext==='hwpx'){
  const entries=unzipSync(new Uint8Array(await file.arrayBuffer()),{filter:e=>/^(word\/document\.xml|Contents\/section\d+\.xml)$/i.test(e.name)&&e.originalSize<8e6});
  if(!Object.keys(entries).length)throw Error('읽을 수 있는 문서 본문이 없어요.');return Object.keys(entries).sort((a,b)=>a.localeCompare(b,undefined,{numeric:true})).map(k=>extractOfficeXml(strFromU8(entries[k]))).join('\n')
 }
 if(ext==='pdf'){
  const pdf=await import(pdfBase+'pdf.min.mjs');pdf.GlobalWorkerOptions.workerSrc=pdfBase+'pdf.worker.min.mjs';
  const doc=await pdf.getDocument({data:await file.arrayBuffer(),isEvalSupported:false,useSystemFonts:true}).promise;
  try{const parts=[];for(let i=1;i<=Math.min(doc.numPages,12);i++){const page=await doc.getPage(i),content=await page.getTextContent();let text=pdfLayoutText(content.items);
  if(text.replace(/\s/g,'').length<12&&i<=3){const view=page.getViewport({scale:1.6}),canvas=document.createElement('canvas');canvas.width=view.width;canvas.height=view.height;await page.render({canvasContext:canvas.getContext('2d'),viewport:view}).promise;text=await recognize(canvas)}parts.push(text)}return parts.join('\n')}finally{await doc.destroy()}
 }
 throw Error('PDF, DOCX, HWPX, EML, TXT 또는 캡처 이미지로 가져올 수 있어요.')
}
function schedule(line){
 const d=line.match(/(20\d{2})\s*[년./-]\s*(\d{1,2})\s*[월./-]\s*(\d{1,2})/);if(!d)return '';
 const [y,m,day]=d.slice(1).map(Number),date=new Date(Date.UTC(y,m-1,day));if(date.getUTCMonth()!==m-1||date.getUTCDate()!==day)return '';
 const iso=date.toISOString().slice(0,10),time=line.slice(d.index+d[0].length).match(/(오전|오후|AM|PM)?\s*(\d{1,2})\s*(?::\s*(\d{2})|시(?:\s*(\d{1,2})분)?)/i);
 if(!time)return iso;let h=+time[2],min=+(time[3]||time[4]||0);if(time[1]){if(h<1||h>12)return '';h=h%12+(/오후|pm/i.test(time[1])?12:0)}if(h>23||min>59)return '';
 return iso+'T'+String(h).padStart(2,'0')+':'+String(min).padStart(2,'0')
}
function details(raw,parse){
 const cues=/(1\s*차\s*(?:실무\s*)?면접|2\s*차\s*(?:임원\s*)?면접|면접\s*[12]\s*차)/g;
 const text=raw.replace(/\r/g,'').replace(cues,'\n$1').trim(),fields=parse(raw),lines=text.split(/\n+/).map(s=>s.trim()).filter(Boolean);
 const interviews=lines.some(s=>/면접/.test(s));
 if(interviews&&!/(?:마감|접수\s*기간)/.test(raw))delete fields.due;
 for(let i=0;i<lines.length;i++){
  const marker=lines[i].match(/(?:([12])\s*차\s*(?:실무\s*|임원\s*)?면접|면접\s*([12])\s*차)/);if(!marker)continue;
  let fragment=lines[i];if(!/20\d\d|미정|추후|취소|별도/.test(fragment)&&lines[i+1]&&!/면접|마감/.test(lines[i+1]))fragment+=' '+lines[i+1];
  if(/취소|추후|미정|별도\s*안내|예시|미확정|잠정|변경\s*가능|~|～/.test(fragment))continue;
  const when=schedule(fragment);if(when)fields[(marker[1]||marker[2])==='1'?'meeting':'second']=when
 }
 if(fields.meeting||fields.second)fields.stage='면접 예정';else if(/지원(?:서)?\s*(?:이|가)?\s*(?:접수|제출)\s*(?:되었|완료)|접수\s*완료/.test(raw))fields.stage='지원 완료';
 return fields
}
window.jiwonReadFile=fileText;window.jiwonParseDetails=details;
window.makeImportPanel=function(React){
 const h=React.createElement;
 return function ImportPanel({apply,parse,entries,current,samples={},urlInput}){
  const [text,setText]=React.useState(''),[status,say]=React.useState(''),[busy,loading]=React.useState(false),[target,choose]=React.useState(current.id||'');
  const [mode,selectMode]=React.useState('본문');
  const rev=React.useRef(0);React.useEffect(()=>()=>{rev.current++},[]);
  function fill(raw,filename=''){
   const parsed=parse(raw);const fields=details(raw,()=>({...parsed.fields}));
   const candidates=entries.filter(e=>e.org&&e.title&&fields.org===e.org&&fields.title===e.title&&(!e.url||!fields.url||e.url===fields.url));
   const existing=entries.find(e=>e.id===target)||(target!=='new'&&candidates.length===1?candidates[0]:undefined);
   if(existing){choose(existing.id);delete fields.title;delete fields.org;if(!/마감|접수\s*기간/.test(raw))delete fields.due;
    if(['종료','취소','최종 합격'].includes(existing.stage)||(fields.stage==='지원 완료'&&['면접 예정','서류 합격'].includes(existing.stage)))delete fields.stage
   }
   if(!existing&&!fields.title&&filename)say('파일명은 공고명으로 확정하지 않아요. 공고명을 직접 확인하세요.');
   apply(fields,existing);
   say([parsed.evidence,(existing?'기존 지원 「'+existing.title+'」에 연결했어요. ':'새 지원 초안을 채웠어요. ')+(fields.meeting||fields.second?'면접 일정은 저장하면 캘린더에 표시돼요. ':'')+'아래 내용을 확인하고 저장하세요.'].filter(Boolean).join(' / '))
  }
  async function load(file){if(!file)return;const id=++rev.current;loading(true);say('자료에서 글자를 읽고 있어요…');try{const raw=(await fileText(file)).trim();if(id!==rev.current)return;if(!raw)throw Error('읽을 수 있는 글자가 없어요. 메일 본문을 붙여넣거나 선명한 캡처를 사용하세요.');setText(raw);fill(raw,file.name)}catch(e){if(id===rev.current)say(e.message||'읽기 실패. 본문을 붙여넣어 주세요.')}finally{if(id===rev.current)loading(false)}}
  const button=(label,action,props={})=>h('button',{type:'button',onClick:action,...props},label);
  return h('section',{className:'extract unified-import',onPaste:e=>{
   const f=[...e.clipboardData.items].find(i=>i.kind==='file'&&i.type.startsWith('image/'));
   if(f&&!busy){e.preventDefault();selectMode('파일');load(f.getAsFile())}
  }},h('h3',null,'공고·메일 붙여넣기 자동 입력'),
   h('div',{className:'import-modes'},['본문','URL','파일'].map(k=>button(k,()=>selectMode(k),{key:k,disabled:busy,'aria-pressed':mode===k}))),
   mode==='URL'?urlInput:h(React.Fragment,null,
    mode==='파일'&&h('label',null,'지원서·메일·캡처 파일',h('input',{type:'file',disabled:busy,accept:'.pdf,.docx,.hwpx,.eml,.txt,.png,.jpg,.jpeg,.webp',onChange:e=>{load(e.target.files[0]);e.target.value=''}})),
    mode==='파일'&&h('details',null,h('summary',null,'가상 지원서로 연습'),[["이공계", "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"], ["인문·사회", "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"]].map(([name,bytes])=>button(name+' DOCX',()=>load(new File([Uint8Array.from(atob(bytes),c=>c.charCodeAt(0))],name+'.docx')),{key:name,disabled:busy}))),
    mode==='파일'&&h('small',null,'파일은 이 브라우저에서 읽어요. 스캔 PDF는 첫 3쪽, 텍스트 PDF는 첫 12쪽까지 읽어요.'),
    (mode==='본문'||text)&&h('label',null,'공고·메일 본문',h('textarea',{value:text,disabled:busy,rows:3,placeholder:'공고문이나 면접 안내를 붙여넣으세요.',onChange:e=>setText(e.target.value)})),
    mode==='본문'&&h('div',{className:'sample-row'},Object.entries(samples).map(([k,body])=>button(k+' 샘플',()=>{setText(body);say('')},{key:k}))),
    h('details',null,h('summary',null,'기존 지원에 연결'),h('label',null,'연결할 지원',h('select',{value:target,disabled:busy,onChange:e=>choose(e.target.value)},h('option',{value:''},'본문에서 기존 지원 찾기'),h('option',{value:'new'},'새 지원으로 등록'),entries.map(e=>h('option',{key:e.id,value:e.id},e.org+' · '+e.title))))),
    (mode==='본문'||text)&&button('자동 분석',()=>fill(text),{className:'action',disabled:busy||!text.trim()})),
   status&&h('small',{role:'status'},status))
 }
}
