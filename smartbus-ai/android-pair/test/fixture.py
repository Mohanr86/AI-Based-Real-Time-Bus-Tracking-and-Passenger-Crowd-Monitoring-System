"""Install a deterministic network reader only in the disposable CI passenger copy."""
from pathlib import Path

path=Path("/tmp/pair-client/MtcWatch.java")
source=path.read_text()
start=source.index("    private static Reader open(")
end=source.index("    // Resolve",start)
path.write_text(source[:start]+r'''
    private static int polls;
    private static Reader open(String path) throws IOException {
        if(path.startsWith("data/"))
            return new StringReader("{\"115\":{\"d\":[{\"s\":[[\"a\",\"Island Ground\",13.07777,80.28201],[\"b\",\"High Court\",13.0848,80.2833]]}]}}");
        long now=System.currentTimeMillis()/1000;
        int eta=polls++==0?330:290;
        String position=polls>=4?"13.0848,80.2833":polls==3?"13.082,80.2828":"13.07777,80.28201";
        if(polls>=4)eta=0;
        return new StringReader("{\"fmt\":2,\"t\":"+now+",\"v\":[[\"A111\",\"115\",13,80,0,"+now+",\"\",[0,40]],[\"T222\",\"115\","+position+",0,"+now+",\"\",[1,"+eta+"]]]}");
    }
''' +source[end:])
