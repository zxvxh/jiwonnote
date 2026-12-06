const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const {execFileSync}=require("node:child_process");
execFileSync("python3",["qa/make-document-fixtures.py"]);
(async()=>{const browser=await chromium.launch({headless:true});try{
 const html=fs.readFileSync("index.html","utf8");
 const ex=(a,b)=>{const i=html.indexOf(a),j=html.indexOf(b,i);assert.ok(i>=0&&j>i);return html.slice(i,j)};
 const code=ex("const skillsMap","function fit")+ex("function eg(","function bo(")+ex("function importNorm","function NoticeSchedule")+ex("function parseNotice(","function LinkImport");
 const page=await browser.newPage();await page.goto(process.env.QA_URL||"http://127.0.0.1:4173/");
 await page.waitForFunction(()=>typeof window.jiwonReadFile==="function");
 const cases=[
 ["engineering.docx",{org:"가상 모터기업",title:"2027년 동계 인턴 모집",track:"인버터 개발"}],
 ["culture.hwpx",{org:"가상 문화재단",title:"청년 문화기획 공모전",track:"문화기획"}],
 ["finance.eml",{org:"가상 금융사",title:"재무 인턴",meeting:"2027-01-15T14:00"}],
 ["design.txt",{org:"가상 디자인협회",title:"시각디자인"}]];
 for(const [filename,expected] of cases){const bytes=[...fs.readFileSync("qa/fixtures/"+filename)];
 const actual=await page.evaluate(async ({filename,bytes,code})=>{const file=new File([Uint8Array.from(bytes)],filename);const parse=new Function(code+";return parseNotice;")();const raw=await window.jiwonReadFile(file);return window.jiwonParseDetails(raw,()=>({...parse(raw).fields}))},{filename,bytes,code});
 for(const [k,v] of Object.entries(expected))assert.equal(actual[k],v,filename+" "+k);console.log("PASS file "+filename)}
 const bad=await page.evaluate(async bytes=>{try{await window.jiwonReadFile(new File([Uint8Array.from(bytes)],"empty.docx"));return false}catch{return true}},[...fs.readFileSync("qa/fixtures/empty.docx")]);assert.ok(bad,"corrupt document is rejected");console.log("PASS corrupt file rejected");
 }finally{await browser.close()}})().catch(err=>{console.error(err);process.exitCode=1});
