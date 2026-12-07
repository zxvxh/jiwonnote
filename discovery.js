// Public metadata only. The visitor's applications and preferences stay on-device.
window.createOpportunityExplorer = function(React) {
  const h=React.createElement;
  const fields={
    '경영·금융':'경영 금융 기획 회계 영업 물류 유통 HR 인사',
    '마케팅·미디어':'마케팅 광고 홍보 미디어 콘텐츠 기자 서포터즈 브랜드',
    'IT·데이터':'IT AI SW 소프트웨어 개발 프로그래밍 데이터 인공지능 핀테크',
    '공학·제조':'공학 전기 전자 반도체 제어 설계 로봇 제조 기계 기술 생산',
    '인문·사회·공공':'인문 사회 행정 정책 문화 국제 공공 언어 복지',
    '교육·봉사':'교육 멘토 봉사 튜터 지도 청소년 보육',
    '예술·디자인':'디자인 예술 미술 영상 사진 건축 조경 음악 공연',
    '자연·환경·보건':'자연 환경 에너지 생명 화학 바이오 보건 의료 간호 식품'
  };
  function terms(row){return [row.title,row.org,...row.tags].join(' ').toLowerCase()}
  function hits(row,field){return fields[field].split(' ').filter(k=>terms(row).includes(k.toLowerCase()))}
  function combine(rows,old){
    const seen=new Set(rows.map(r=>r.url));
    return rows.concat(old.filter(n=>!seen.has(n[3])).map(([tag,title,org,url,due])=>({title,org,url,due,kind:'공모전',tags:[tag],until:Date.parse(due+'T23:59:59+09:00')})))
  }
  return function Explorer({archive,experience,add,Match,rank,controls,roleFilter,openPreferences,compact=false}){
    const [feed,setFeed]=React.useState(window.jiwonSeed);
    const [query,setQuery]=React.useState(''),[kind,setKind]=React.useState('전체'),[field,setField]=React.useState('전체'),[period,setPeriod]=React.useState('접수 가능'),[limit,setLimit]=React.useState(9);
    React.useEffect(()=>{const controller=new AbortController();fetch('./opportunities.json',{cache:'no-cache',signal:controller.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(v=>{if(v.items?.length&&String(v.updated||'')>=String(feed.updated||''))setFeed(v)}).catch(()=>{});return()=>controller.abort()},[]);
    const [order,setOrder]=React.useState('적합도순');
    const all=combine(feed.items,archive),now=Date.now(),open=r=>r.until>=now;
    const scores=new Map(all.map(row=>[row,rank?rank(row,experience):null]));
    const shown=all.filter(r=>(period==='전체'||open(r)===(period==='접수 가능'))&&(kind==='전체'||r.kind===kind)&&(field==='전체'||hits(r,field).length)&&query.trim().toLowerCase().split(/\s+/).every(w=>terms(r).includes(w))).sort((a,b)=>(order==='적합도순'&&rank?scores.get(b).score-scores.get(a).score:0)||Number(open(b))-Number(open(a))||(open(a)?a.until-b.until:b.until-a.until));
    const filter=(label,v,set,choices)=>h('label',null,label,h('select',{value:v,onChange:e=>{set(e.target.value);setLimit(9)}},choices.map(k=>h('option',{key:k},k))));
    function card(r){
      const old=archive.find(n=>n[3]===r.url);
      const keys=[...new Set([...Object.keys(fields).flatMap(f=>hits(r,f)),...r.tags.filter(t=>t.length>1)])];
      const matched=keys.filter(k=>experience.toLowerCase().includes(k.toLowerCase()));
      const goals={인턴:'맡고 싶은 직무와 연결되는 프로젝트에서 본인이 한 일을 정리하세요.',채용:'자격 요건과 전형 일정을 확인하고 직무별 경험을 골라 보세요.',공모전:'참가 자격, 팀 구성, 제출 양식을 원문에서 확인하세요.',교육:'수강 대상과 교육 일정이 학기 계획에 맞는지 확인하세요.',대외활동:'활동 기간과 필수 참석일을 확인하세요.',동아리:'모집 대상과 활동 지역, 정기 모임 일정을 확인하세요.'};
      return h('article',{className:'op-card',key:r.url},h('small',null,r.kind+' · '+r.org+(r.status==='manually_verified'?' · 공식 원문 확인':r.sourceType==='official'?' · 기관 공고':'')),h('h3',null,r.title),h('div',{className:'op-tags'},r.tags.slice(0,4).join(' · ')),h('p',null,h('b',null,open(r)?'접수 가능':'접수 종료'),'　마감 ',h('time',{dateTime:r.due},r.due),r.dueTime?' '+r.dueTime:' · 시간 원문 확인'),rank?h('div',{className:'match'},h('strong',{className:'fit-score'},'적합도 '+scores.get(r).score+'%'),h('div',{className:'fit-evidence','aria-label':'적합도 근거'},scores.get(r).matched.length?scores.get(r).matched.slice(0,3).map(k=>h('span',{key:k},'일치 · '+k)):h('small',null,'일치 키워드 없음')),h('p',null,'보완 포인트 · '+scores.get(r).tip)):old?h(Match,{kind:old[0],experience}):h('div',{className:'match'},h('strong',null,'경험 매칭률 '+(experience.trim()&&keys.length?Math.round(100*matched.length/keys.length)+'%':'—')),h('small',null,matched.length?'일치 키워드 · '+matched.join(', '):experience.trim()?'일치하는 직무 키워드가 아직 없어요.':'내 자료에 경험을 저장하면 비교할 수 있어요.'),h('p',null,'핵심 준비 포인트 · '+(goals[r.kind]||goals.채용))),h('div',{className:'op-actions'},h('a',{href:r.url,target:'_blank',rel:'noreferrer'},'공고 원문'),h('button',{className:'action',onClick:()=>add(r)},'내 지원에 추가')))
    }
    if(compact&&rank){const best=all.filter(open).sort((a,b)=>scores.get(b).score-scores.get(a).score||a.until-b.until).filter(row=>scores.get(row).score>0).slice(0,3);return best.length?h('div',{className:'op-grid'},best.map(card)):h('p',null,'내 자료에 관심 키워드를 추가해 보세요.')}if(compact){
      const ranked=all.filter(open).map(row=>{
        const tokens=[...new Set([...Object.keys(fields).flatMap(f=>hits(row,f)),...row.tags])];
        const score=tokens.filter(k=>k&&experience.toLowerCase().includes(k.toLowerCase())).length;
        return {row,score}
      }).filter(x=>x.score>0).sort((a,b)=>b.score-a.score||a.row.until-b.row.until).slice(0,3);
      return ranked.length?h('div',{className:'op-grid'},ranked.map(x=>card(x.row))):h('p',null,'일치하는 모집 공고가 아직 없어요. 전체 공고에서 관심 직무를 검색해 보세요.')
    }
    return h('div',null,h('article',{className:'browse-tools'},
      h('div',{className:'op-filters browse-line'},roleFilter,
       h('label',null,'공고 검색',h('input',{placeholder:'기업·직무·공고명',value:query,onChange:e=>{setQuery(e.target.value);setLimit(9)}})),
       filter('유형',kind,setKind,['전체','인턴','채용','공모전','대외활동','교육','동아리']),
       filter('분야',field,setField,['전체',...Object.keys(fields)]),filter('정렬',order,setOrder,['적합도순','마감일순'])),
      h('div',{className:'browse-secondary'},
       h('details',{className:'direct-analysis'},h('summary',null,'공고 직접 분석하기'),controls),
       h('button',{onClick:openPreferences},'내 맞춤 기준 설정'),
       h('details',null,h('summary',null,period==='접수 가능'?'접수 상태':period),filter('접수 상태',period,setPeriod,['접수 가능','접수 종료','전체'])))),
    feed.officialSources?.failures?.length?h('p',{className:'muted',role:'status'},'일부 기관의 자동 수집이 제한되어 있습니다. 공식 원문 직접 확인 공고는 별도 표시하며, 접수 여부는 원문에서 확인하세요.'):null,h('div',{className:'results-line'},h('h2',null,'검색 결과 '+shown.length+'건'),h('small',null,'전체 '+all.length+'건 · '+feed.updated.slice(0,10)+' 수집')),h('div',{className:'op-grid'},shown.slice(0,limit).map(card)),shown.length===0&&h('p',null,'선택한 조건에 맞는 공고가 없어요. 분야나 유형을 전체로 바꿔 보세요.'),shown.length>limit&&h('button',{onClick:()=>setLimit(limit+9)},'공고 더 보기'))
  }
}
