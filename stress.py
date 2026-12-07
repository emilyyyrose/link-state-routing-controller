# One writer flaps links while readers issue multi-pair QUERYs.
# Every response must be internally consistent (one generation):
# cost(X->Y) == cost(Y->X) and reachability agrees, and generations never go backwards.
import json, socket, sys, threading, time

port = int(sys.argv[1])

def conn():
    s = socket.create_connection(("127.0.0.1", port))
    return s, s.makefile("rw", encoding="utf-8", newline="\n")

def send(f, msg):
    f.write(json.dumps(msg) + "\n"); f.flush()
    return json.loads(f.readline())

N = 40
nodes = ["R%02d" % i for i in range(N)]
links = []
for i in range(N):
    links.append({"a": nodes[i], "b": nodes[(i + 1) % N], "cost": 1 + i % 7})
    links.append({"a": nodes[i], "b": nodes[(i + 7) % N], "cost": 3 + i % 5})
_, w = conn()
assert send(w, {"id": "init", "type": "INIT", "nodes": nodes, "links": links})["type"] == "ACK"

stop = time.time() + 5
events = [0]
def writer():
    k = 0
    while time.time() < stop:
        l = links[k % len(links)]
        for t in ("LINK_DOWN", "LINK_UP"):
            m = {"id": "e%d" % k, "type": t, "a": l["a"], "b": l["b"]}
            if t == "LINK_UP": m["cost"] = l["cost"]
            r = send(w, m)
            assert r["type"] == "ACK", r
            events[0] += 1
        k += 1

pairs = [(nodes[i], nodes[(i * 13 + 5) % N]) for i in range(N)]
qs = []
for a, b in pairs:
    qs += [{"from": a, "to": b}, {"from": b, "to": a}]
stats = {"responses": 0, "violations": 0, "regressions": 0}
lock = threading.Lock()
def reader():
    _, f = conn(); last = 0
    while time.time() < stop:
        r = send(f, {"id": "q", "type": "QUERY", "queries": qs})
        bad = 0
        for i in range(0, len(r["routes"]), 2):
            x, y = r["routes"][i], r["routes"][i + 1]
            if x["cost"] != y["cost"] or x["reachable"] != y["reachable"]:
                bad += 1
        with lock:
            stats["responses"] += 1
            stats["violations"] += bad
            if r["generation"] < last: stats["regressions"] += 1
        last = r["generation"]

ts = [threading.Thread(target=writer)] + [threading.Thread(target=reader) for _ in range(8)]
for t in ts: t.start()
for t in ts: t.join()
_, f = conn()
gen = send(f, {"id": "s", "type": "SNAPSHOT"})["generation"]
print("routers=%d links=%d topology_events=%d final_generation=%d" % (N, len(links), events[0], gen))
print("QUERY responses=%d (each %d routes) asymmetric_routes=%d generation_regressions=%d"
      % (stats["responses"], len(qs), stats["violations"], stats["regressions"]))
