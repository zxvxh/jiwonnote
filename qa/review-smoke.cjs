const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const url = process.env.QA_URL || 'http://127.0.0.1:4173/';
(async () => {
 const browser = await chromium.launch({headless:true});
 fs.mkdirSync('qa-artifacts',{recursive:true});
 try {
 for (const [name,viewport] of [['desktop',{width:1440,height:900}],['mobile',{width:375,height:812}]]) {
  const context = await browser.newContext({viewport,timezoneId:'Asia/Seoul',acceptDownloads:true});
  const page = await context.newPage();
  const errors=[];
  page.on('pageerror',error=>errors.push(String(error)));
  await page.goto(url,{waitUntil:'domcontentloaded'});
  const guide=page.getByRole('dialog',{name:'지원노트 사용 방법'});
  await guide.waitFor();
  for(let step=1;step<=5;step++){
   assert.ok((await guide.innerText()).includes(step+' / 5'),'guide progress '+step);
   await guide.getByRole('button',{name:step===5?'시작하기':'다음',exact:true}).click();
  }
  await guide.waitFor({state:'hidden'});
  await page.reload({waitUntil:'domcontentloaded'});
  await page.getByRole('button',{name:'사용 방법',exact:true}).waitFor();
  assert.equal(await guide.count(),0,'guide dismissed on reload');
  await page.getByRole('button',{name:'사용 방법',exact:true}).click();
  await guide.waitFor();
  await guide.getByRole('button',{name:'건너뛰기',exact:true}).click();
  await guide.waitFor({state:'hidden'});
  assert.equal(await page.locator('.jn nav button svg.navmark').count(),6,'six SVG menu icons');
  await page.locator('.jn aside nav').getByRole('button',{name:'공고 찾기',exact:true}).click();
  await page.getByRole('button',{name:'지원노트 홈으로 이동'}).click();
  assert.equal(await page.locator('.jn aside nav button[aria-current="page"]').innerText(),'지원 현황');
  await page.locator('.page-description').waitFor();
  await page.getByRole('button',{name:'직접 입력',exact:true}).click();
  await page.getByRole('dialog',{name:'지원 기록 편집'}).waitFor();
  await page.getByRole('dialog',{name:'지원 기록 편집'}).getByRole('button',{name:'닫기',exact:true}).click();
  const quick=page.getByRole('textbox',{name:'빠른 공고 또는 메일 입력'});
  await quick.waitFor();
  const kpi=await page.locator('.summary-grid > div').first().locator('strong').innerText();
  const count=await page.locator('.pipeline .panel-title small b').innerText();
  assert.equal(parseInt(kpi),parseInt(count),'active count equals pipeline');
  const width=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth}));
  assert.ok(width.scroll<=width.client+1,JSON.stringify(width));
  await page.screenshot({path:'qa-artifacts/'+name+'-today.png',fullPage:true});
  await page.getByRole('button',{name:'내 기록 시작'}).click();
  await page.locator('.mode-strip b').filter({hasText:'내 기록'}).waitFor();
  await quick.fill('기업명: 가상 테스트 기업\n공고명: 데이터 분석 인턴\n접수 마감: 2027-01-09 18:00');
  await page.getByRole('button',{name:'바로 분석',exact:true}).click();
  await page.getByRole('button',{name:'내용 확인'}).click();
  const drawer=page.getByRole('dialog',{name:'지원 기록 편집'});
  await drawer.waitFor();
  await drawer.getByRole('button',{name:'저장',exact:true}).click();
  await page.getByRole('button',{name:'단계별 보기',exact:true}).waitFor();
  await page.getByRole('button',{name:'목록 보기',exact:true}).click();
  await page.locator('.jn-row').filter({hasText:'데이터 분석 인턴'}).first().waitFor();
  await page.getByRole('button',{name:'단계별 보기',exact:true}).click();
  await page.screenshot({path:'qa-artifacts/'+name+'-board.png',fullPage:true});
  await page.getByText('데이터 백업 및 복원',{exact:true}).click();
  const downloadPromise=page.waitForEvent('download');
  await page.getByRole('button',{name:'JSON 전체 백업 내보내기'}).click();
  const download=await downloadPromise;
  const backup=await download.path();
  const saved=JSON.parse(fs.readFileSync(backup,'utf8'));
  assert.equal(saved.format,'jiwonnote-workspace-v1');
  assert.equal(saved.space,'personal');
  assert.equal(saved.data.entries.length,1);
  await page.reload({waitUntil:'domcontentloaded'});
  await page.locator('.mode-strip b').filter({hasText:'내 기록'}).waitFor();
  await page.getByRole('button',{name:'지원 관리',exact:true}).click();
  await page.locator('.jn-row').filter({hasText:'데이터 분석 인턴'}).first().waitFor();
  assert.deepEqual(errors,[]);
  await context.close();
  console.log(name+' smoke passed');
 }
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
