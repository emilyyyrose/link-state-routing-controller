# Link-State Routing Controller

A centralized link-state routing controller that serves forwarding tables over a line-delimited JSON protocol on TCP. Clients send topology events (`INIT`, `LINK_DOWN`, `LINK_UP`). For each event, the controller runs Dijkstra from every router, turns each shortest-path tree into a first-hop forwarding table, and publishes the full set as one immutable, numbered snapshot (a *generation*). Clients can ask for routes (`QUERY`) or dump every table (`SNAPSHOT`) at any time from any connection. Every answer comes from a single generation, so a client never sees routes from before an event mixed with routes from after it.

## What I built vs. what was provided

This was a Network Fundamentals course project. **I implemented the two student-work classes** in `cpe.java`:

- `RoutingController.handle`: the single ordered processing path for topology events. It checks the init state (no second `INIT`, no link changes before `INIT`), applies the event to the graph, takes an immutable graph snapshot, computes a table for every root from that one snapshot, then bumps the generation and publishes the complete `ForwardingSnapshot` atomically. It returns timing data for each stage.
- `ForwardingTableBuilder.build`: turns one root's shortest-path tree into forwarding entries. Each reachable destination's first hop is found by walking its predecessor chain back to the source. It also handles the self route (cost 0) and unreachable destinations.

**Provided by the course scaffold:** the TCP server (virtual threads, at most 16 connections, bounded line reads), the JSON codec, request decoding and validation, `TopologyGraph`, `DijkstraSolver` (which includes the lexicographic tie-break), `ForwardingStore` (an `AtomicReference`), and the record types.

## How it works

```
client ──JSON line──▶ serve()
                        ├─ INIT / LINK_DOWN / LINK_UP ─▶ RoutingController.handle  (synchronized: one event at a time)
                        │       graph.change ─▶ snapshot ─▶ Dijkstra × N roots ─▶ build tables ─▶ publish generation g+1
                        └─ QUERY / SNAPSHOT ─▶ ForwardingStore.current()  (lock-free read of one generation)
```

| Request | Response |
|---|---|
| `{"id":"e1","type":"INIT","nodes":[…],"links":[{"a":"A","b":"B","cost":1},…]}` | `ACK` with `generation` and stage timestamps |
| `{"id":"e2","type":"LINK_DOWN","a":"B","b":"C"}` | `ACK` |
| `{"id":"e3","type":"LINK_UP","a":"B","b":"C","cost":3}` | `ACK` |
| `{"id":"q1","type":"QUERY","queries":[{"from":"A","to":"D"}]}` | `ROUTES` with `nextHop`, `cost`, `reachable` |
| `{"id":"s1","type":"SNAPSHOT"}` | `SNAPSHOT` with every table |
| anything invalid | `ERROR` with a message; no new generation is published |

## Build & run

Requires **Java 21** (virtual threads):

```bash
java --source 21 cpe.java 8080        # prints READY port=8080 on stderr
```

Talk to it with any line-oriented TCP client, for example:

```bash
nc 127.0.0.1 8080
{"id":"e1","type":"INIT","nodes":["A","B","C"],"links":[{"a":"A","b":"B","cost":1},{"a":"B","b":"C","cost":2}]}
{"id":"q1","type":"QUERY","queries":[{"from":"A","to":"C"}]}
```

Test scripts (Python 3, standard library only). Each one sends its own `INIT`, so start a fresh controller before each run:

```bash
python3 tests/demo.py 8080      # scripted scenario below
python3 tests/stress.py 8080    # concurrent consistency test
```

## Sample output

Six routers: `A-B 1, A-C 4, B-C 2, B-D 5, C-D 1, D-E 3`, with `F` isolated:

```
> {"id":"q1","type":"QUERY","queries":[{"from":"A","to":"D"},{"from":"A","to":"E"},{"from":"A","to":"F"},{"from":"A","to":"A"}]}
< {"type":"ROUTES","id":"q1","generation":1,"routes":[{"nextHop":"B","cost":4,…,"to":"D"},{"nextHop":"B","cost":7,…,"to":"E"},{"nextHop":null,"cost":null,"reachable":false,…,"to":"F"},{"nextHop":"A","cost":0,…,"to":"A"}]}

> {"id":"e2","type":"LINK_DOWN","a":"B","b":"C"}
< {"type":"ACK","id":"e2","eventType":"LINK_DOWN","generation":2,…,"elapsedNanos":610531}

> {"id":"q2","type":"QUERY","queries":[{"from":"A","to":"D"},{"from":"A","to":"C"}]}
< {"type":"ROUTES","id":"q2","generation":2,"routes":[{"nextHop":"C","cost":5,…,"to":"D"},{"nextHop":"C","cost":4,…,"to":"C"}]}

> {"id":"e3","type":"LINK_UP","a":"B","b":"C","cost":3}          # A→C now ties: direct (4) vs via B (1+3)
> {"id":"q3","type":"QUERY","queries":[{"from":"A","to":"C"}]}
< {"type":"ROUTES","id":"q3","generation":3,"routes":[{"nextHop":"B","cost":4,…}]}   # lexicographic tie-break picks B

> {"id":"bad2","type":"LINK_UP","a":"A","b":"E","cost":2}
< {"type":"ERROR","id":"bad2","message":"Unknown link"}
```

**Concurrency stress test** (40 routers, 80 links). One client flapped links for 5 seconds while 8 clients sent 80-route `QUERY` batches that included both directions of each pair:

```
routers=40 links=80 topology_events=1604 final_generation=1605
QUERY responses=14943 (each 80 routes) asymmetric_routes=0 generation_regressions=0
recompute + publish latency: median=1.142ms p95=3.240ms max=19.770ms
```
