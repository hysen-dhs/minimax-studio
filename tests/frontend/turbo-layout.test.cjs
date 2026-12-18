const {chromium}=require("playwright-core");
(async()=>{const b=await chromium.launch({channel:"msedge",headless:true});try{
const p=await b.newPage();
await p.goto("http://127.0.0.1:18888/?v=turbo4-1");
for(const [width,height] of [[3840,2160],[2560,1440],[1920,1080],[1366,768]]){
await p.setViewportSize({width,height});
console.log(width,await p.locator("#speed").innerText(),await p.locator("#speed button").last().boundingBox());
if(width===1920)await p.locator("#choices").screenshot({path:"temp/turbo4-options.png"});
}
}finally{await b.close()}})();
