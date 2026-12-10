"""Run the separate, local-only Q01 order book research workbench."""
import argparse
from http.server import BaseHTTPRequestHandler,HTTPServer
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlsplit

import forge_book as replay
from forge_ui import DEFAULT,form,archive_form
import archive_study
from study import seal, reopen, reopen_local_file, MAX_BYTES as STUDY_LIMIT

HERE=Path(__file__).resolve().parent
CSP="default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"


def dump(d):return json.dumps(d,indent=2,allow_nan=False)+"\n"


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup();self.request.settimeout(6)
    def log_message(self,*_):pass
    def respond(self,status,body,mime="text/html; charset=utf-8",name=None):
        raw=body.encode("utf-8")
        self.send_response(status)
        for k,v in {"Content-Type":mime,"Content-Length":str(len(raw)),"Cache-Control":"no-store","Content-Security-Policy":CSP,
                    "Referrer-Policy":"same-origin","X-Content-Type-Options":"nosniff"}.items():self.send_header(k,v)
        if name:self.send_header("Content-Disposition",f'attachment; filename="{name}"')
        self.end_headers()
        self.wfile.write(raw)
    def trusted(self):
        host=f"127.0.0.1:{self.server.server_port}"
        if self.headers.get_all("Host")!=[host] or (self.headers.get_all("Origin") or []) not in ([],[f"http://{host}"]) or self.headers.get("Sec-Fetch-Site")=="cross-site":
            self.respond(403,form(error="Use the exact localhost address shown on launch."))
            return False
        return True
    def do_GET(self):
        if not self.trusted():return
        path=urlsplit(self.path)
        if path.path in ("/archive","/archive.json"):
            if not getattr(self.server,"archive",None):
                self.respond(404,form(error="The private historical archive is not loaded. The fictional and operator CSV workspaces are still available."));return
            try:
                q=parse_qs(path.query,keep_blank_values=True,strict_parsing=True,max_num_fields=4)
                if not set(q)<={"cutoff","fee","session","horizon"} or any(len(v)!=1 or len(v[0])>32 for v in q.values()):
                    raise ValueError("Invalid historical archive controls.")
                f={k:v[0] for k,v in q.items()}
                cutoff=f.get("cutoff",archive_study.CUTOFF);fee=f.get("fee","1.00")
                h=f.get("horizon","1");chosen=f.get("session","")
                if h not in {"1","2","3"}:raise ValueError("Select 1, 2 or 3 later archive anchors.")
                result=archive_study.calculate(self.server.archive,cutoff,fee,chosen)
            except (ValueError,ArithmeticError) as e:
                self.respond(422,archive_form(error=str(e)));return
            if path.path=="/archive.json":
                self.respond(200,dump(result),"application/json; charset=utf-8","q01-hourly-research.json");return
            self.respond(200,archive_form(result,cutoff,fee,chosen,h));return
        if self.path=="/":self.respond(200,form(archive_available=bool(getattr(self.server,"archive",None))))
        elif self.path=="/sample.csv":
            self.respond(200,replay.fixture(7103).decode(),"text/csv; charset=utf-8","q01-fictional-snapshots.csv")
        elif self.path=="/local-book.js":
            self.respond(200,(HERE/"forge_local_book.js").read_text(encoding="utf-8"),"text/javascript; charset=utf-8")
        elif self.path=="/legacy":
            self.respond(200,(HERE/"evidence"/"report.html").read_text(encoding="utf-8"))
        else:self.respond(404,form(error="No such book research page."))
    def do_POST(self):
        if not self.trusted():return
        if self.path not in ("/run","/result.json","/study.json","/reopen"):
            self.respond(404,form(error="No such research action."));return
        if self.headers.get_content_type()!="application/x-www-form-urlencoded" or any(self.headers.get(k) for k in ("Content-Encoding","Transfer-Encoding")):
            self.respond(415,form(error="Use the local input form."));return
        sizes=self.headers.get_all("Content-Length") or []
        if len(sizes)!=1 or not re.fullmatch(r"[0-9]{1,7}",sizes[0],re.ASCII):
            self.respond(400,form(error="Invalid form length."));return
        n=int(sizes[0])
        if n>replay.MAX_BYTES*3+STUDY_LIMIT*3+4096:
            self.respond(413,form(error="Form exceeds the local byte limit."));return
        try:
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError("Incomplete request.")
            data=parse_qs(raw.decode("ascii"),keep_blank_values=True,strict_parsing=True,errors="strict",max_num_fields=len(DEFAULT)+1)
            if set(data)-{"study"}!=set(DEFAULT) or any(len(v)!=1 for v in data.values()):raise ValueError("Multiple values or missing fields.")
            receipt=data.pop("study",[""])[0]
            if len(receipt.encode())>STUDY_LIMIT:raise ValueError("Study exceeds byte limit.")
            fields={k:v[0] for k,v in data.items()}
        except (ValueError,UnicodeError):
            self.respond(400,form(error="Unable to read the book replay form."));return
        except OSError:return
        if any(len(v.encode("utf-8"))>(replay.MAX_BYTES if k=="csv" else 32) for k,v in fields.items()):
            self.respond(413,form(error="Input exceeds the local byte limit."));return
        try:
            if self.path == "/reopen":
                fields,res=reopen(receipt, fields, replay.checked)
                self.respond(200,form(fields,res,notice="Saved study reproduced: settings, source and result fingerprints match."))
                return
            res=replay.checked(fields)
        except ValueError as e:self.respond(422,form(fields,error=str(e)));return
        except (OSError,ArithmeticError):self.respond(500,form(error="Local replay failed. No partial data exported."));return
        if self.path=="/study.json":self.respond(200,dump(seal(fields,res)),"application/json; charset=utf-8","q01-study.json")
        elif self.path=="/result.json":self.respond(200,dump(res),"application/json; charset=utf-8","q01-replay.json")
        else:self.respond(200,form(fields,res))


def local_text(path,limit,label):
    if not path.is_file() or path.is_symlink():raise ValueError(f"Use a regular local {label} file.")
    with path.open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError(f"{label} exceeds its local size limit.")
    return raw.decode("utf-8")


def offline_study(argv):
    p=argparse.ArgumentParser(prog="forge_app.py --verify-study",
                              description="Verify a saved study offline; no server or live data source.")
    p.add_argument("--verify-study",type=Path,required=True)
    p.add_argument("--input",type=Path,help="original authorized CSV for an imported study; omit for seeded fictional")
    a=p.parse_args(argv)
    try:
        raw=local_text(a.verify_study,STUDY_LIMIT,"study receipt")
        text=local_text(a.input,replay.MAX_BYTES,"CSV") if a.input else None
        _,result=reopen_local_file(raw,text,replay.checked)
        print(dump(result),end="")
    except (ValueError,OSError,ArithmeticError) as e:p.error(str(e))


def main():
    arguments=sys.argv[1:]
    if any(a=="--verify-study" or a.startswith("--verify-study=") for a in arguments):
        return offline_study(arguments)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8772)
    p.add_argument("--report",action="store_true")
    p.add_argument("--verify-study",type=Path,help="verify a saved Q01 study offline")
    p.add_argument("--input",type=Path)
    p.add_argument("--private-archive",type=Path,help="exact reviewed normalized historical CSV; never fetches market data")
    for k in DEFAULT:
        if k!="csv":p.add_argument("--"+k,default=DEFAULT[k])
    a=p.parse_args()
    if a.report:
        try:
            fields={k:getattr(a,k) for k in DEFAULT if k!="csv"}|{"csv":""}
            if a.input:
                fields.update(source="operator",csv=local_text(a.input,replay.MAX_BYTES,"CSV"))
            print(dump(replay.checked(fields)),end="")
        except (ValueError,OSError,ArithmeticError) as e:p.error(str(e))
        return
    if not 0<=a.port<=65535:p.error("Port outside 0–65535.")
    try:
        raw=archive_study.load(a.private_archive) if a.private_archive else None
    except (ValueError,OSError) as e:p.error(str(e))
    with HTTPServer(("127.0.0.1",a.port),Handler) as s:
        s.archive=raw
        print(f"Open http://127.0.0.1:{s.server_port}/ (Ctrl+C stops)",flush=True)
        try:s.serve_forever()
        except KeyboardInterrupt:pass


if __name__=="__main__":main()
