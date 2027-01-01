from playwright.sync_api import sync_playwright
from pathlib import Path
import base64
frames=Path('/tmp/sbframes')
frames.mkdir(exist_ok=True)
src=Path('/tmp/sbdemo')
steps=[
('Search for 21G','Enter the bus number or search by boarding stop and destination.'),
('Pick a direction','Choose the service from Island Ground toward Kilambakkam.'),
('Check the route','Review the stops and tap Choose live bus.'),
('Select T222','Compare vehicle IDs, last reported locations and next stops.'),
('Set your stop','Select Secretariat as your destination.'),
('Follow the bus','Confirm the trip to start background tracking.'),
('On the way','The marker follows the bus. Each stop shows its ETA when available.'),
('You’ve arrived','SmartBus sends an Android notification and stops tracking at Secretariat.')]
with sync_playwright() as p:
 b=p.chromium.launch(args=['--no-sandbox'])
 page=b.new_page(viewport={'width':1200,'height':1350})
 page.set_content("""<style>
 *{box-sizing:border-box}body{margin:0;color:white;font:32px Arial;background:linear-gradient(125deg,#081935,#12346b);padding:86px 52px}
 img{position:absolute;top:75px;right:58px;width:540px;height:1200px;border-radius:40px;box-shadow:0 0 0 10px #070f23,0 0 0 13px #54709b,0 32px 75px #020819aa}
 header{font-weight:700;font-size:45px;letter-spacing:-1px}header span{color:#ffcc48}
 .label{font-size:22px;color:#a3c7ff;letter-spacing:3px;margin-top:18px}
 main{position:absolute;top:345px;left:52px;width:483px}
 #k{color:#ffcf59;font:bold 25px Arial;letter-spacing:3px}
 h1{font-size:70px;line-height:1.03;letter-spacing:-2px;margin:26px 0}
 p{color:#d3e5ff;line-height:1.36;font-size:33px;margin:0}
 .track{display:flex;gap:9px;margin-top:44px}i{height:8px;width:49px;border-radius:5px;background:#375888}i.on{background:#ffcc48}
 footer{position:absolute;bottom:95px;font-size:26px;line-height:1.5;color:#d3e5ff}
 strong{display:inline-block;color:#091d3c;background:#62e1c8;padding:7px 18px;border-radius:12px;margin-bottom:12px}
 </style><header>Smart<span>Bus</span> 5.3</header><div class="label">CHENNAI &nbsp; / &nbsp; ANDROID 15</div>
 <main><div id="k"></div><h1></h1><p></p><div class="track"></div></main>
 <footer><strong>21G &nbsp; · &nbsp; Island Ground → Secretariat</strong><br>Emulator walkthrough<br>Simulated GPS · Accelerated trip</footer><img>""")
 concat=[]
 for n,f in enumerate(sorted(src.glob('*.png'))):
  step=min(int(f.name[:2])-1,6) if not f.name.startswith('09') else 7
  title,desc=steps[step]
  uri='data:image/png;base64,'+base64.b64encode(f.read_bytes()).decode()
  page.evaluate("""async ([i,title,desc,url])=>{
   document.querySelector('#k').textContent='STEP 0'+(i+1)+' / 08'
   document.querySelector('h1').textContent=title;document.querySelector('p').textContent=desc;
   document.querySelector('.track').innerHTML=Array.from({length:8},(_,j)=>'<i class="'+(j<=i?'on':'')+'"></i>').join('')
   const img=document.querySelector('img');img.src=url;await img.decode()}""",[step,title,desc,uri])
  dest=frames/f'{n:03}.png'
  page.screenshot(path=str(dest))
  dur=3.3 if step<6 else (4.5 if step==7 else 0.48)
  concat.append(f"file '{dest}'\nduration {dur}\n")
 (frames/'list').write_text(''.join(concat)+f"file '{dest}'\n")
 b.close()
