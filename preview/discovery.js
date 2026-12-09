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
  // Only explicitly scoped (or unverified campus-specific) notices need a school.
  function schoolOf(row){
    if(row.audience==="public")return "";
    if(row.school)return row.school;
    try{const host=new URL(row.url).hostname;if(host==="jbnu.ac.kr"||host.endsWith(".jbnu.ac.kr"))return "전북대학교"}catch{}
    return "";
  }
  function schoolKey(name){return String(name||"").trim().replace(/\s+/g,"").replace(/대학교$|대학$|대$/,"").toLowerCase()}
  function accessible(row,school){const campus=schoolOf(row);return !campus||Boolean(schoolKey(school)&&schoolKey(campus)===schoolKey(school))}
  return function Explorer({archive,experience="",add,rank,controls,roleFilter,interestSkills=[],interestControl,school="",schoolControl,demo=false,openPreferences,compact=false}){
    const [feed,setFeed]=React.useState(window.jiwonSeed);
    const [query,setQuery]=React.useState(''),[kind,setKind]=React.useState('전체'),[field,setField]=React.useState('전체'),[period,setPeriod]=React.useState('접수 가능'),[limit,setLimit]=React.useState(9);
    React.useEffect(()=>{const controller=new AbortController();fetch('./opportunities.json',{cache:'no-cache',signal:controller.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(v=>{if(v.items?.length&&String(v.updated||'')>=String(feed.updated||''))setFeed(v)}).catch(()=>{});return()=>controller.abort()},[]);
    const [order,setOrder]=React.useState('마감일순'),[scope,setScope]=React.useState('전체 공고'),[onlyInterest,setOnlyInterest]=React.useState(false);
    React.useEffect(()=>{setScope('전체 공고');setLimit(9)},[school]);
    const all=combine(feed.items,archive).filter(row=>accessible(row,school)),now=Date.now(),open=r=>r.until>=now;
    const scores=new Map(all.map(row=>[row,rank?rank(row,experience):null]));
    const compare=(a,b)=>Number(!!scores.get(b)?.roleMatch)-Number(!!scores.get(a)?.roleMatch)||(scores.get(b)?.matched.length||0)-(scores.get(a)?.matched.length||0);
    const related=r=>Boolean(scores.get(r)?.roleMatch||scores.get(r)?.matched.length);const relatedCount=all.filter(r=>open(r)&&related(r)).length;const openCount=all.filter(open).length;
    const shown=all.filter(r=>(!onlyInterest||!rank||related(r))&&(scope!=='내 학교 공고'||!school||Boolean(schoolOf(r)))&&(period==='전체'||open(r)===(period==='접수 가능'))&&(kind==='전체'||r.kind===kind)&&(field==='전체'||hits(r,field).length)&&query.trim().toLowerCase().split(/\s+/).every(w=>terms(r).includes(w))).sort((a,b)=>(order==='관심 분야 관련순'&&rank?compare(a,b):0)||Number(open(b))-Number(open(a))||(open(a)?a.until-b.until:b.until-a.until));
    const filter=(label,v,set,choices)=>h('label',null,label,h('select',{value:v,onChange:e=>{set(e.target.value);setLimit(9)}},choices.map(k=>h('option',{key:k},k))));
    function card(r){
      const meta=r.kind+' · '+r.org+(schoolOf(r)?' · 학교 공고':'')+(r.status==='manually_verified'?' · 공식 원문 확인':r.sourceType==='official'?' · 기관 공고':'');
      const tags=(r.tags||[]).filter(t=>t&&t.trim()!=='전체').slice(0,4).join(' · ');
      const score=scores.get(r),related=rank&&score&&(score.roleMatch||score.matched.length);
      const evidence=related?[score.roleMatch?'희망 직무 · '+score.role:'',...score.matched.slice(0,4).map(k=>'일치 · '+k)].filter(Boolean).join(' / '):'';
      const dateText=r.due+(r.dueTime?' '+r.dueTime:' · 시간 원문 확인');
      return h('article',{className:'op-card'+(rank?' op-card-personalized':''),key:r.url},
        h('small',{className:'op-meta',title:meta},meta),
        h('h3',{className:'op-title',title:r.title},r.title),
        h('div',{className:'op-tags',title:tags||undefined,'aria-hidden':tags?undefined:true},tags),
        h('div',{className:'op-deadline'},h('b',{className:'op-status','data-open':open(r)},open(r)?'접수 가능':'접수 종료'),h('div',{className:'op-deadline-date',title:dateText},'마감 ',h('time',{dateTime:r.due},r.due),r.dueTime?' '+r.dueTime:' · 시간 원문 확인')),
        rank?h('div',{className:'op-match-slot'+(related?' match':' op-match-empty'),'aria-hidden':related?undefined:true},related?h(React.Fragment,null,h('strong',null,'관심 정보와 관련 있음'),h('small',{className:'op-match-evidence','aria-label':'일치 키워드',title:evidence},evidence),h('small',{className:'op-match-note'},'공고 제목·태그 기준 · 자격은 원문 확인')):null):null,
        h('div',{className:'op-actions'},h('a',{href:r.url,target:'_blank',rel:'noreferrer'},'공고 원문'),h('button',{className:'action',onClick:()=>add(r)},'내 지원에 추가')))
    }
    if(compact){const candidates=all.filter(open);const best=(rank?candidates.filter(row=>scores.get(row).roleMatch||scores.get(row).matched.length).sort((a,b)=>compare(a,b)||a.until-b.until):candidates.sort((a,b)=>a.until-b.until)).slice(0,3);return h('div',null,demo?h('small',null,'예시 프로필 기준 · 데모 공간'):null,best.length?h('div',{className:'op-grid'},best.map(card)):h('p',null,'현재 표시할 공고가 없어요. 공고 찾기에서 검색해 보세요.'))}
    return h('div',null,h('article',{className:'browse-tools'},
      demo?h('p',{role:'status'},'데모 공간 · 아래 관심 정보는 가상 예시입니다.'):null,!rank?h('p',null,'관심 분야를 설정하지 않아 전체 공개 공고를 마감일순으로 보여드려요.'):h('p',null,'저장한 관심 직무와 경험에서 일치하는 키워드만 표시해요. 합격 가능성이나 자격 판정이 아닙니다.'),h('details',{className:'interest-quick',open:undefined},h('summary',null,interestSkills.length?'관심 키워드 '+interestSkills.length+'개 설정됨 · 수정하기':'관심 키워드 2개만 골라 나에게 맞는 공고 찾기'),h('p',null,'접수 가능한 '+openCount+'건 중 저장한 관심 정보와 관련된 공고 '+relatedCount+'건. 제목과 태그 기준으로 비교해요.'),interestControl,h('button',{type:'button',className:'action',disabled:!rank,onClick:()=>{setOnlyInterest(true);setOrder('관심 분야 관련순');setPeriod('접수 가능');setQuery('');setKind('전체');setField('전체');setScope('전체 공고');setLimit(9)}},'관심 공고만 보기'),h('button',{type:'button',onClick:openPreferences},'내 프로필·자료 더 설정하기')),onlyInterest&&rank?h('div',{className:'results-line'},h('strong',null,'관심 공고만 표시 중'),h('button',{type:'button',onClick:()=>{setOnlyInterest(false);setOrder('마감일순');setLimit(9)}},'전체 공고 보기')):null,h('div',{className:'op-filters browse-line'},roleFilter,
       h('label',null,'공고 검색',h('input',{placeholder:'기업·직무·공고명',value:query,onChange:e=>{setQuery(e.target.value);setLimit(9)}})),
       filter('유형',kind,setKind,['전체','인턴','채용','공모전','대외활동','교육','동아리']),
       filter('분야',field,setField,['전체',...Object.keys(fields)]),filter('정렬',rank?order:'마감일순',setOrder,rank?['마감일순','관심 분야 관련순']:['마감일순'])),
      h('div',{className:'browse-secondary'},
       h('details',{className:'direct-analysis'},h('summary',null,'공고 직접 분석하기'),controls),
       h('button',{onClick:openPreferences},'내 관심 정보 설정'),h('details',null,h('summary',null,school?'소속 학교 · '+school:'소속 학교 설정 (선택)'),schoolControl,school?h('small',null,all.some(r=>schoolOf(r))?'저장한 학교의 수집 공고를 포함합니다.':'현재 저장한 학교의 수집 공고가 없습니다. 링크를 직접 등록할 수 있어요.'):null,school?filter('공고 범위',scope,setScope,['전체 공고','내 학교 공고']):null),
       h('details',null,h('summary',null,period==='접수 가능'?'접수 상태':period),filter('접수 상태',period,setPeriod,['접수 가능','접수 종료','전체'])))),
    feed.officialSources?.failures?.length?h('p',{className:'muted',role:'status'},'일부 기관의 자동 수집이 제한되어 있습니다. 공식 원문 직접 확인 공고는 별도 표시하며, 접수 여부는 원문에서 확인하세요.'):null,h('div',{className:'results-line'},h('h2',null,'검색 결과 '+shown.length+'건'),h('small',null,'전체 '+all.length+'건 · '+feed.updated.slice(0,10)+' 수집')),h('div',{className:'op-grid'},shown.slice(0,limit).map(card)),shown.length===0&&h('p',null,'선택한 조건에 맞는 공고가 없어요. 분야나 유형을 전체로 바꿔 보세요.'),shown.length>limit&&h('button',{onClick:()=>setLimit(limit+9)},'공고 더 보기'))
  }
}
