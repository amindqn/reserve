const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
const browser=await chromium.launch({channel:'chrome',headless:true});
try{
const page=await browser.newPage();
page.setDefaultTimeout(4000);
const url=process.env.URL||'http://127.0.0.1:8101';
const button=name=>page.getByRole('button',{name,exact:true}).first().click();
const fill=(name,value)=>page.locator('[name="'+name+'"]').first().fill(value);
const check=async()=>{for(const width of [1440,390]){await page.setViewportSize({width,height:900});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'layout overflow '+width)}};
await page.goto(url);await check();
await fill('email','admin@example.test');await fill('password','Demo-pass-42');await button('Sign in');
await page.waitForSelector('nav');await check();
assert.equal(await page.getByRole("button",{name:"Complete",exact:true}).count(),0);
await page.getByText(/Complete after/).first().waitFor();
await page.locator('.slots > button').first().click();
await page.locator(':popover-open form button').click();
await page.waitForSelector('aside');await check();
await button('Cancel');await button('Cancel appointment');
await page.locator('.tag.cancelled').first().waitFor();
await page.getByText('Manage',{exact:true}).click();
await page.waitForSelector('[name=minutes]');await check();
await button('Sign out');await page.waitForSelector('.auth');console.log('Browser workflows passed');
}finally{await browser.close()}
})().catch(err=>{console.error(err);process.exit(1)});
