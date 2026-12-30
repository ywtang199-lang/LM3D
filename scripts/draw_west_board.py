"""Draw the classroom teaching surface at reading distance using local fonts."""
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path(__file__).resolve().parents[1]/".cache/campus/v45/board.png"
out.parent.mkdir(exist_ok=True,parents=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    data = browser.new_page().evaluate("""() => {
      const c=document.createElement('canvas');
      c.width=3072; c.height=1024;
      const g=c.getContext('2d');
      function rect(x,y,w,h,color){g.fillStyle=color;g.fillRect(x,y,w,h)}
      function text(x,y,str,size,color='#e3e9d9',font='KaiTi'){
        g.font=size+'px '+font+', Microsoft YaHei, sans-serif';
        g.fillStyle=color; g.fillText(str,x,y);
      }
      rect(0,0,3072,1024,'#234c40');
      rect(900,35,1272,954,'#202c33');
      rect(926,61,1220,902,'#d5dedc');
      rect(926,61,1220,154,'#284760');
      text(1004,162,'高二  ·  晚自习',66,'#f2f6f5','Microsoft YaHei');
      const tasks=[['19:00','数学　解析几何练习'],['20:00','语文　复习文言文'],['21:00','英语　听力训练']];
      tasks.forEach(([t,s],i)=>{
        const y=364+i*212;
        text(1004,y,t,54,'#426679','Microsoft YaHei');
        text(1260,y,s,56,'#243e4a','Microsoft YaHei');
        rect(1004,y+70,1056,3,'#b1c2c4');
      });
      text(92,190,'数学 · 解析几何',78,'#f6de94');
      text(92,405,'课本  P124',72);
      text(92,552,'完成第 1—6 题',75);
      text(92,815,'晚自习保持安静',68);
      text(2270,190,'语文 · 文言文',78,'#f6de94');
      text(2270,415,'背诵《劝学》',76);
      text(2270,690,'英语听力',74,'#f6de94');
      text(2270,833,'21:00 开始',70);
      return c.toDataURL().split(',')[1];
    }""")
    out.write_bytes(base64.b64decode(data))
    browser.close()
