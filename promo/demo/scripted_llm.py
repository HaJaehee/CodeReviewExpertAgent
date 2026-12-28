"""각본대로 답하는 가짜 vLLM. 실제 모델이 아니다 — 파이프라인의 나머지는 전부 진짜다."""
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
NULL="`load_record()` 는 주문이 없으면 `nullptr` 를 반환합니다. 검사 없이 역참조하면 프로세스가 죽습니다."
FIX="if (record == nullptr) return false;"
F=[dict(line=142,rule_id="any.null-dereference",severity="high",message=NULL,suggestion=FIX),
   dict(line=143,rule_id="cpp.data-race",severity="high",message="`updated_at` 을 락 없이 갱신해 데이터 레이스가 발생합니다.",suggestion="mutex 로 보호하세요."),
   dict(line=142,rule_id="any.null-dereference",severity="high",message="`record` 를 널 검사 없이 역참조합니다.",suggestion=FIX)]
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def _send(self,o):
        b=json.dumps(o,ensure_ascii=False).encode(); self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._send({"data":[{"id":"Qwen3.6-27B"},{"id":"Gemma4-26B"}]})
    def do_POST(self):
        p=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        sp=(p.get("response_format") or {}).get("json_schema",{})
        user=p["messages"][-1]["content"]
        open(sys.argv[2],"a").write(json.dumps(p,ensure_ascii=False)+"\n")
        time.sleep(0.6)
        if "verdict" in json.dumps(sp.get("schema",{}).get("properties",{})):
            if "cpp.data-race" in user or "updated_at` 을 락" in user: c=dict(verdict="no",code_present=True,reason="139번 줄에서 `std::lock_guard` 로 이미 락을 잡고 있습니다. 지적의 근거가 없습니다.")
            else: c=dict(verdict="yes",code_present=True,reason="`load_record()` 정의에 `return nullptr` 경로가 있고 141~142번 줄 사이에 검사가 없습니다.")
        else:
            props=sp["schema"]["properties"]["findings"]["items"]["properties"]
            keep=set(props); 
            for f in F: assert f["line"] in props["line"]["enum"] and f["rule_id"] in props["rule_id"]["enum"], f
            c={"findings":[{k:v for k,v in f.items() if k in keep} for f in F]}
        self._send({"id":"demo","object":"chat.completion","choices":[{"index":0,"message":{"role":"assistant","content":json.dumps(c,ensure_ascii=False)},"finish_reason":"stop"}]})
ThreadingHTTPServer(("127.0.0.1",int(sys.argv[1])),H).serve_forever()
