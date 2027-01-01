"""Record the UI of the disposable passenger package on the CI emulator."""
from pathlib import Path
exec(Path("android-pair/test/emulator.py").read_text().split("rider = ")[0])
out=Path("/tmp/demo")
out.mkdir(exist_ok=True)
def snap(name):
    time.sleep(.7)
    (out/(name+".png")).write_bytes(subprocess.check_output(["adb","exec-out","screencap","-p"]))
def step(pattern,name):
    item=find(pattern)
    snap(name)
    click(item)
    time.sleep(1)

adb("install","-g","/tmp/passenger.apk")
shell("input","keyevent","KEYCODE_WAKEUP")
shell("wm","dismiss-keyguard")
shell("settings","put","secure","show_ime_with_hard_keyboard","0")
shell("settings","put","system","screen_off_timeout","300000")
launch("org.smartbus.chennai.passenger")
tap("^Bus number$")
shell("input","text","21G")
if "mInputShown=true" in shell("dumpsys","input_method"):
    shell("input","keyevent","4")
step("Search Chennai MTC","01-search")
step("Island Ground","02-direction")
step("Choose live bus","03-map")
step("T222","04-vehicle")
step("6. Secretariat","05-destination")
step("(?i)^Follow bus$","06-confirm")
snap("07-start")
for i in range(28):
    snap("08-frame%02d"%i)
    time.sleep(.28)
note("Destination reached",15)
shell("cmd","statusbar","expand-notifications")
time.sleep(1)
snap("09-alert")
