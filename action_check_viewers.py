"""Exercise every installed guide on a phone and desktop with Chromium."""
import argparse
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright
ROOT = Path(__file__).resolve().parent


def viewer_url(key):
    return f"https://oomlout.github.io/oomlout_oobb_part_turret_version_5/parts/{key}/assembly/assembly_instructions.html"


async def check(browser,keys,live):
    context=await browser.new_context(offline=not live)
    page=await context.new_page()
    errors=[]
    page.on("pageerror",lambda err: errors.append(str(err)))
    try:
        for key in keys:
            folder=ROOT/"parts"/key/"assembly"
            path=folder/"assembly_instructions.html"
            url=viewer_url(key) if live else path.as_uri()
            response=await page.goto(url,timeout=60000)
            if live:
                if not response.ok:
                    raise ValueError(f"Guide unavailable at {url}")
                # Chromium may evict large responses from its inspector cache.
                import hashlib
                local=path.read_text(encoding="utf-8").split('<script id="viewer-data" type="application/json">',1)[1].split("</script>",1)[0]
                current=await page.locator("#viewer-data").evaluate("""async tag=>{
                    const bytes=new TextEncoder().encode(tag.textContent);
                    const hash=await crypto.subtle.digest("SHA-256",bytes);
                    return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,"0")).join("");
                }""")
                if current!=hashlib.sha256(local.encode()).hexdigest():
                    raise ValueError(f"Stale guide at {url}")
            for width,height in ((390,844),(1366,768)):
                await page.set_viewport_size(dict(width=width,height=height))
                await page.select_option("#jump","page-01")
                await page.locator("#page").evaluate("e=>e.decode()")
                if await page.evaluate("document.body.scrollWidth>innerWidth"):
                    raise ValueError(f"Viewport overflow {key}")
                await page.select_option("#jump","page-04")
                await page.locator("#page").evaluate("e=>e.decode()")
                if not live:
                    await page.evaluate("""async ()=>{
                    const jump=document.getElementById("jump");
                    for (const option of jump.options) {
                        jump.value=option.value;
                        jump.dispatchEvent(new Event('change'));
                        await document.getElementById('page').decode();
                    }}""")
            for i,target in enumerate((path.with_suffix(".pdf"),folder/"parts.csv")):
                async with page.expect_download() as download:
                    await page.locator("#downloads button").nth(i).click()
                file=await download.value
                if (await file.path()).read_bytes()!=target.read_bytes():
                    raise ValueError(f"Wrong download for {key}")
            if errors:
                raise ValueError(errors)
            print("Verified",key,flush=True)
    finally:
        await context.close()


async def main(**kwargs):
    kwargs.setdefault("live",False)
    kwargs.setdefault("filter","")
    keys=sorted(p.parent.parent.name for p in (ROOT/"parts").glob("*/assembly/assembly_manifest.json") if kwargs["filter"] in p.parent.parent.name)
    if not keys:
        raise ValueError("No matching guides")
    async with async_playwright() as api:
        browser=await api.chromium.launch()
        try:
            await asyncio.gather(*(check(browser,keys[i::3],kwargs["live"]) for i in range(3)))
        finally:
            await browser.close()
    print("Verified",len(keys),"guides")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--filter",default="")
    asyncio.run(main(**vars(parser.parse_args())))
