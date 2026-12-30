import asyncio
from playwright.async_api import async_playwright
from PIL import Image
# deuxieme passage : couleurs
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    c=await b.new_context(viewport={'width':402,'height':778},device_scale_factor=2,is_mobile=True,has_touch=True,color_scheme='dark',timezone_id='Europe/Zurich')
    pg=await c.new_page(); errs=[]; fails={}; bad={}
    pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('requestfailed',lambda r:fails.__setitem__(r.url[:110],str(r.failure)))
    pg.on('response',lambda r:bad.__setitem__(r.url[:120],r.status) if r.status>=400 else None)
    await pg.goto('https://tobiasbetrisey.github.io/radar-neige/#avalanches')
    async def idle(t=60):
      await pg.wait_for_timeout(1500)
      for i in range(t):
        s=await pg.evaluate("window.AvCarte?(s=>[s.nodes,s.busy,s.wait,s.vis.length,Math.round(s.C.d)])(AvCarte.state()):null")
        if s and i>2 and s[1]+s[2]==0: break
        await pg.wait_for_timeout(1000)
      print(i,s)
    async def shot(n): await pg.screenshot(path=n+'.png')
    await idle(); await pg.evaluate("document.querySelector('.avc').scrollIntoView()"); await shot('a')
    await pg.evaluate("AvCarte.go(2596500,1131500,9000)"); await idle(); await shot('b')
    await pg.click('[data-a=full]'); await pg.click('[data-b=photo]'); await idle(); await shot('c')
    await pg.click('[data-b=hiver]'); await pg.click('[data-m=p]'); await idle(); await shot('d')
    await pg.click('[data-m=r]'); await pg.fill('.avs input','Piz Bernina'); await pg.wait_for_timeout(2500); print(await pg.locator('.avs li').all_inner_texts())
    await pg.locator('.avs li button').first.click(); await pg.wait_for_timeout(3000); await idle(); await pg.wait_for_timeout(3000); print(await pg.locator('.avinf').inner_text()); await shot('e')
    print(errs,fails,bad); await b.close()
asyncio.run(main())
o=Image.new('RGB',(3040,1167),'white')
for i,n in enumerate('abcde'): o.paste(Image.open(n+'.png').convert('RGB').resize((603,1167)),(i*609,0))
o.save('vue.jpg',quality=85)
