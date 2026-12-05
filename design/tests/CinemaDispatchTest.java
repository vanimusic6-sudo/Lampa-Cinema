package com.vanimusic.lampa.offline;

/** Dependency-free tests: runnable by javac/java on CI, no Android runtime. */
public final class CinemaDispatchTest {
    private static CinemaDispatch.Request request(String scope,String kind,String value){return new CinemaDispatch.Request(scope,kind,value);}
    private static void check(boolean ok,String label){if(!ok)throw new AssertionError(label);}
    public static void main(String[] args){
        CinemaDispatch q=new CinemaDispatch();
        q.offer(request("A","seek","10"));q.offer(request("A","seek","20"));
        check(q.take("A").script.equals("20")&&!q.hasPending(),"latest seek only");
        q.offer(request("A","action","play"));q.offer(request("A","action","play"));
        check(q.take("A")!=null&&!q.hasPending(),"duplicate tap coalesced");
        q.offer(request("A","query","x"));q.offer(request("B","action","new"));
        check(q.take("B").script.equals("new")&&!q.hasPending(),"new scope discards old");
        q.offer(request("player:1","seek","10"));q.offer(request("player:1","back","close"));q.offer(request("player:1","action","pause"));
        check(q.take("player:1").kind.equals("back")&&!q.hasPending(),"close is terminal and cannot be displaced");
        q.offer(request("player:1","seek","10"));
        check(q.take("player:2")==null,"stale episode rejected");
        for(int i=0;i<25;i++)q.offer(request("A","action",""+i));
        int n=0;CinemaDispatch.Request r;while((r=q.take("A"))!=null){check(Integer.parseInt(r.script)==n+9,"bounded FIFO");n++;}
        check(n==16,"maximum queue size");
        q.offer(request("A","back","exit"));q.offer(request("B","query","fresh"));check(q.take("B").script.equals("fresh"),"old close cannot block new scope");
        q.offer(request("A","action","test"));q.clear();check(!q.hasPending(),"reload clears queue");
        System.out.println("8 CinemaDispatch scenarios passed");
    }
}
