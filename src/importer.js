import {unzipSync,strFromU8} from 'fflate';
import PostalMime from 'postal-mime';
const pdfBase='https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/';
const tess='https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/';
async function recognize(image){
 if(!window.Tesseract){await new Promise((ok,fail)=>{const s=document.createElement('script');s.src=tess+'tesseract.min.js';s.onload=ok;s.onerror=()=>fail(Error('문자인식 엔진을 불러오지 못했어요. 인터넷 연결을 확인해 주세요.'));document.head.append(s)})}
 const worker=await window.Tesseract.createWorker('kor+eng',1,{workerPath:tess+'worker.min.js',corePath:'https://cdn.jsdelivr.net/npm/tesseract.js-core@5.1.0',langPath:'https://tessdata.projectnaptha.com/4.0.0'});
 try{return (await worker.recognize(image)).data.text}finally{await worker.terminate()}
}
async function fileText(file){
 if(file.size>25*1024*1024)throw Error('25MB 이하 파일을 선택해 주세요.');
 const ext=file.name.split('.').pop().toLowerCase();
 if(file.type.startsWith('image/')||/^(png|jpe?g|webp)$/.test(ext))return recognize(file);
 if(ext==='txt')return file.text();
 if(ext==='eml'){const m=await new PostalMime().parse(await file.arrayBuffer());return [m.subject,m.text||new DOMParser().parseFromString(m.html||'','text/html').body.textContent].filter(Boolean).join('\n')}
 if(ext==='docx'||ext==='hwpx'){
  const entries=unzipSync(new Uint8Array(await file.arrayBuffer()),{filter:e=>/^(word\/document\.xml|Contents\/section\d+\.xml)$/i.test(e.name)&&e.originalSize<8e6});
  return Object.keys(entries).sort((a,b)=>a.localeCompare(b,undefined,{numeric:true})).map(k=>{const doc=new DOMParser().parseFromString(strFromU8(entries[k]),'application/xml');return [...doc.getElementsByTagNameNS('*','p')].map(p=>[...p.getElementsByTagNameNS('*','t')].map(t=>t.textContent).join('')).join('\n')}).join('\n')
 }
 if(ext==='pdf'){
  const pdf=await import(pdfBase+'pdf.min.mjs');pdf.GlobalWorkerOptions.workerSrc=pdfBase+'pdf.worker.min.mjs';
  const doc=await pdf.getDocument({data:await file.arrayBuffer(),isEvalSupported:false,useSystemFonts:true}).promise;
  try{const parts=[];for(let i=1;i<=Math.min(doc.numPages,12);i++){const page=await doc.getPage(i),content=await page.getTextContent();let text=content.items.map(x=>(x.str||'')+(x.hasEOL?'\n':' ')).join('');
  if(text.trim().length<3&&i<=3){const view=page.getViewport({scale:1.6}),canvas=document.createElement('canvas');canvas.width=view.width;canvas.height=view.height;await page.render({canvasContext:canvas.getContext('2d'),viewport:view}).promise;text=await recognize(canvas)}parts.push(text)}return parts.join('\n')}finally{await doc.destroy()}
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
  if(/취소|추후|미정|별도 안내|예시|예정일 미확정/.test(fragment))continue;
  const when=schedule(fragment);if(when)fields[(marker[1]||marker[2])==='1'?'meeting':'second']=when
 }
 if(fields.meeting||fields.second)fields.stage='면접 예정';else if(/지원(?:서)?\s*(?:이|가)?\s*(?:접수|제출)\s*(?:되었|완료)|접수\s*완료/.test(raw))fields.stage='지원 완료';
 return fields
}
window.makeImportPanel=function(React){
 const h=React.createElement;
 return function ImportPanel({apply,parse,entries,current,samples={},urlInput}){
  const [text,setText]=React.useState(''),[status,say]=React.useState(''),[busy,loading]=React.useState(false),[target,choose]=React.useState(current.id||'');
  const [mode,selectMode]=React.useState('본문');
  const rev=React.useRef(0);React.useEffect(()=>()=>{rev.current++},[]);
  function fill(raw,filename=''){
   const parsed=parse(raw);const fields=details(raw,()=>({...parsed.fields}));
   const candidates=entries.filter(e=>raw.includes(e.org)&&(raw.includes(e.title)||entries.filter(x=>x.org===e.org).length===1));
   const existing=entries.find(e=>e.id===target)||(target!=='new'&&candidates.length===1?candidates[0]:undefined);
   if(existing){choose(existing.id);delete fields.title;delete fields.org;if(!/마감|접수\s*기간/.test(raw))delete fields.due;
    if(['종료','취소','최종 합격'].includes(existing.stage)||(fields.stage==='지원 완료'&&['면접 예정','서류 합격'].includes(existing.stage)))delete fields.stage
   }
   if(!existing&&!fields.title&&filename)fields.title=filename.replace(/\.[^.]+$/,'');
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
    mode==='파일'&&h('small',null,'파일은 이 브라우저에서 읽어요. 스캔 PDF는 첫 3쪽, 텍스트 PDF는 첫 12쪽까지 읽어요.'),
    (mode==='본문'||text)&&h('label',null,'공고·메일 본문',h('textarea',{value:text,disabled:busy,rows:3,placeholder:'공고문이나 면접 안내를 붙여넣으세요.',onChange:e=>setText(e.target.value)})),
    mode==='본문'&&h('div',{className:'sample-row'},Object.entries(samples).map(([k,body])=>button(k+' 샘플',()=>{setText(body);say('')},{key:k}))),
    h('details',null,h('summary',null,'기존 지원에 연결'),h('label',null,'연결할 지원',h('select',{value:target,disabled:busy,onChange:e=>choose(e.target.value)},h('option',{value:''},'본문에서 기존 지원 찾기'),h('option',{value:'new'},'새 지원으로 등록'),entries.map(e=>h('option',{key:e.id,value:e.id},e.org+' · '+e.title))))),
    (mode==='본문'||text)&&button('자동 분석',()=>fill(text),{className:'action',disabled:busy||!text.trim()})),
   status&&h('small',{role:'status'},status))
 }
}
