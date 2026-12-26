"""Turn an animated page into a 1080x1920 video. The page is 540x960 CSS px and exposes seek(seconds)."""
import json, pathlib, subprocess, tempfile

FPS = 30
NODE = """
const {chromium}=require('playwright');const fs=require('fs');const [,,html,dir,times]=process.argv;
(async()=>{const T=JSON.parse(fs.readFileSync(times)),N=Math.min(3,T.length);
await Promise.all([...Array(N).keys()].map(async w=>{const b=await chromium.launch();
const p=await b.newPage({viewport:{width:540,height:960},deviceScaleFactor:2});
await p.goto('file://'+html);await p.evaluate(()=>document.fonts.ready);
for(let i=w;i<T.length;i+=N){await p.evaluate(t=>seek(t),T[i]);
 await p.screenshot({path:dir+'/'+String(i).padStart(5,'0')+'.jpg',type:'jpeg',quality:95});}
await b.close()}))})().catch(e=>{console.error(e);process.exit(1)});
"""


def shoot(html, times, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / "p.html").write_text(html); (td / "t.json").write_text(json.dumps(times)); (td / "s.js").write_text(NODE)
        subprocess.run(["node", td / "s.js", td / "p.html", folder.resolve(), td / "t.json"], check=True)


def film(html, total, out):
    """Render `total` seconds of the page to `out` (H.264, 30 fps, silent audio track so every app accepts it)."""
    with tempfile.TemporaryDirectory() as td:
        shoot(html, [i / FPS for i in range(round(total * FPS))], pathlib.Path(td))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{td}/%05d.jpg", "-f", "lavfi", "-i",
                        "anullsrc=r=48000:cl=stereo", "-shortest", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                        "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-colorspace", "bt709", "-color_primaries", "bt709",
                        "-color_trc", "bt709", "-c:a", "aac", "-movflags", "+faststart", out], check=True)
