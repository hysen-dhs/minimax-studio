const {chromium}=require('playwright-core'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({channel:'msedge',headless:true});try{
const p=await b.newPage({viewport:{width:1920,height:1080}});
p.setDefaultTimeout(3500);
await p.goto("http://127.0.0.1:18888");
await p.locator('summary').click();
await p.locator('#steps').fill('25');
for(const [mode,n] of [['超极速','4'],['极速','8'],['标准','25']]){
await p.locator('#speed').getByText(mode,{exact:true}).click();
assert.equal(await p.locator('#steps').inputValue(),n);
assert.equal(await p.locator('#steps').isDisabled(),mode!=='标准');
console.log(mode,n)}
}finally{await b.close()}})()
