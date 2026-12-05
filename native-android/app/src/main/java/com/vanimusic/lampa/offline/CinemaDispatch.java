package com.vanimusic.lampa.offline;

import java.util.ArrayDeque;

/** Serialized commands addressed to the screen that issued them. */
final class CinemaDispatch {
    static final class Request {
        final String scope, kind, script;
        Request(String scope, String kind, String script) {
            this.scope=scope; this.kind=kind; this.script=script;
        }
    }
    private final ArrayDeque<Request> pending=new ArrayDeque<>();
    void offer(Request request) {
        pending.removeIf(item -> !item.scope.equals(request.scope));
        if ("back".equals(request.kind)) {
            pending.clear();
            pending.addFirst(request);
            return;
        }
        if(pending.stream().anyMatch(item->item.scope.equals(request.scope)&&"back".equals(item.kind))) return;
        if ("query".equals(request.kind)||"seek".equals(request.kind))
            pending.removeIf(item->item.kind.equals(request.kind)&&item.scope.equals(request.scope));
        if(pending.stream().anyMatch(item->item.scope.equals(request.scope)&&item.kind.equals(request.kind)&&item.script.equals(request.script))) return;
        if(pending.size()>=16) pending.removeFirst();
        pending.addLast(request);
    }
    Request take(String scope) {
        while(!pending.isEmpty()){
            Request next=pending.removeFirst();
            if(next.scope.equals(scope))return next;
        }
        return null;
    }
    boolean hasPending(){return !pending.isEmpty();}
    void clear(){pending.clear();}
}
