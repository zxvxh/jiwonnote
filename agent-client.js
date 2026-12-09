/* Owner-only optional sync; no changes to guest or demo data. */
(() => {
  'use strict';
  const KEY = 'jiwon.agent.sync.v1';
  const PERSONAL = 'jiwon.workspace.v1';
  const MODE = 'jiwon.workspace.mode.v2';
  let token = '', busy = false;
  const kinds = ['인턴','채용','공모전','대외활동','교육','동아리','기타'];
  const own = () => localStorage.getItem(MODE) !== 'demo';
  const read = () => JSON.parse(localStorage.getItem(PERSONAL) || '{"entries":[]}');
  function base() {
    const u = new URL(window.JIWON_AGENT_API_BASE || location.origin);
    if (u.protocol !== 'https:' || u.username || u.password || u.pathname !== '/' || u.search || u.hash) throw Error('서버 주소 설정을 확인해 주세요.');
    return u.origin;
  }
  async function request(path, options={}, timeout=60000) {
    const headers = {'Content-Type':'application/json', ...(options.headers || {})};
    if (token) headers.Authorization='Bearer '+token;
    const res = await fetch(base()+path,{...options,headers,credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(timeout)});
    const data=await res.json();
    if (!res.ok) { const e=Error(typeof data.detail==='string'?data.detail:'서버 요청에 실패했습니다.'); e.status=res.status; throw e; }
    return data;
  }
  const health = () => request('/api/health',{},10000);
  const toISO = value => {
    if (!value || !/^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(value)) return null;
    const d=new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value)?value:value+'+09:00');
    return Number.isFinite(+d)?d.toISOString():null;
  };
  const toKST = value => {
    const d=new Date(value); return value&&Number.isFinite(+d)?new Date(+d+9*3600000).toISOString().slice(0,16):'';
  };
  function project(e) {
    return {id:String(e.id),org:e.org||'',title:e.title||'',category:kinds.includes(e.kind)?e.kind:'기타',
      status:e.stage==='종료'&&e.agentResult==='불합격'?'불합격':e.stage||'준비 중',deadline:e.due||null,
      next_event_at:toISO(e.meeting),memo:e.note||'',source_url:e.url||''};
  }
  function applyRemote(old,r) {
    const e={...(old||{id:r.id,second:'',selectionSteps:[],tasks:[]}),org:r.org,title:r.title,kind:r.category,
      stage:r.status==='불합격'?'종료':r.status,due:r.deadline||'',meeting:(r.status==='면접 예정'||!r.auto_updated_at)?(toKST(r.next_event_at)||(!r.next_event_at&&old?.meeting&&!toISO(old.meeting)?old.meeting:'')):(old?.meeting||''),note:r.memo||'',url:r.source_url||'',
      agentResult:r.status==='불합격'?'불합격':'',agentUpdatedAt:r.auto_updated_at||'',agentEvidence:r.evidence_quote||''};
    return e;
  }
  const stable = e => JSON.stringify(project(e));
  function baseline(){return JSON.parse(localStorage.getItem(KEY)||'{}');}
  function writeBaseline(data){localStorage.setItem(KEY,JSON.stringify(data));}
  function commitEntry(id,expected,remote,meta) {
    if (!own()) throw Error('내 기록 모드로 돌아온 후 다시 동기화하세요.');
    const current=read(), index=current.entries.findIndex(e=>String(e.id)===id), old=current.entries[index];
    if ((old?stable(old):null)!==expected) throw Error('동기화 도중 수정된 기록이 있어 보존했습니다. 다시 시도해 주세요.');
    if (remote.deleted) {if(index>=0)current.entries.splice(index,1);}
    else if(index>=0)current.entries[index]=applyRemote(old,remote);
    else current.entries.push(applyRemote(null,remote));
    localStorage.setItem(PERSONAL,JSON.stringify(current));
    meta[id]={revision:remote.revision,snapshot:remote.deleted?null:stable(current.entries.find(e=>String(e.id)===id)),deleted:!!remote.deleted};
    writeBaseline(meta);
    window.dispatchEvent(new StorageEvent('storage',{key:PERSONAL}));
  }
  async function sync() {
    if (!token||!own()) throw Error('개인 서버 연결 및 내 기록 모드를 확인하세요.');
    if (busy) throw Error('지원 기록 동기화 진행 중입니다.');
    busy=true;
    try {
      const {applications}=await request('/api/applications');
      const remote=new Map(applications.map(r=>[String(r.id),r]));
      const meta=baseline(), local=new Map(read().entries.filter(e=>e.id&&e.org&&e.title).map(e=>[String(e.id),e]));
      const conflicts=[];
      for (const id of new Set([...remote.keys(),...local.keys(),...Object.keys(meta)])) {
        if(!own()) break;
        const l=local.get(id), r=remote.get(id), b=meta[id], s=l?stable(l):null;
        const route='/api/applications/'+encodeURIComponent(id);
        try {
          if (!b) {
            if(l&&r) {if(!r.deleted&&stable(applyRemote(l,r))===s){meta[id]={revision:r.revision,snapshot:s,deleted:false};writeBaseline(meta);} else conflicts.push(id);}
            else if(l) {const saved=await request('/api/applications',{method:'POST',body:JSON.stringify({application:project(l),expected_revision:0})});commitEntry(id,s,saved,meta);}
            else if(r) commitEntry(id,null,r,meta);
            continue;
          }
          const localChanged=s!==b.snapshot, remoteChanged=!!r&&r.revision!==b.revision;
          if (!r) {if(l||!b.deleted)conflicts.push(id);continue;} // missing DB: never silently resurrect/delete
          if (localChanged&&remoteChanged) {conflicts.push(id);continue;}
          if (remoteChanged) {commitEntry(id,s,r,meta);continue;}
          if (localChanged) {
            if(r.deleted){conflicts.push(id);continue;}
            if(!l){await request(route,{method:'DELETE',headers:{'If-Match':String(r.revision)}});commitEntry(id,null,{...r,deleted:1,revision:r.revision+1},meta);}
            else {const saved=await request(route,{method:'PUT',body:JSON.stringify({application:project(l),expected_revision:r.revision})});commitEntry(id,s,saved,meta);}
          }
        } catch(e) {if(e.status===409){conflicts.push(id);continue;}throw e;}
      }
      return {conflicts};
    } finally {busy=false;}
  }
  async function connect(value) {
    if(!own())throw Error('예시 모드에서는 개인 서버를 연결할 수 없습니다.');
    const h=await health();if(!h.agent)throw Error('개인 서버 인증이 아직 설정되지 않았습니다.');
    token=value.trim();try{await request('/api/applications');const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(base()+'|'+token)))).map(x=>x.toString(16).padStart(2,'0')).join('');if(localStorage.getItem(KEY+'.owner')!==digest){localStorage.removeItem(KEY);localStorage.setItem(KEY+'.owner',digest);}}catch(e){token='';throw e;}
  }
  const api={connect,sync,health,connected:()=>!!token,disconnect:()=>{token='';},mailState:()=>request('/api/sync-mail'),
    syncMail:()=>request('/api/sync-mail',{method:'POST'},300000),
    analyzeUrl:url=>request('/api/analyze-url',{method:'POST',body:JSON.stringify({url})}),
    analyzeText:text=>request('/api/analyze-text',{method:'POST',body:JSON.stringify({text})}),
    dismiss:id=>request('/api/mail-candidates/'+encodeURIComponent(id),{method:'DELETE'})};
  window.JiwonAgent=api;
  window.makeAgentPanel = React => function AgentPanel({save,space}) {
    const h=React.createElement;
    const [connected,setConnected]=React.useState(api.connected()),[status,setStatus]=React.useState('로컬 저장 모드'),[pending,setPending]=React.useState(false),[mail,setMail]=React.useState(null),[key,setKey]=React.useState(''),[expanded,setExpanded]=React.useState(false),[url,setUrl]=React.useState(''),[body,setBody]=React.useState(''),[notice,setNotice]=React.useState(null);
    const [conflicts,setConflicts]=React.useState([]);
    async function run(fn){setPending(true);try{await fn();}catch(e){setStatus(e.message||'서버 연결 실패 · 로컬 기록 유지');}finally{setPending(false);}}
    async function refresh(){const result=await api.sync();setConflicts(result.conflicts);setMail(await api.mailState());setStatus(result.conflicts.length?'충돌 기록 '+result.conflicts.length+'건 · 자동 덮어쓰기 하지 않음':'서버 동기화 완료');return result;}
    React.useEffect(()=>{if(space!=='personal'||!connected)return;const tick=()=>{if(!busy&&!document.hidden)refresh().catch(()=>setStatus('서버 연결 실패 · 로컬 기록 유지'));};const timer=setInterval(tick,30000);window.addEventListener('focus',tick);return()=>{clearInterval(timer);window.removeEventListener('focus',tick);};},[space,connected]);
    if(space!=='personal')return null;
    const acceptNotice=()=>{if(!notice)return;const item={id:crypto.randomUUID(),org:notice.org,title:notice.title,kind:notice.type||'기타',stage:'준비 중',due:notice.deadline||'',meeting:'',note:notice.summary||'',url:notice.source_url||'',tasks:(notice.checklist||[]).map(text=>({id:crypto.randomUUID(),text,done:false}))};if(save(state=>({...state,entries:[...state.entries,item]}),'AI 공고 후보 등록')){setNotice(null);setStatus('지원 기록으로 등록했어요. 체크리스트도 추가했어요. 원문과 대조해 주세요.');}};
    async function review(c){
      const match=read().entries.find(e=>String(e.id)===String(c.matched_id));
      if(!match&&(!c.org||!c.title))throw Error('기관명과 공고명이 불명확해 직접 등록해야 합니다.');
      if(!confirm('원문을 확인했나요? '+(match?'기존 기록 변경':'새 지원 기록 추가')))return;
      const apply=e=>({...e,stage:c.detected_status==='불합격'?'종료':c.detected_status||e.stage,agentResult:c.detected_status==='불합격'?'불합격':'',agentUpdatedAt:new Date().toISOString(),agentEvidence:c.evidence_quote||'',meeting:c.detected_status==='면접 예정'&&c.next_event_at?toKST(c.next_event_at):e.meeting});
      const ok=save(s=>({...s,entries:match?s.entries.map(e=>e.id===match.id?apply(e):e):[...s.entries,apply({id:crypto.randomUUID(),org:c.org,title:c.title,kind:'기타',stage:'지원 완료',note:'',url:'',due:'',meeting:''})]}),'메일 분석 결과 확인');
      if(ok){const r=await api.sync();setConflicts(r.conflicts);if(!r.conflicts.length)await api.dismiss(c.id);setMail(await api.mailState());setStatus(r.conflicts.length?'충돌이 있어 후보를 보존했습니다.':'메일 후보 반영 완료');}
    }
    return h('div',{className:'agent-panel'},h('div',{className:'agent-top'},h('strong',null,'AI 에이전트'),h('small',{role:'status'},status),h('button',{type:'button',onClick:()=>setExpanded(!expanded)},expanded?'접기':'연동 설정')),
      connected&&h('div',{className:'agent-actions'},h('button',{type:'button',disabled:pending,onClick:()=>run(refresh)},'지원 기록 동기화'),h('button',{type:'button',disabled:pending||mail?.enabled===false,onClick:()=>run(async()=>{const latest=await refresh();if(latest.conflicts.length)throw Error('기록 충돌을 먼저 확인하세요.');await api.syncMail();await refresh();})},'메일 자동 동기화'),h('small',null,'마지막 확인: '+(mail?.last_sync_at?new Date(mail.last_sync_at).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}):'아직 없음'))),
      expanded&&h('div',{className:'agent-settings'},!connected?h(React.Fragment,null,h('p',null,'개인 서버에 지원 기록을 저장합니다. 메일 분석 시 해당 메일의 제목·본문 일부가 설정한 AI 제공사에 전송됩니다. 동의하는 경우에만 연결하세요.'),h('input',{type:'password',autoComplete:'off',value:key,onChange:e=>setKey(e.target.value),placeholder:'개인 서버 접속 토큰','aria-label':'개인 서버 접속 토큰'}),h('button',{type:'button',disabled:pending||!key,onClick:()=>run(async()=>{await api.connect(key);setKey('');setConnected(true);await refresh();})},'동의하고 연결')):h('button',{type:'button',disabled:pending,onClick:()=>{api.disconnect();setConnected(false);setMail(null);setNotice(null);setStatus('로컬 저장 모드');}},'연결 해제')),
      conflicts.length>0&&h('p',{role:'alert'},'충돌 '+conflicts.length+'건: 로컬 기록은 유지됩니다. 백업 후 서버와 직접 비교해 주세요.'),
      connected&&expanded&&h('div',{className:'agent-settings'},h('input',{type:'url',value:url,onChange:e=>setUrl(e.target.value),placeholder:'공고 URL','aria-label':'공고 URL'}),h('button',{disabled:pending||!url,onClick:()=>run(async()=>{setNotice(null);try{setNotice(await api.analyzeUrl(url));}catch(e){setStatus(e.message+' · 아래에 본문을 붙여넣어 주세요.');}})},'AI 공고 분석'),h('textarea',{value:body,onChange:e=>setBody(e.target.value),placeholder:'자동 수집이 안 되면 공개 공고 본문을 붙여넣어 주세요.','aria-label':'공고 본문'}),h('button',{disabled:pending||body.trim().length<20,onClick:()=>run(async()=>{setNotice(await api.analyzeText(body));})},'본문 분석'),notice&&h('div',null,h('strong',null,notice.org+' · '+notice.title),h('p',null,'마감: '+(notice.deadline||'확인 필요')),h('p',null,notice.summary),h('ul',null,(notice.checklist||[]).map((x,i)=>h('li',{key:i},x))),h('button',{onClick:acceptNotice},'확인 후 내 지원에 추가'))),
      connected&&mail?.candidates?.length>0&&h('div',{className:'agent-settings'},h('strong',null,'확인 필요한 메일 '+mail.candidates.length+'건'),mail.candidates.map(c=>h('article',{key:c.id},h('b',null,(c.org||'기관 미확인')+' · '+(c.title||'공고 미확인')),h('p',null,c.detected_status||'상태 미확인'),h('p',null,c.action_needed),h('small',null,c.evidence_quote),h('div',{className:'agent-actions'},h('button',{disabled:pending,onClick:()=>run(()=>review(c))},'원문 확인 후 반영'),h('button',{disabled:pending,onClick:()=>run(async()=>{await api.dismiss(c.id);setMail(await api.mailState());})},'무시'))))));
  };
})();
