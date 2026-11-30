"""Offline agent test: a scripted fake Gemini server issues function calls so the
multi-tool loop, session isolation and v1beta usage are verified without an API key.
Uses (and seeds) backend/ecommerce.db - run on a fresh database."""
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); B=os.path.join(R,"backend")
sys.path[:0]=[B,R]; os.chdir(B)
import seed_data; seed_data.seed()
import uvicorn, main
threading.Thread(target=uvicorn.Server(uvicorn.Config(main.app,port=8767,log_level="error")).run,daemon=True).start()
os.environ.update(BACKEND_URL="http://127.0.0.1:8767", GEMINI_API_KEY="fake"); os.chdir(R)

SEEN = {"paths": [], "sys": [], "ntools": [], "calls": []}
def fc(name, **a): return {"functionCall": {"name": name, "args": a}}
class Fake(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN["paths"].append(self.path)
        si = json.dumps(body.get("systemInstruction") or body.get("system_instruction"))
        SEEN["sys"].append(si)
        SEEN["ntools"].append(sum(len(t.get("functionDeclarations",[])) for t in body.get("tools",[])))
        contents = body["contents"]
        phone = "201000000001" if "201000000001" in si else "201000000002"
        k = sum(1 for c in contents if any("functionResponse" in p for p in c["parts"]))
        if "check my cart" in json.dumps(contents[-1]).lower() or "عندي ايه" in json.dumps(contents[-1], ensure_ascii=False) and k==0:
            parts=[fc("get_customer_cart", customer_name=phone)]
        elif k==0: parts=[fc("search_products",keyword="Mechanical Keyboard"), fc("search_products",keyword="Mouse Gaming")]
        elif k==1 and phone.endswith("1"): parts=[fc("add_item_to_cart",customer_name=phone,product_id=1,quantity=1), fc("add_item_to_cart",customer_name=phone,product_id=2,quantity=1)]
        elif k==2 and phone.endswith("1"): parts=[fc("checkout_cart",customer_name=phone,shipping_address="القاهرة - المعادي")]
        else:
            last=json.dumps(contents[-1],ensure_ascii=False)
            parts=[{"text": f"DONE after {k} tool rounds | last tool result: {last[:160]}"}]
        for p in parts:
            if "functionCall" in p: SEEN["calls"].append((phone,p["functionCall"]["name"]))
        out={"candidates":[{"content":{"role":"model","parts":parts},"finishReason":"STOP"}]}
        data=json.dumps(out).encode(); self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
srv=HTTPServer(("127.0.0.1",8768),Fake); threading.Thread(target=srv.serve_forever,daemon=True).start(); time.sleep(2)

from google import genai
import agent
agent._client = genai.Client(api_key="fake", http_options={"api_version":"v1beta","base_url":"http://127.0.0.1:8768"})

msg="مساء الخير، شوفلي الكيبورد الميكانيكال والماوس الجيمينج متاحين ولا لا؟ وضيفلي واحد من كل نوع للسلة، واعملي تشيك أوت لعنواني في القاهرة - المعادي."
print("A1:", agent.reply("201000000001", msg)[:300])
print("tool calls in ONE turn:", [c[1] for c in SEEN["calls"] if c[0].endswith("1")])
import tools
print("backend state -> keyboard stock:", tools.get_product_details(1)["stock"], "| order 1:", tools.track_order(1)["status"], tools.track_order(1)["shipping_address"])
print("session isolation -> carts:", tools.get_customer_cart("201000000001")["is_empty"], tools.get_customer_cart("201000000002")["is_empty"])
print("customer 2:", agent.reply("201000000002", "check my cart")[:140])
print("sessions:", list(agent.sessions_customer))
print("paths ok v1beta:", all("/v1beta/" in p for p in SEEN["paths"]), "| tools declared:", set(SEEN["ntools"]))
print("phone in system prompt per session:", ("201000000001" in SEEN["sys"][0]), ("201000000002" in SEEN["sys"][-1]))
# error path: agent must not crash when Gemini is unreachable
agent._client = genai.Client(api_key="fake", http_options={"api_version":"v1beta","base_url":"http://127.0.0.1:9"})
agent.reset_session("201000000003"); print("error fallback:", agent.reply("201000000003","hi"))
