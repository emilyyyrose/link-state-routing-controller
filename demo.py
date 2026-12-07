import json, socket, sys

def conn(port):
    s = socket.create_connection(("127.0.0.1", port))
    return s, s.makefile("rw", encoding="utf-8", newline="\n")

def send(f, msg, show=True):
    line = json.dumps(msg, separators=(",", ":"))
    f.write(line + "\n"); f.flush()
    resp = f.readline().strip()
    if show:
        print("> " + line)
        print("< " + resp)
        print()
    return json.loads(resp)

port = int(sys.argv[1])
s, f = conn(port)
send(f, {"id": "q0", "type": "QUERY", "queries": [{"from": "A", "to": "D"}]})
send(f, {"id": "e1", "type": "INIT",
         "nodes": ["A", "B", "C", "D", "E", "F"],
         "links": [{"a": "A", "b": "B", "cost": 1}, {"a": "A", "b": "C", "cost": 4},
                   {"a": "B", "b": "C", "cost": 2}, {"a": "B", "b": "D", "cost": 5},
                   {"a": "C", "b": "D", "cost": 1}, {"a": "D", "b": "E", "cost": 3}]})
send(f, {"id": "q1", "type": "QUERY", "queries": [{"from": "A", "to": "D"}, {"from": "A", "to": "E"}, {"from": "A", "to": "F"}, {"from": "A", "to": "A"}]})
send(f, {"id": "e2", "type": "LINK_DOWN", "a": "B", "b": "C"})
send(f, {"id": "q2", "type": "QUERY", "queries": [{"from": "A", "to": "D"}, {"from": "A", "to": "C"}]})
send(f, {"id": "e3", "type": "LINK_UP", "a": "B", "b": "C", "cost": 3})
send(f, {"id": "q3", "type": "QUERY", "queries": [{"from": "A", "to": "C"}]})
send(f, {"id": "e4", "type": "LINK_DOWN", "a": "D", "b": "E"})
send(f, {"id": "q4", "type": "QUERY", "queries": [{"from": "A", "to": "E"}, {"from": "E", "to": "A"}]})
send(f, {"id": "bad1", "type": "INIT", "nodes": ["X"], "links": []})
send(f, {"id": "bad2", "type": "LINK_UP", "a": "A", "b": "E", "cost": 2})
send(f, {"id": "bad3", "type": "LINK_UP", "a": "A", "b": "B", "cost": 0})
send(f, {"id": "q5", "type": "QUERY", "queries": [{"from": "A", "to": "Z"}]})
snap = send(f, {"id": "s1", "type": "SNAPSHOT"}, show=False)
print("SNAPSHOT generation=%d table A: %s" % (snap["generation"], json.dumps(snap["tables"]["A"], separators=(",", ":"))))
