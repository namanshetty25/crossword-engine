/* Optional browser smoke test. Run from repository root after installing playwright-core. */
const {chromium} = require(require.resolve("playwright-core",{paths:[process.cwd()+"/cache/browser",process.cwd()]}));
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const fs = require("node:fs");

(async()=>{
  const browser = await chromium.launch({channel:"chrome",headless:true});
  try{
    for (const width of [1260,390]) {
      const phone=width<600;
      const page=await browser.newPage({viewport:{width,height:860},isMobile:phone,hasTouch:phone});
      const errors=[];
      page.on("pageerror",e=>errors.push(e.message));
      await page.goto(pathToFileURL(process.cwd()+"/Play.html").href);
      page.setDefaultTimeout(4000);
      const click=async loc=>phone?loc.tap():loc.click();
      const log=JSON.parse(fs.readFileSync("output/improvement_log.json","utf8"));
      await click(page.locator("#learn"));
      for(const [i,round] of log.entries()){
        await click(page.locator("#rounds button").nth(i));
        assert.equal(await page.locator("#observed").textContent(),round.after.observations+" attempts so far");
        assert.deepEqual(await page.locator("#predictions span").allTextContents(),Object.values(round.solved).map(String));
        assert.deepEqual(await page.locator("#predictions td:last-child").allTextContents(),Object.values(round.forecasts_after).map(item=>item.mean.toFixed(2)));
        assert.equal(await page.locator(".headline").count(),round.mix[0]);
        assert(await page.locator("#training").evaluate(el=>el.scrollWidth<=el.clientWidth));
        if(!i&&process.env.PREVIEW)await page.screenshot({path:"cache/learning-"+width+".png"});
      }
      await click(page.locator("#done"));
      for(let i=0;i<3;i++){
        const entry=JSON.parse(fs.readFileSync("output/final-"+(i+1)+".json","utf8"));
        await click(page.locator("nav button").nth(i));
        await click(page.locator(".clue").first());
        await page.keyboard.type("Z");
        await page.keyboard.press("Backspace");
        await click(page.locator("#review"));
        for(const run of entry.plays){
          await page.selectOption("#persona",run.persona);
          assert.equal(await page.locator("#track button").count(),run.attempts.length);
          for(const [j,a] of run.attempts.entries()){
            if(j)await click(page.locator("#next"));
            assert.equal(await page.locator("#guess").textContent(),a.guess||"No guess");
          }
          if(run.attempts.length>1)await click(page.locator("#prev"));
        }
        if(!i){
          await click(page.locator("#rescue"));
          assert.match(await page.locator("#why").textContent(),/unlocked/);
          assert(await page.locator("#replay").evaluate(el=>el.scrollWidth<=el.clientWidth));
          if(process.env.PREVIEW)await page.screenshot({path:"cache/replay-"+width+".png"});
        }
        await click(page.locator("#close"));
        assert.equal(await page.locator("#progress").textContent(),"0 of 8 filled");
        for(let j=0;j<8;j++)await click(page.locator("#reveal"));
        await click(page.locator("#check"));
        assert.match(await page.locator("#status").textContent(),/^8 of 8 correct/);
        page.once("dialog",d=>d.accept());
        await click(page.locator("#clear"));
        assert.equal(await page.locator("#progress").textContent(),"0 of 8 filled");
        assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
      }
      assert.deepEqual(errors,[]);
      console.log("Passed",width);
      await page.close();
    }
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
