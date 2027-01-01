"""Only the disposable recording build accepts a preselected bus and stop."""
from pathlib import Path
p=Path('MainActivity.java')
s=p.read_text().replace('        home();','''        home();
        Intent pick=getIntent();
        if(pick.hasExtra("bus")){
            String bus=pick.getStringExtra("bus");
            Intent watch=new Intent(this,MtcWatch.class).putExtra("vehicle",bus)
                .putExtra("label",pick.getStringExtra("number")+" · "+bus)
                .putExtra("code",pick.getStringExtra("code"))
                .putExtra("key",Chennai.key(pick.getStringExtra("stop")))
                .putExtra("lat",Double.parseDouble(pick.getStringExtra("lat")))
                .putExtra("lon",Double.parseDouble(pick.getStringExtra("lon")))
                .putExtra("index",pick.getIntExtra("index",-1));
            requestWatch(watch);
        }''',1)
p.write_text(s)
