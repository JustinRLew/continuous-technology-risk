"""Exercise the static dashboard and capture a synthetic six-scene walkthrough."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import subprocess
import tempfile
from threading import Thread

from playwright.sync_api import sync_playwright, expect

site=Path("site")
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(site)))
Thread(target=server.serve_forever,daemon=True).start()

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv("CHROME"))
    page=browser.new_page(viewport={"width":1360,"height":960})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    captions=[]

    def capture(caption):
        page.screenshot(path=Path(tmp)/f"scene{len(captions)}.png")
        captions.append(caption)

    rows=page.locator('button.row')
    detail=page.locator('#detail')
    expect(rows).to_have_count(9)
    expect(detail).to_contain_text('EX-42')
    page.screenshot(path=site/'overview.png')
    capture("Five items need action. The exception for auth-api expired yesterday.")
    page.select_option('#filter','Needs action')
    expect(rows).to_have_count(5)
    rows.filter(has_text='gateway').click()
    expect(detail).to_contain_text('17 days')
    capture("Gateway crossed the 14-day patch limit even though its issue date stayed the same.")
    rows.filter(has_text='ops-admin').click()
    expect(detail).to_contain_text('Unknown')
    capture("The access feed lost an observation. Keep this finding open until evidence returns.")
    with page.expect_download() as event:
        page.click('#export')
    assert len(json.loads(event.value.path().read_bytes())['rows'])==5
    page.select_option('#filter','Accepted')
    expect(detail).to_contain_text('EX-57')
    expect(detail).to_contain_text('Fail')
    capture("Clearing still fails. Its approval covers the exposure through December 20.")
    page.select_option('#filter','Versioning')
    expect(detail).to_contain_text('CKV_AWS_21')
    expect(detail).to_contain_text('ledger')
    page.screenshot(path=site/'versioning.png')
    capture("Checkov found versioning disabled on ledger. The source identifies the Terraform resource.")
    page.select_option('#filter','Resolved')
    expect(rows).to_have_count(3)
    rows.filter(has_text='archive').click()
    expect(detail).to_contain_text('Pass')
    capture("Archive now passes the same check. Three prior failures have evidence of recovery.")
    page.set_viewport_size({"width":375,"height":812})
    page.select_option('#filter','All controls')
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    player=browser.new_page(viewport={"width":1360,"height":1060})
    for i,caption in enumerate(captions):
        html=Path(tmp)/"frame.html"
        html.write_text(f"""<!doctype html><meta charset="utf-8"><style>
        body{{margin:0;background:#102f42;color:white;font:600 25px/1.25 Arial,sans-serif}}
        img{{display:block}}div{{height:100px;display:flex;align-items:center;padding:0 36px;gap:28px}}
        b{{color:#b3ddd6;white-space:nowrap}}</style><img src="scene{i}.png">
        <div><b>0{i+1} / 06</b>{caption}</div>""",encoding="utf8")
        player.goto(html.as_uri())
        player.screenshot(path=Path(tmp)/f"frame{i}.png")
    browser.close()
    subprocess.run([os.environ.get("FFMPEG","ffmpeg"),"-loglevel","error","-y","-framerate","1/6",
                    "-i",str(Path(tmp)/"frame%d.png"),"-vf","fps=24","-c:v","libx264",
                    "-crf","16","-pix_fmt","yuv420p","-movflags","+faststart",
                    str(site/"walkthrough.mp4")],check=True)
server.shutdown()
